-- =============================================================================
-- 00_schema.sql  |  Multi-country regulatory template engine  |  tables
-- -----------------------------------------------------------------------------
-- Three groups of tables:
--   data      the group trial balance and its master data          (finance owns)
--   metadata  what each regulator's form looks like and how the
--             trial balance feeds it                               (reporting team owns)
--   output    rendered cells, lineage and control results          (engine writes)
--
-- A report is fully described by rows in the metadata tables. The engine SQL
-- names no country, no form and no line.
--
-- Sign convention in the trial balance: debit positive, credit negative.
-- Dates are ISO text. valid_to NULL = open-ended.
-- =============================================================================

-- ----------------------------------------------------------------------------- data
DROP TABLE IF EXISTS gl_account;
CREATE TABLE gl_account (
    account_code    TEXT PRIMARY KEY,       -- six digits; first digit gives the class
    account_name    TEXT NOT NULL,
    account_class   TEXT NOT NULL,          -- ASSET | LIABILITY | EQUITY | INCOME | EXPENSE
    normal_side     TEXT NOT NULL           -- DR | CR
);

DROP TABLE IF EXISTS jurisdiction;
CREATE TABLE jurisdiction (
    jurisdiction_code   TEXT PRIMARY KEY,
    jurisdiction_name   TEXT NOT NULL,
    regulator_name      TEXT NOT NULL,
    layout_model        TEXT                -- which published return style the mock layout borrows from
);

DROP TABLE IF EXISTS entity;
CREATE TABLE entity (
    entity_code         TEXT PRIMARY KEY,
    entity_name         TEXT NOT NULL,
    jurisdiction_code   TEXT NOT NULL,
    reporting_currency  TEXT NOT NULL
);

DROP TABLE IF EXISTS trial_balance;
CREATE TABLE trial_balance (
    period_end          TEXT NOT NULL,
    entity_code         TEXT NOT NULL,
    account_code        TEXT NOT NULL,
    counterparty_sector TEXT NOT NULL,      -- CENTRAL_BANK | GOVERNMENT | BANK | NON_BANK_FI | CORPORATE | INDIVIDUAL | NA
    residency           TEXT NOT NULL,      -- RES | NONRES
    currency_type       TEXT NOT NULL,      -- LCY | FCY
    balance             REAL NOT NULL       -- reporting currency, thousands; debit +, credit -; P&L accounts are year to date
);

-- ----------------------------------------------------------------------------- metadata
DROP TABLE IF EXISTS report;
CREATE TABLE report (
    report_code         TEXT PRIMARY KEY,
    jurisdiction_code   TEXT NOT NULL,
    form_reference      TEXT NOT NULL,      -- the regulator's own form number
    report_name         TEXT NOT NULL,
    statement_type      TEXT NOT NULL,      -- BS | PL : decides which account classes must be fully mapped
    layout_note         TEXT
);

DROP TABLE IF EXISTS report_column;
CREATE TABLE report_column (
    report_code         TEXT NOT NULL,
    column_code         TEXT NOT NULL,
    column_order        INTEGER NOT NULL,
    column_label        TEXT NOT NULL,
    residency_filter    TEXT,               -- NULL = any
    currency_filter     TEXT,               -- NULL = any
    is_total            TEXT NOT NULL,      -- Y = the column that holds the full amount
    PRIMARY KEY (report_code, column_code)
);

DROP TABLE IF EXISTS report_line;
CREATE TABLE report_line (
    report_code     TEXT NOT NULL,
    line_code       TEXT NOT NULL,          -- the regulator's item number
    line_order      INTEGER NOT NULL,
    line_label      TEXT NOT NULL,
    line_type       TEXT NOT NULL,          -- HEADER | DATA | TOTAL
    indent          INTEGER NOT NULL,
    display_sign    INTEGER NOT NULL,       -- +1 show debit balances as positive; -1 show credit balances as positive
    semantic_tag    TEXT,                   -- TOTAL_ASSETS | TOTAL_LIAB_EQUITY | NET_PROFIT : lets group-level controls find the line in any layout
    valid_from      TEXT NOT NULL,
    valid_to        TEXT,
    PRIMARY KEY (report_code, line_code, valid_from)
);

-- Which slice of the trial balance feeds which DATA line. NULL criterion = any value.
DROP TABLE IF EXISTS line_mapping;
CREATE TABLE line_mapping (
    mapping_id          TEXT PRIMARY KEY,
    report_code         TEXT NOT NULL,
    line_code           TEXT NOT NULL,
    account_from        TEXT NOT NULL,
    account_to          TEXT NOT NULL,
    counterparty_sector TEXT,
    residency           TEXT,
    currency_type       TEXT,
    valid_from          TEXT NOT NULL,
    valid_to            TEXT,
    change_ref          TEXT                -- the change request that created or closed the row
);

-- How a TOTAL line is built from other lines. Components may themselves be totals.
DROP TABLE IF EXISTS line_formula;
CREATE TABLE line_formula (
    report_code         TEXT NOT NULL,
    line_code           TEXT NOT NULL,
    component_line_code TEXT NOT NULL,
    operator            INTEGER NOT NULL,   -- +1 add, -1 subtract
    valid_from          TEXT NOT NULL,
    valid_to            TEXT,
    PRIMARY KEY (report_code, line_code, component_line_code, valid_from)
);

-- Validation rule: sum of left-hand terms must equal sum of right-hand terms.
DROP TABLE IF EXISTS validation_rule;
CREATE TABLE validation_rule (
    rule_id         TEXT PRIMARY KEY,
    rule_name       TEXT NOT NULL,
    rule_type       TEXT NOT NULL,          -- INTRA_REPORT | CROSS_REPORT | CROSS_PERIOD
    severity        TEXT NOT NULL,          -- ERROR blocks submission; WARNING needs an explanation
    tolerance       REAL NOT NULL,
    valid_from      TEXT NOT NULL,
    valid_to        TEXT,
    source          TEXT                    -- regulator's validation reference or internal
);

DROP TABLE IF EXISTS validation_term;
CREATE TABLE validation_term (
    rule_id         TEXT NOT NULL,
    side            TEXT NOT NULL,          -- L | R
    report_code     TEXT NOT NULL,
    line_code       TEXT NOT NULL,
    column_code     TEXT NOT NULL,
    period_offset   INTEGER NOT NULL,       -- 0 = reporting period, -1 = previous period
    multiplier      INTEGER NOT NULL
);

-- ----------------------------------------------------------------------------- run control and output
DROP TABLE IF EXISTS run_request;
CREATE TABLE run_request (period_end TEXT PRIMARY KEY);

-- Lineage: every trial balance row with the line it feeds in every report.
DROP TABLE IF EXISTS rep_lineage;
CREATE TABLE rep_lineage (
    period_end TEXT, entity_code TEXT, report_code TEXT, line_code TEXT, mapping_id TEXT,
    account_code TEXT, counterparty_sector TEXT, residency TEXT, currency_type TEXT, balance REAL
);
CREATE INDEX ix_rep_lineage ON rep_lineage (period_end, entity_code, report_code, line_code);

-- One row per cell of every rendered report.
DROP TABLE IF EXISTS rep_cell;
CREATE TABLE rep_cell (
    period_end TEXT, entity_code TEXT, report_code TEXT, line_code TEXT, column_code TEXT,
    line_order INTEGER, column_order INTEGER, line_type TEXT, value REAL,
    PRIMARY KEY (period_end, entity_code, report_code, line_code, column_code)
);

DROP TABLE IF EXISTS rep_validation_result;
CREATE TABLE rep_validation_result (
    period_end TEXT, entity_code TEXT, rule_id TEXT, rule_name TEXT, rule_type TEXT, severity TEXT,
    lhs REAL, rhs REAL, difference REAL, tolerance REAL, status TEXT       -- PASS | FAIL | WARN | NOT_RUN
);

DROP TABLE IF EXISTS rep_control_result;
CREATE TABLE rep_control_result (
    period_end TEXT, control_id TEXT, control_name TEXT, exceptions INTEGER, status TEXT, detail TEXT
);
