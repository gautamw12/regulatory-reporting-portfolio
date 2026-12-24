-- =============================================================================
-- 20_controls.sql  |  structural controls and regulator validation rules
-- -----------------------------------------------------------------------------
-- Structural controls (S01-S07) are the same for every jurisdiction. They ask
-- whether the metadata is complete and the rendering is faithful to the ledger.
-- They use semantic tags to find "total assets" or "net profit" in any layout.
--
-- Validation rules (V-...) are metadata: each regulator's own cross-checks,
-- expressed as  sum(left terms) = sum(right terms)  within a tolerance.
-- =============================================================================

DELETE FROM rep_control_result;

-- S01 trial balance balances -----------------------------------------------------
INSERT INTO rep_control_result
SELECT q.period_end, 'S01', 'Trial balance: debits equal credits for every entity',
       COALESCE(SUM(CASE WHEN ABS(t.net) > 0.5 THEN 1 ELSE 0 END), 0),
       CASE WHEN COALESCE(SUM(CASE WHEN ABS(t.net) > 0.5 THEN 1 ELSE 0 END), 0) = 0 THEN 'PASS' ELSE 'FAIL' END,
       COALESCE(GROUP_CONCAT(t.entity_code || ' net ' || printf('%.0f', t.net), '; '), 'No trial balance loaded')
FROM run_request q
LEFT JOIN (SELECT period_end, entity_code, SUM(balance) AS net FROM trial_balance GROUP BY period_end, entity_code) t
       ON t.period_end = q.period_end
GROUP BY q.period_end;

-- S02 every account is in the chart of accounts ----------------------------------------
INSERT INTO rep_control_result
SELECT q.period_end, 'S02', 'Trial balance accounts exist in the chart of accounts',
       COUNT(DISTINCT x.account_code),
       CASE WHEN COUNT(DISTINCT x.account_code) = 0 THEN 'PASS' ELSE 'FAIL' END,
       COALESCE(GROUP_CONCAT(DISTINCT x.account_code), 'All accounts recognised')
FROM run_request q
LEFT JOIN (SELECT tb.period_end, tb.account_code FROM trial_balance tb
           WHERE tb.account_code NOT IN (SELECT account_code FROM gl_account)) x ON x.period_end = q.period_end
GROUP BY q.period_end;

-- S03 completeness: each trial-balance row feeds exactly one line of each report that should contain it.
--     Balance-sheet forms take every account (P&L accounts arrive as current-year profit);
--     P&L forms take income and expense accounts only.
INSERT INTO rep_control_result
WITH expected AS (
    SELECT tb.period_end, tb.entity_code, r.report_code, tb.account_code, tb.counterparty_sector,
           tb.residency, tb.currency_type, tb.balance
    FROM run_request q
    JOIN trial_balance tb ON tb.period_end = q.period_end
    JOIN gl_account a     ON a.account_code = tb.account_code
    JOIN entity e         ON e.entity_code = tb.entity_code
    JOIN report r         ON r.jurisdiction_code = e.jurisdiction_code
    WHERE r.statement_type = 'BS' OR a.account_class IN ('INCOME', 'EXPENSE')
),
hits AS (
    SELECT x.period_end, x.entity_code, x.report_code, x.account_code, x.counterparty_sector, x.balance,
           COUNT(g.mapping_id) AS n
    FROM expected x
    LEFT JOIN rep_lineage g ON g.period_end = x.period_end AND g.entity_code = x.entity_code
                           AND g.report_code = x.report_code AND g.account_code = x.account_code
                           AND g.counterparty_sector = x.counterparty_sector
                           AND g.residency = x.residency AND g.currency_type = x.currency_type
    GROUP BY x.period_end, x.entity_code, x.report_code, x.account_code, x.counterparty_sector,
             x.residency, x.currency_type, x.balance
)
SELECT q.period_end, 'S03', 'Mapping completeness: every ledger row feeds exactly one line per report',
       COUNT(h.account_code),
       CASE WHEN COUNT(h.account_code) = 0 THEN 'PASS' ELSE 'FAIL' END,
       COALESCE(GROUP_CONCAT(DISTINCT h.report_code || ' ' || h.account_code || '/' || h.counterparty_sector
                             || CASE WHEN h.n = 0 THEN ' unmapped' ELSE ' mapped ' || h.n || ' times' END),
                'Every row mapped exactly once')
FROM run_request q
LEFT JOIN hits h ON h.period_end = q.period_end AND h.n <> 1
GROUP BY q.period_end;

-- S04 metadata integrity -----------------------------------------------------------------
INSERT INTO rep_control_result
WITH line_now AS (
    SELECT q.period_end, l.report_code, l.line_code, l.line_type
    FROM run_request q JOIN report_line l ON q.period_end BETWEEN l.valid_from AND COALESCE(l.valid_to, '9999-12-31')
),
issues AS (
    -- a line code in force twice
    SELECT period_end, report_code || ' ' || line_code || ' defined twice' AS issue
    FROM line_now GROUP BY period_end, report_code, line_code HAVING COUNT(*) > 1
    UNION ALL
    -- mapping to a line that is not a DATA line in force
    SELECT q.period_end, m.mapping_id || ' maps to ' || m.report_code || ' ' || m.line_code || ' which is not a data line'
    FROM run_request q
    JOIN line_mapping m ON q.period_end BETWEEN m.valid_from AND COALESCE(m.valid_to, '9999-12-31')
    LEFT JOIN line_now l ON l.period_end = q.period_end AND l.report_code = m.report_code
                        AND l.line_code = m.line_code AND l.line_type = 'DATA'
    WHERE l.line_code IS NULL
    UNION ALL
    -- formula on a line that is not a TOTAL, or with a component that does not exist
    SELECT q.period_end, f.report_code || ' ' || f.line_code || ' formula references ' || f.component_line_code
    FROM run_request q
    JOIN line_formula f ON q.period_end BETWEEN f.valid_from AND COALESCE(f.valid_to, '9999-12-31')
    LEFT JOIN line_now t ON t.period_end = q.period_end AND t.report_code = f.report_code
                        AND t.line_code = f.line_code AND t.line_type = 'TOTAL'
    LEFT JOIN line_now c ON c.period_end = q.period_end AND c.report_code = f.report_code
                        AND c.line_code = f.component_line_code AND c.line_type IN ('DATA', 'TOTAL')
    WHERE t.line_code IS NULL OR c.line_code IS NULL
    UNION ALL
    -- total line with no formula
    SELECT l.period_end, l.report_code || ' ' || l.line_code || ' is a total with no formula'
    FROM line_now l
    WHERE l.line_type = 'TOTAL'
      AND NOT EXISTS (SELECT 1 FROM line_formula f WHERE f.report_code = l.report_code AND f.line_code = l.line_code
                      AND l.period_end BETWEEN f.valid_from AND COALESCE(f.valid_to, '9999-12-31'))
    UNION ALL
    -- data line with no mapping
    SELECT l.period_end, l.report_code || ' ' || l.line_code || ' is a data line with no mapping'
    FROM line_now l
    WHERE l.line_type = 'DATA'
      AND NOT EXISTS (SELECT 1 FROM line_mapping m WHERE m.report_code = l.report_code AND m.line_code = l.line_code
                      AND l.period_end BETWEEN m.valid_from AND COALESCE(m.valid_to, '9999-12-31'))
)
SELECT q.period_end, 'S04', 'Metadata integrity: lines, mappings and formulas are consistent',
       COUNT(i.issue),
       CASE WHEN COUNT(i.issue) = 0 THEN 'PASS' ELSE 'FAIL' END,
       COALESCE(GROUP_CONCAT(i.issue, '; '), 'No issues')
FROM run_request q LEFT JOIN issues i ON i.period_end = q.period_end
GROUP BY q.period_end;

-- S05-S07 the rendered form agrees with the ledger, whatever its layout ----------------------------
INSERT INTO rep_control_result
WITH ledger AS (
    SELECT tb.period_end, tb.entity_code,
           SUM(CASE WHEN a.account_class = 'ASSET' THEN tb.balance ELSE 0 END)                          AS total_assets,
           -SUM(CASE WHEN a.account_class <> 'ASSET' THEN tb.balance ELSE 0 END)                         AS total_liab_equity,
           -SUM(CASE WHEN a.account_class IN ('INCOME', 'EXPENSE') THEN tb.balance ELSE 0 END)           AS net_profit
    FROM trial_balance tb JOIN gl_account a ON a.account_code = tb.account_code
    GROUP BY tb.period_end, tb.entity_code
),
tagged AS (
    SELECT c.period_end, c.entity_code, c.report_code, l.semantic_tag, c.value
    FROM rep_cell c
    JOIN report_line l   ON l.report_code = c.report_code AND l.line_code = c.line_code
                        AND c.period_end BETWEEN l.valid_from AND COALESCE(l.valid_to, '9999-12-31')
    JOIN report_column k ON k.report_code = c.report_code AND k.column_code = c.column_code AND k.is_total = 'Y'
    WHERE l.semantic_tag IS NOT NULL
),
cmp AS (
    SELECT t.period_end, t.entity_code, t.report_code, t.semantic_tag, t.value,
           CASE t.semantic_tag WHEN 'TOTAL_ASSETS' THEN g.total_assets
                               WHEN 'TOTAL_LIAB_EQUITY' THEN g.total_liab_equity
                               WHEN 'NET_PROFIT' THEN g.net_profit END AS ledger_value
    FROM tagged t JOIN ledger g ON g.period_end = t.period_end AND g.entity_code = t.entity_code
),
ctl (control_id, semantic_tag, control_name) AS (
    VALUES ('S05', 'TOTAL_ASSETS',      'Reported total assets equal ledger assets'),
           ('S06', 'TOTAL_LIAB_EQUITY', 'Reported total liabilities and equity equal ledger liabilities, equity and current-year result'),
           ('S07', 'NET_PROFIT',        'Reported profit after tax equals ledger income less expenses')
)
SELECT q.period_end, ctl.control_id, ctl.control_name,
       COALESCE(SUM(CASE WHEN ABS(c.value - c.ledger_value) > 0.5 THEN 1 ELSE 0 END), 0),
       CASE WHEN COUNT(c.value) = 0 THEN 'FAIL'
            WHEN SUM(CASE WHEN ABS(c.value - c.ledger_value) > 0.5 THEN 1 ELSE 0 END) = 0 THEN 'PASS' ELSE 'FAIL' END,
       COALESCE(GROUP_CONCAT(c.report_code || ' ' || printf('%,d', CAST(c.value AS INTEGER))
                             || CASE WHEN ABS(c.value - c.ledger_value) > 0.5
                                     THEN ' vs ledger ' || printf('%,d', CAST(c.ledger_value AS INTEGER)) ELSE '' END, '; '),
                'No line carries this tag')
FROM run_request q
CROSS JOIN ctl
LEFT JOIN cmp c ON c.period_end = q.period_end AND c.semantic_tag = ctl.semantic_tag
GROUP BY q.period_end, ctl.control_id, ctl.control_name;

-- ----------------------------------------------------------------------------- validation rules
DELETE FROM rep_validation_result;

INSERT INTO rep_validation_result
WITH period_seq AS (
    SELECT period_end, LAG(period_end) OVER (ORDER BY period_end) AS prev_period
    FROM (SELECT DISTINCT period_end FROM trial_balance)
),
term AS (
    SELECT q.period_end, e.entity_code, vr.rule_id, vt.side, vt.multiplier,
           CASE WHEN vt.period_offset = 0 THEN q.period_end ELSE p.prev_period END AS term_period,
           vt.report_code, vt.line_code, vt.column_code
    FROM run_request q
    JOIN period_seq p       ON p.period_end = q.period_end
    JOIN validation_rule vr ON q.period_end BETWEEN vr.valid_from AND COALESCE(vr.valid_to, '9999-12-31')
    JOIN validation_term vt ON vt.rule_id = vr.rule_id
    JOIN report r           ON r.report_code = vt.report_code
    JOIN entity e           ON e.jurisdiction_code = r.jurisdiction_code
),
evaluated AS (
    SELECT t.period_end, t.entity_code, t.rule_id,
           SUM(CASE WHEN t.side = 'L' THEN t.multiplier * c.value ELSE 0 END) AS lhs,
           SUM(CASE WHEN t.side = 'R' THEN t.multiplier * c.value ELSE 0 END) AS rhs,
           COUNT(*) AS n_terms, COUNT(c.value) AS n_found
    FROM term t
    LEFT JOIN rep_cell c ON c.period_end = t.term_period AND c.entity_code = t.entity_code
                        AND c.report_code = t.report_code AND c.line_code = t.line_code
                        AND c.column_code = t.column_code
    GROUP BY t.period_end, t.entity_code, t.rule_id
)
SELECT
    v.period_end, v.entity_code, v.rule_id, vr.rule_name, vr.rule_type, vr.severity,
    CASE WHEN v.n_found = v.n_terms THEN v.lhs END,
    CASE WHEN v.n_found = v.n_terms THEN v.rhs END,
    CASE WHEN v.n_found = v.n_terms THEN v.lhs - v.rhs END,
    vr.tolerance,
    CASE WHEN v.n_found < v.n_terms THEN 'NOT_RUN'                     -- a term is unavailable, e.g. no previous period
         WHEN ABS(v.lhs - v.rhs) <= vr.tolerance THEN 'PASS'
         WHEN vr.severity = 'ERROR' THEN 'FAIL'
         ELSE 'WARN' END
FROM evaluated v
JOIN validation_rule vr ON vr.rule_id = v.rule_id;
