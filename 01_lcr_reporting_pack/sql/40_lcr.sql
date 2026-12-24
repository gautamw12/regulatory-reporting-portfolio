-- =============================================================================
-- 40_lcr.sql  |  caps, net cash outflows and the ratio
-- -----------------------------------------------------------------------------
-- Stock of HQLA (LCR30.38-30.39), with L1, L2A, L2B measured after haircuts:
--
--   adj_l2b_cap = MAX( L2B - 15/85 * (L1 + L2A),  L2B - 15/60 * L1,  0 )
--   adj_l2_cap  = MAX( L2A + L2B - adj_l2b_cap - 2/3 * L1,  0 )
--   HQLA        = L1 + L2A + L2B - adj_l2b_cap - adj_l2_cap
--
-- The fractions are derived from the cap parameters, so a jurisdiction with
-- different caps needs a parameter change only:
--   15/85 = L2B_CAP / (100 - L2B_CAP)      15/60 = L2B_CAP / (100 - L2_CAP)
--   2/3   = L2_CAP  / (100 - L2_CAP)
--
-- Net cash outflows (LCR40.1) = outflows - MIN( inflows, 75% * outflows )
-- LCR = HQLA / net cash outflows
--
-- Scope note: the caps are applied to the stock as held. The adjustment for
-- unwinding short-term securities financing transactions (LCR30.34-30.37) is
-- not implemented in this version - see BRD section 4.2.
--
-- Dialect note: the scalar MAX(a, b, c) / MIN(a, b) used here is GREATEST /
-- LEAST on most other platforms.
-- =============================================================================

DELETE FROM lcr_daily_summary;

INSERT INTO lcr_daily_summary
WITH cal AS (
    SELECT DISTINCT as_of_date FROM lcr_item
),
stock AS (
    SELECT
        as_of_date,
        SUM(CASE WHEN hqla_level = 'LEVEL_1'  THEN weighted_value ELSE 0 END) AS l1,
        SUM(CASE WHEN hqla_level = 'LEVEL_2A' THEN weighted_value ELSE 0 END) AS l2a,
        SUM(CASE WHEN hqla_level = 'LEVEL_2B' THEN weighted_value ELSE 0 END) AS l2b
    FROM lcr_hqla_item
    GROUP BY as_of_date
),
cap_2b AS (
    SELECT
        cal.as_of_date,
        COALESCE(s.l1, 0) AS l1, COALESCE(s.l2a, 0) AS l2a, COALESCE(s.l2b, 0) AS l2b,
        MAX(COALESCE(s.l2b, 0) - p.l2b_cap_pct / (100.0 - p.l2b_cap_pct) * (COALESCE(s.l1, 0) + COALESCE(s.l2a, 0)),
            COALESCE(s.l2b, 0) - p.l2b_cap_pct / (100.0 - p.l2_cap_pct)  *  COALESCE(s.l1, 0),
            0) AS adj_l2b_cap
    FROM cal
    CROSS JOIN v_param p
    LEFT JOIN stock s ON s.as_of_date = cal.as_of_date
),
cap_2 AS (
    SELECT
        c.*,
        MAX(c.l2a + c.l2b - c.adj_l2b_cap - p.l2_cap_pct / (100.0 - p.l2_cap_pct) * c.l1, 0) AS adj_l2_cap
    FROM cap_2b c
    CROSS JOIN v_param p
),
flows AS (
    SELECT
        as_of_date,
        SUM(CASE WHEN component = 'OUTFLOW' THEN weighted_amount ELSE 0 END) AS total_outflows,
        SUM(CASE WHEN component = 'INFLOW'  THEN weighted_amount ELSE 0 END) AS total_inflows
    FROM lcr_item
    GROUP BY as_of_date
),
calc AS (
    SELECT
        c.as_of_date, c.l1, c.l2a, c.l2b,
        c.l1 + c.l2a + c.l2b                                   AS hqla_pre_cap,
        c.adj_l2b_cap, c.adj_l2_cap,
        c.l1 + c.l2a + c.l2b - c.adj_l2b_cap - c.adj_l2_cap    AS hqla,
        f.total_outflows, f.total_inflows,
        p.inflow_cap_pct / 100.0 * f.total_outflows            AS inflow_cap_limit,
        MIN(f.total_inflows, p.inflow_cap_pct / 100.0 * f.total_outflows) AS capped_inflows,
        p.min_lcr_pct
    FROM cap_2 c
    JOIN flows f ON f.as_of_date = c.as_of_date
    CROSS JOIN v_param p
)
SELECT
    as_of_date, l1, l2a, l2b, hqla_pre_cap, adj_l2b_cap, adj_l2_cap, hqla,
    total_outflows, total_inflows, inflow_cap_limit, capped_inflows,
    total_outflows - capped_inflows                                              AS net_outflows,
    CASE WHEN total_outflows - capped_inflows > 0
         THEN 100.0 * hqla / (total_outflows - capped_inflows) END               AS lcr_pct,
    hqla - (total_outflows - capped_inflows)                                     AS surplus,
    CASE WHEN adj_l2b_cap > 0.005 THEN 'Y' ELSE 'N' END,
    CASE WHEN adj_l2_cap  > 0.005 THEN 'Y' ELSE 'N' END,
    CASE WHEN total_inflows - capped_inflows > 0.005 THEN 'Y' ELSE 'N' END,
    CASE WHEN total_outflows - capped_inflows > 0
              AND 100.0 * hqla / (total_outflows - capped_inflows) < min_lcr_pct THEN 'Y' ELSE 'N' END
FROM calc;

-- -----------------------------------------------------------------------------
-- Driver lines: the same numbers at the granularity used to explain movements.
-- Two synthetic lines carry the caps so that the lines always sum to the
-- numerator and the denominator:
--   H-CAP  = -(adj_l2b_cap + adj_l2_cap)       I-CAP = -(inflows cut by the 75% cap)
-- Every line exists for every date (zero-filled) so day-on-day joins are simple.
-- -----------------------------------------------------------------------------
DELETE FROM lcr_daily_line;

INSERT INTO lcr_daily_line (as_of_date, component, driver_line, unweighted_amount, weighted_amount)
SELECT
    s.as_of_date,
    dl.component,
    dl.driver_line,
    CASE WHEN dl.driver_line IN ('H-CAP', 'I-CAP') THEN 0 ELSE COALESCE(a.unweighted_amount, 0) END,
    CASE dl.driver_line
         WHEN 'H-CAP' THEN -(s.adj_l2b_cap + s.adj_l2_cap)
         WHEN 'I-CAP' THEN -(s.total_inflows - s.capped_inflows)
         ELSE COALESCE(a.weighted_amount, 0) END
FROM lcr_daily_summary s
CROSS JOIN ref_driver_line dl
LEFT JOIN (
    SELECT as_of_date, driver_line,
           SUM(CASE WHEN in_unweighted_flag = 'Y' THEN unweighted_amount ELSE 0 END) AS unweighted_amount,
           SUM(weighted_amount)                                                      AS weighted_amount
    FROM lcr_item
    GROUP BY as_of_date, driver_line
) a ON a.as_of_date = s.as_of_date AND a.driver_line = dl.driver_line;
