-- =============================================================================
-- 10_engine.sql  |  render every report for every requested period
-- -----------------------------------------------------------------------------
-- This script contains no country, form, line or account. It reads the metadata
-- and produces:
--   rep_lineage   which trial-balance rows feed which report line
--   rep_cell      the value of every cell of every report
--
-- Step 1  LINEAGE   match trial-balance rows to mapping rows in force at the period end
-- Step 2  DATA      sum the matched rows into (line, column) cells, applying the display sign
-- Step 3  TOTALS    expand formulas down to data lines (totals of totals allowed) and sum
-- Step 4  GRID      every line x column in force, zero-filled, so layouts are complete
--
-- Effective dating: a metadata row applies when valid_from <= period_end <= valid_to.
-- Re-running an old period therefore reproduces the form as it was then.
-- =============================================================================

-- ----------------------------------------------------------------------------- 1. lineage
DELETE FROM rep_lineage;

INSERT INTO rep_lineage (period_end, entity_code, report_code, line_code, mapping_id,
                         account_code, counterparty_sector, residency, currency_type, balance)
SELECT
    q.period_end, tb.entity_code, r.report_code, m.line_code, m.mapping_id,
    tb.account_code, tb.counterparty_sector, tb.residency, tb.currency_type, tb.balance
FROM run_request q
JOIN trial_balance tb ON tb.period_end        = q.period_end
JOIN entity e         ON e.entity_code        = tb.entity_code
JOIN report r         ON r.jurisdiction_code  = e.jurisdiction_code
JOIN line_mapping m   ON m.report_code        = r.report_code
                     AND tb.account_code BETWEEN m.account_from AND m.account_to
                     AND (m.counterparty_sector IS NULL OR m.counterparty_sector = tb.counterparty_sector)
                     AND (m.residency           IS NULL OR m.residency           = tb.residency)
                     AND (m.currency_type       IS NULL OR m.currency_type       = tb.currency_type)
                     AND q.period_end BETWEEN m.valid_from AND COALESCE(m.valid_to, '9999-12-31');

-- ----------------------------------------------------------------------------- 2 to 4. cells
DELETE FROM rep_cell;

INSERT INTO rep_cell (period_end, entity_code, report_code, line_code, column_code,
                      line_order, column_order, line_type, value)
WITH RECURSIVE
-- lines in force for each requested period. If two versions of a line overlap (a release
-- forgot to end-date the old one) the newer version is used and control S04 reports it.
line_now AS (
    SELECT * FROM (
        SELECT q.period_end, l.*,
               ROW_NUMBER() OVER (PARTITION BY q.period_end, l.report_code, l.line_code ORDER BY l.valid_from DESC) AS version_rank
        FROM run_request q
        JOIN report_line l ON q.period_end BETWEEN l.valid_from AND COALESCE(l.valid_to, '9999-12-31')
    ) WHERE version_rank = 1
),
formula_now AS (
    SELECT q.period_end, f.*
    FROM run_request q
    JOIN line_formula f ON q.period_end BETWEEN f.valid_from AND COALESCE(f.valid_to, '9999-12-31')
),
-- step 2: data cells. A trial-balance row lands in every column whose filter it satisfies,
-- so it reaches both its dimension column and the total column.
data_cell AS (
    SELECT g.period_end, g.entity_code, g.report_code, g.line_code, c.column_code,
           SUM(g.balance * l.display_sign) AS value
    FROM rep_lineage g
    JOIN line_now l      ON l.period_end = g.period_end AND l.report_code = g.report_code
                        AND l.line_code = g.line_code AND l.line_type = 'DATA'
    JOIN report_column c ON c.report_code = g.report_code
                        AND (c.residency_filter IS NULL OR c.residency_filter = g.residency)
                        AND (c.currency_filter  IS NULL OR c.currency_filter  = g.currency_type)
    GROUP BY g.period_end, g.entity_code, g.report_code, g.line_code, c.column_code
),
-- step 3: flatten each total to its data lines, carrying the sign through nested totals
flat (period_end, report_code, total_line, component_line, sign) AS (
    SELECT period_end, report_code, line_code, component_line_code, operator
    FROM formula_now
    UNION ALL
    SELECT fl.period_end, fl.report_code, fl.total_line, f.component_line_code, fl.sign * f.operator
    FROM flat fl
    JOIN formula_now f ON f.period_end = fl.period_end AND f.report_code = fl.report_code
                      AND f.line_code = fl.component_line
),
total_cell AS (
    SELECT d.period_end, d.entity_code, d.report_code, fl.total_line AS line_code, d.column_code,
           SUM(fl.sign * d.value) AS value
    FROM flat fl
    JOIN data_cell d ON d.period_end = fl.period_end AND d.report_code = fl.report_code
                    AND d.line_code = fl.component_line
    GROUP BY d.period_end, d.entity_code, d.report_code, fl.total_line, d.column_code
),
value_cell AS (
    SELECT * FROM data_cell
    UNION ALL
    SELECT * FROM total_cell
)
-- step 4: the full grid for each entity that reports in the jurisdiction
SELECT
    l.period_end, e.entity_code, l.report_code, l.line_code, c.column_code,
    l.line_order, c.column_order, l.line_type,
    CASE WHEN l.line_type = 'HEADER' THEN NULL ELSE COALESCE(v.value, 0) END
FROM line_now l
JOIN report r        ON r.report_code = l.report_code
JOIN entity e        ON e.jurisdiction_code = r.jurisdiction_code
JOIN report_column c ON c.report_code = l.report_code
LEFT JOIN value_cell v ON v.period_end = l.period_end AND v.entity_code = e.entity_code
                      AND v.report_code = l.report_code AND v.line_code = l.line_code
                      AND v.column_code = c.column_code;
