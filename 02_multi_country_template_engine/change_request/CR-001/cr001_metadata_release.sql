-- =============================================================================
-- CR-001  |  Metadata release v1.1  |  Borealia return BO-AL1: breakdown of loans
-- -----------------------------------------------------------------------------
-- Source      Borealia Banking Commission, Circular BBC/2026/07 (mock)
-- Effective   reporting periods ending on or after 31 December 2026
-- Content     item A.6 "Loans and advances to customers" becomes a total of four
--             new items A.6.1 to A.6.4
-- Nature      DATA ONLY. Inserts and updates on metadata tables.
--             No table is created or altered. No engine script changes.
-- Rollback    DELETE the rows with valid_from = '2026-12-31' / change_ref = 'CR-001'
--             and set valid_to back to NULL on the two rows closed below.
-- =============================================================================

-- 1. Close the old definition of A.6 (a data line) on the day before the effective date.
UPDATE report_line
   SET valid_to = '2026-12-30'
 WHERE report_code = 'BOR-BS' AND line_code = 'A.6' AND valid_from = '2026-01-01';

-- 2. Re-open A.6 as a total, and add the four new data lines beneath it.
--    line_order values sit between A.6 (210) and A.7 (220), so nothing else moves.
INSERT INTO report_line (report_code, line_code, line_order, line_label, line_type, indent, display_sign, semantic_tag, valid_from, valid_to) VALUES
 ('BOR-BS', 'A.6',   210, 'Loans and advances to customers',                                   'TOTAL', 1, 1, NULL, '2026-12-31', NULL),
 ('BOR-BS', 'A.6.1', 211, 'Residential mortgage loans',                                        'DATA',  2, 1, NULL, '2026-12-31', NULL),
 ('BOR-BS', 'A.6.2', 212, 'Other loans and advances to individuals',                           'DATA',  2, 1, NULL, '2026-12-31', NULL),
 ('BOR-BS', 'A.6.3', 213, 'Loans and advances to corporates and other non-individual customers','DATA',  2, 1, NULL, '2026-12-31', NULL),
 ('BOR-BS', 'A.6.4', 214, 'Trade finance and trade bills',                                     'DATA',  2, 1, NULL, '2026-12-31', NULL);

-- 3. Close the old mapping (all loan accounts into A.6).
UPDATE line_mapping
   SET valid_to = '2026-12-30', change_ref = 'BASELINE, closed by CR-001'
 WHERE report_code = 'BOR-BS' AND line_code = 'A.6' AND valid_to IS NULL;

-- 4. Map the loan accounts to the new lines.
--    Overdrafts (104500) are split by counterparty sector: individuals to A.6.2, everyone else to A.6.3.
--    Sectors NON_BANK_FI, GOVERNMENT and BANK hold no overdrafts today; they are mapped now so that a new
--    balance does not arrive unmapped (completeness control S03 would stop the run).
INSERT INTO line_mapping (mapping_id, report_code, line_code, account_from, account_to, counterparty_sector, residency, currency_type, valid_from, valid_to, change_ref) VALUES
 ('M-BOR-BS-CR001-01', 'BOR-BS', 'A.6.1', '104100', '104100', NULL,          NULL, NULL, '2026-12-31', NULL, 'CR-001'),
 ('M-BOR-BS-CR001-02', 'BOR-BS', 'A.6.2', '104200', '104200', NULL,          NULL, NULL, '2026-12-31', NULL, 'CR-001'),
 ('M-BOR-BS-CR001-03', 'BOR-BS', 'A.6.2', '104500', '104500', 'INDIVIDUAL',  NULL, NULL, '2026-12-31', NULL, 'CR-001'),
 ('M-BOR-BS-CR001-04', 'BOR-BS', 'A.6.3', '104300', '104300', NULL,          NULL, NULL, '2026-12-31', NULL, 'CR-001'),
 ('M-BOR-BS-CR001-05', 'BOR-BS', 'A.6.3', '104500', '104500', 'CORPORATE',   NULL, NULL, '2026-12-31', NULL, 'CR-001'),
 ('M-BOR-BS-CR001-06', 'BOR-BS', 'A.6.3', '104500', '104500', 'NON_BANK_FI', NULL, NULL, '2026-12-31', NULL, 'CR-001'),
 ('M-BOR-BS-CR001-07', 'BOR-BS', 'A.6.3', '104500', '104500', 'GOVERNMENT',  NULL, NULL, '2026-12-31', NULL, 'CR-001'),
 ('M-BOR-BS-CR001-08', 'BOR-BS', 'A.6.3', '104500', '104500', 'BANK',        NULL, NULL, '2026-12-31', NULL, 'CR-001'),
 ('M-BOR-BS-CR001-09', 'BOR-BS', 'A.6.4', '104400', '104400', NULL,          NULL, NULL, '2026-12-31', NULL, 'CR-001');

-- 5. A.6 is now the sum of its four items. The formula of total assets (A.T) already refers to A.6 and is unchanged.
INSERT INTO line_formula (report_code, line_code, component_line_code, operator, valid_from, valid_to) VALUES
 ('BOR-BS', 'A.6', 'A.6.1', 1, '2026-12-31', NULL),
 ('BOR-BS', 'A.6', 'A.6.2', 1, '2026-12-31', NULL),
 ('BOR-BS', 'A.6', 'A.6.3', 1, '2026-12-31', NULL),
 ('BOR-BS', 'A.6', 'A.6.4', 1, '2026-12-31', NULL);

-- 6. The validation published with the circular.
INSERT INTO validation_rule (rule_id, rule_name, rule_type, severity, tolerance, valid_from, valid_to, source) VALUES
 ('V-BOR-05', 'Loans and advances: items A.6.1 to A.6.4 add up to item A.6', 'INTRA_REPORT', 'ERROR', 0.5, '2026-12-31', NULL,
  'Circular BBC/2026/07 annex, check 6a');

INSERT INTO validation_term (rule_id, side, report_code, line_code, column_code, period_offset, multiplier) VALUES
 ('V-BOR-05', 'L', 'BOR-BS', 'A.6.1', 'TOTAL', 0, 1),
 ('V-BOR-05', 'L', 'BOR-BS', 'A.6.2', 'TOTAL', 0, 1),
 ('V-BOR-05', 'L', 'BOR-BS', 'A.6.3', 'TOTAL', 0, 1),
 ('V-BOR-05', 'L', 'BOR-BS', 'A.6.4', 'TOTAL', 0, 1),
 ('V-BOR-05', 'R', 'BOR-BS', 'A.6',   'TOTAL', 0, 1);
