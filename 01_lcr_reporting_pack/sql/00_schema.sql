-- =============================================================================
-- 00_schema.sql  |  LCR reporting pack  |  table definitions
-- -----------------------------------------------------------------------------
-- Three layers:
--   pos_*   source positions, one snapshot per business day (loaded from CSV)
--   ref_*   reference data and the rule tables (loaded from CSV)
--   lcr_*   engine output, rebuilt on every run
--
-- Dates are ISO text (YYYY-MM-DD). Amounts are in reporting currency units.
-- Flags are 'Y' / 'N'. A NULL in a rule-table criterion means "any value".
-- =============================================================================

-- ----------------------------------------------------------------------------- positions
DROP TABLE IF EXISTS pos_cash_reserves;
CREATE TABLE pos_cash_reserves (
    as_of_date      TEXT NOT NULL,
    account_id      TEXT NOT NULL,
    balance_type    TEXT NOT NULL,      -- COINS_BANKNOTES | CB_RESERVES | CB_REQUIRED_RESERVES
    description     TEXT,
    currency        TEXT NOT NULL,
    amount          REAL NOT NULL
);

DROP TABLE IF EXISTS pos_securities;
CREATE TABLE pos_securities (
    as_of_date              TEXT NOT NULL,
    security_id             TEXT NOT NULL,
    isin                    TEXT,
    security_name           TEXT,
    issuer_type             TEXT NOT NULL,   -- ref_issuer_type
    instrument_type         TEXT NOT NULL,   -- ref_instrument_type
    issuer_risk_weight_pct  REAL,            -- Basel standardised credit risk weight of the issuer
    credit_rating           TEXT,            -- ref_rating_scale (long-term, second-best of external ratings)
    currency                TEXT NOT NULL,
    market_value            REAL NOT NULL,
    maturity_date           TEXT,            -- NULL for equities
    encumbered_flag         TEXT NOT NULL,   -- Y = pledged / not freely transferable
    treasury_control_flag   TEXT NOT NULL,   -- Y = under the control of the liquidity management function
    main_index_flag         TEXT NOT NULL    -- Y = constituent of a major stock index (equities only)
);

DROP TABLE IF EXISTS pos_deposits;
CREATE TABLE pos_deposits (
    as_of_date              TEXT NOT NULL,
    account_id              TEXT NOT NULL,
    customer_id             TEXT,
    customer_name           TEXT,
    customer_type           TEXT NOT NULL,   -- ref_counterparty_type
    product_type            TEXT NOT NULL,   -- CURRENT | SAVINGS | TERM | VOSTRO | CUSTODY_CASH
    currency                TEXT NOT NULL,
    balance                 REAL NOT NULL,
    insured_flag            TEXT NOT NULL,   -- Y = fully covered by an effective deposit insurance scheme
    transactional_flag      TEXT NOT NULL,   -- Y = account into which salaries are credited / payments made
    relationship_flag       TEXT NOT NULL,   -- Y = depositor has other established relationships with the bank
    operational_flag        TEXT NOT NULL,   -- Y = clearing, custody or cash-management deposit
    maturity_date           TEXT,            -- NULL = repayable on demand
    early_withdrawal_flag   TEXT NOT NULL    -- Y = depositor may withdraw within 30 days without a significant penalty
);

DROP TABLE IF EXISTS pos_loans;
CREATE TABLE pos_loans (
    as_of_date              TEXT NOT NULL,
    loan_id                 TEXT NOT NULL,
    counterparty_type       TEXT NOT NULL,
    counterparty_name       TEXT,
    product_type            TEXT NOT NULL,   -- MORTGAGE | PERSONAL | CREDIT_CARD | TERM_LOAN | TRADE_LOAN | INTERBANK_PLACEMENT | NOSTRO_OPERATIONAL
    currency                TEXT NOT NULL,
    outstanding_balance     REAL NOT NULL,
    performing_flag         TEXT NOT NULL,   -- N = past due / impaired
    maturity_date           TEXT,            -- NULL = revolving, no specific maturity
    next_payment_date       TEXT,            -- next contractual instalment / minimum payment
    next_payment_amount     REAL
);

DROP TABLE IF EXISTS pos_credit_lines;
CREATE TABLE pos_credit_lines (
    as_of_date          TEXT NOT NULL,
    facility_id         TEXT NOT NULL,
    counterparty_type   TEXT NOT NULL,
    counterparty_name   TEXT,
    facility_type       TEXT NOT NULL,       -- CREDIT | LIQUIDITY
    committed_flag      TEXT NOT NULL,       -- N = unconditionally revocable
    currency            TEXT NOT NULL,
    limit_amount        REAL NOT NULL,
    drawn_amount        REAL NOT NULL
);

DROP TABLE IF EXISTS pos_secured_funding;
CREATE TABLE pos_secured_funding (
    as_of_date              TEXT NOT NULL,
    trade_id                TEXT NOT NULL,
    trade_type              TEXT NOT NULL,   -- REPO (cash borrowed) | REVERSE_REPO (cash lent) | MARGIN_LOAN
    counterparty_type       TEXT NOT NULL,
    counterparty_name       TEXT,
    collateral_class        TEXT NOT NULL,   -- LEVEL_1 | LEVEL_2A | LEVEL_2B_RMBS | LEVEL_2B_OTHER | NON_HQLA
    currency                TEXT NOT NULL,
    cash_amount             REAL NOT NULL,
    collateral_market_value REAL,
    maturity_date           TEXT NOT NULL
);

DROP TABLE IF EXISTS pos_other_flows;
CREATE TABLE pos_other_flows (
    as_of_date      TEXT NOT NULL,
    item_id         TEXT NOT NULL,
    flow_type       TEXT NOT NULL,           -- ref_flow_type
    description     TEXT,
    currency        TEXT NOT NULL,
    amount          REAL NOT NULL,
    due_date        TEXT                     -- NULL = already expressed as a 30-day amount / no contractual date
);

-- ----------------------------------------------------------------------------- reference data
DROP TABLE IF EXISTS run_parameter;
CREATE TABLE run_parameter (
    param_name      TEXT PRIMARY KEY,
    param_value     TEXT NOT NULL,
    description     TEXT
);

DROP TABLE IF EXISTS ref_rating_scale;
CREATE TABLE ref_rating_scale (credit_rating TEXT PRIMARY KEY, rating_rank INTEGER NOT NULL, rating_band TEXT);

DROP TABLE IF EXISTS ref_instrument_type;
CREATE TABLE ref_instrument_type (instrument_type TEXT PRIMARY KEY, asset_group TEXT NOT NULL, description TEXT);

DROP TABLE IF EXISTS ref_issuer_type;
CREATE TABLE ref_issuer_type (issuer_type TEXT PRIMARY KEY, issuer_group TEXT NOT NULL, description TEXT);

DROP TABLE IF EXISTS ref_counterparty_type;
CREATE TABLE ref_counterparty_type (
    counterparty_type   TEXT PRIMARY KEY,
    description         TEXT,
    deposit_group       TEXT NOT NULL,   -- grouping used by deposit run-off rules
    facility_group      TEXT NOT NULL,   -- grouping used by facility drawdown rules
    inflow_group        TEXT NOT NULL,   -- grouping used by loan inflow rules
    sft_group           TEXT NOT NULL    -- grouping used by secured funding rules
);

DROP TABLE IF EXISTS ref_flow_type;
CREATE TABLE ref_flow_type (flow_type TEXT PRIMARY KEY, direction TEXT NOT NULL, description TEXT);

DROP TABLE IF EXISTS ref_driver_line;
CREATE TABLE ref_driver_line (driver_line TEXT PRIMARY KEY, component TEXT NOT NULL, sort_order INTEGER NOT NULL, line_name TEXT NOT NULL);

DROP TABLE IF EXISTS ref_liq1_row;
CREATE TABLE ref_liq1_row (
    row_no INTEGER PRIMARY KEY, section TEXT, label TEXT, row_type TEXT, indent INTEGER,
    has_unweighted TEXT, has_weighted TEXT
);

DROP TABLE IF EXISTS ref_liq1_rollup;
CREATE TABLE ref_liq1_rollup (total_row INTEGER NOT NULL, leaf_row INTEGER NOT NULL);

-- HQLA classification rules. First matching rule by priority wins.
DROP TABLE IF EXISTS ref_hqla_rule;
CREATE TABLE ref_hqla_rule (
    rule_id                 TEXT PRIMARY KEY,
    priority                INTEGER NOT NULL,
    rule_name               TEXT NOT NULL,
    asset_group             TEXT,       -- criterion
    issuer_group            TEXT,       -- criterion
    encumbered_flag         TEXT,       -- criterion
    treasury_control_flag   TEXT,       -- criterion
    rw_min_excl             REAL,       -- criterion: issuer risk weight  > value
    rw_max_incl             REAL,       -- criterion: issuer risk weight <= value
    rating_rank_min         INTEGER,    -- criterion: rating rank >= value (1 = AAA)
    rating_rank_max         INTEGER,    -- criterion: rating rank <= value
    main_index_flag         TEXT,       -- criterion
    hqla_level              TEXT NOT NULL,   -- LEVEL_1 | LEVEL_2A | LEVEL_2B | NON_HQLA
    haircut_pct             REAL NOT NULL,
    driver_line             TEXT NOT NULL,
    exclusion_reason        TEXT,
    basel_ref               TEXT
);

-- Cash-flow rules (run-off, drawdown and inflow rates). First matching rule by priority wins.
DROP TABLE IF EXISTS ref_cashflow_rule;
CREATE TABLE ref_cashflow_rule (
    rule_id             TEXT PRIMARY KEY,
    direction           TEXT NOT NULL,   -- OUT | IN
    source              TEXT NOT NULL,   -- DEPOSIT | SFT | FACILITY | OTHER | LOAN | SECURITY
    priority            INTEGER NOT NULL,
    rule_name           TEXT NOT NULL,
    cpty_group          TEXT,            -- criterion (meaning depends on source, see stg_cashflow)
    product_class       TEXT,            -- criterion (meaning depends on source, see stg_cashflow)
    stable_flag         TEXT,            -- criterion
    operational_flag    TEXT,            -- criterion
    insured_flag        TEXT,            -- criterion
    horizon_flag        TEXT,            -- criterion: IN = falls due / callable within the 30-day horizon
    performing_flag     TEXT,            -- criterion
    rate_pct            REAL NOT NULL,
    in_unweighted_flag  TEXT NOT NULL,   -- Y = balance is reported in the LIQ1 unweighted column
    liq1_row            INTEGER,
    driver_line         TEXT NOT NULL,
    rate_basis          TEXT NOT NULL,   -- BASEL | NATIONAL_DISCRETION_ASSUMED | CONSERVATIVE_DEFAULT
    basel_ref           TEXT
);

-- ----------------------------------------------------------------------------- engine output
DROP TABLE IF EXISTS lcr_hqla_item;
CREATE TABLE lcr_hqla_item (
    as_of_date TEXT, source TEXT, item_id TEXT, description TEXT, asset_group TEXT, issuer_group TEXT,
    credit_rating TEXT, risk_weight_pct REAL, maturity_date TEXT, market_value REAL,
    rule_id TEXT, hqla_level TEXT, haircut_pct REAL, weighted_value REAL, exclusion_reason TEXT, driver_line TEXT
);

-- One row per position per day with the rule that was applied: the audit trail of the calculation.
DROP TABLE IF EXISTS lcr_item;
CREATE TABLE lcr_item (
    as_of_date          TEXT NOT NULL,
    component           TEXT NOT NULL,   -- HQLA | OUTFLOW | INFLOW
    source              TEXT NOT NULL,
    item_id             TEXT NOT NULL,
    description         TEXT,
    counterparty_type   TEXT,
    rule_id             TEXT NOT NULL,
    driver_line         TEXT NOT NULL,
    liq1_row            INTEGER,
    unweighted_amount   REAL NOT NULL,
    rate_pct            REAL NOT NULL,   -- HQLA: 100 - haircut; cash flows: run-off / inflow rate
    weighted_amount     REAL NOT NULL,
    in_unweighted_flag  TEXT NOT NULL,
    days_to_maturity    INTEGER
);
CREATE INDEX ix_lcr_item_1 ON lcr_item (as_of_date, component, driver_line);
CREATE INDEX ix_lcr_item_2 ON lcr_item (component, source, item_id, as_of_date);

DROP TABLE IF EXISTS lcr_daily_summary;
CREATE TABLE lcr_daily_summary (
    as_of_date TEXT PRIMARY KEY,
    level_1 REAL, level_2a REAL, level_2b REAL,          -- after haircuts, before caps
    hqla_pre_cap REAL, adj_l2b_cap REAL, adj_l2_cap REAL,
    hqla REAL,                                            -- after caps: the numerator
    total_outflows REAL, total_inflows REAL, inflow_cap_limit REAL, capped_inflows REAL,
    net_outflows REAL,                                    -- the denominator
    lcr_pct REAL, surplus REAL,
    l2b_cap_binding_flag TEXT, l2_cap_binding_flag TEXT, inflow_cap_binding_flag TEXT, breach_flag TEXT
);

DROP TABLE IF EXISTS lcr_daily_line;
CREATE TABLE lcr_daily_line (
    as_of_date TEXT, component TEXT, driver_line TEXT, unweighted_amount REAL, weighted_amount REAL,
    PRIMARY KEY (as_of_date, driver_line)
);

DROP TABLE IF EXISTS lcr_liq1_daily;
CREATE TABLE lcr_liq1_daily (as_of_date TEXT, row_no INTEGER, unweighted_amount REAL, weighted_amount REAL,
                             PRIMARY KEY (as_of_date, row_no));

DROP TABLE IF EXISTS lcr_liq1_report;
CREATE TABLE lcr_liq1_report (
    period_start TEXT, period_end TEXT, row_no INTEGER, section TEXT, label TEXT,
    unweighted_avg REAL, weighted_avg REAL, n_observations INTEGER
);

DROP TABLE IF EXISTS lcr_movement_summary;
CREATE TABLE lcr_movement_summary (
    as_of_date TEXT PRIMARY KEY, prev_date TEXT,
    lcr_prev REAL, lcr_curr REAL, lcr_change_pp REAL,
    hqla_prev REAL, hqla_curr REAL, hqla_change REAL,
    net_prev REAL, net_curr REAL, net_change REAL,
    numerator_effect_pp REAL, denominator_effect_pp REAL
);

DROP TABLE IF EXISTS lcr_movement_line;
CREATE TABLE lcr_movement_line (
    as_of_date TEXT, prev_date TEXT, component TEXT, driver_line TEXT,
    weighted_prev REAL, weighted_curr REAL, delta_weighted REAL, lcr_impact_pp REAL,
    PRIMARY KEY (as_of_date, driver_line)
);

DROP TABLE IF EXISTS lcr_movement_item;
CREATE TABLE lcr_movement_item (
    as_of_date TEXT, prev_date TEXT, component TEXT, source TEXT, item_id TEXT, description TEXT,
    driver_line TEXT, rule_prev TEXT, rule_curr TEXT,
    unweighted_prev REAL, unweighted_curr REAL, weighted_prev REAL, weighted_curr REAL,
    delta_weighted REAL, lcr_impact_pp REAL, reason_code TEXT, impact_rank INTEGER
);
CREATE INDEX ix_lcr_movement_item ON lcr_movement_item (as_of_date, impact_rank);

DROP TABLE IF EXISTS lcr_movement_commentary;
CREATE TABLE lcr_movement_commentary (as_of_date TEXT PRIMARY KEY, commentary TEXT);

DROP TABLE IF EXISTS lcr_dq_result;
CREATE TABLE lcr_dq_result (
    check_id TEXT PRIMARY KEY, check_name TEXT, check_type TEXT, severity TEXT,
    failed_count INTEGER, status TEXT, detail TEXT
);
