-- =============================================================================
-- 50_liq1.sql  |  Pillar 3 template LIQ1 (DIS85)
-- -----------------------------------------------------------------------------
-- Daily values per template row, then the simple average of the daily
-- observations in the reporting period.
--
--   Rows 2-20  unweighted = balances falling due or callable within 30 days
--              weighted   = after run-off / inflow rates
--   Row 1      weighted HQLA after haircuts, BEFORE the Level 2 / 2B caps
--   Row 21     HQLA after caps          Row 22  net outflows after the inflow cap
--   Row 23     average of the daily LCR observations - NOT row 21 / row 22
-- =============================================================================

DELETE FROM lcr_liq1_daily;

INSERT INTO lcr_liq1_daily (as_of_date, row_no, unweighted_amount, weighted_amount)
WITH leaf AS (
    SELECT as_of_date, liq1_row AS row_no,
           SUM(CASE WHEN in_unweighted_flag = 'Y' THEN unweighted_amount ELSE 0 END) AS unweighted_amount,
           SUM(weighted_amount)                                                      AS weighted_amount
    FROM lcr_item
    WHERE component IN ('OUTFLOW', 'INFLOW')
    GROUP BY as_of_date, liq1_row
),
total AS (
    SELECT l.as_of_date, r.total_row AS row_no,
           SUM(l.unweighted_amount) AS unweighted_amount,
           SUM(l.weighted_amount)   AS weighted_amount
    FROM leaf l
    JOIN ref_liq1_rollup r ON r.leaf_row = l.row_no
    GROUP BY l.as_of_date, r.total_row
),
adjusted AS (
    SELECT as_of_date,  1 AS row_no, NULL AS unweighted_amount, hqla_pre_cap AS weighted_amount FROM lcr_daily_summary
    UNION ALL
    SELECT as_of_date, 21, NULL, hqla         FROM lcr_daily_summary
    UNION ALL
    SELECT as_of_date, 22, NULL, net_outflows FROM lcr_daily_summary
    UNION ALL
    SELECT as_of_date, 23, NULL, lcr_pct      FROM lcr_daily_summary
),
combined AS (
    SELECT * FROM leaf
    UNION ALL SELECT * FROM total
    UNION ALL SELECT * FROM adjusted
)
SELECT
    s.as_of_date,
    t.row_no,
    CASE WHEN t.has_unweighted = 'Y' THEN COALESCE(c.unweighted_amount, 0) END,
    CASE WHEN t.row_no = 23 THEN c.weighted_amount ELSE COALESCE(c.weighted_amount, 0) END
FROM lcr_daily_summary s
CROSS JOIN ref_liq1_row t
LEFT JOIN combined c ON c.as_of_date = s.as_of_date AND c.row_no = t.row_no;

DELETE FROM lcr_liq1_report;

INSERT INTO lcr_liq1_report (period_start, period_end, row_no, section, label, unweighted_avg, weighted_avg, n_observations)
SELECT
    p.period_start, p.period_end, t.row_no, t.section, t.label,
    AVG(d.unweighted_amount),
    AVG(d.weighted_amount),
    COUNT(DISTINCT d.as_of_date)
FROM lcr_liq1_daily d
JOIN ref_liq1_row t ON t.row_no = d.row_no
CROSS JOIN v_param p
WHERE d.as_of_date BETWEEN p.period_start AND p.period_end
GROUP BY p.period_start, p.period_end, t.row_no, t.section, t.label;
