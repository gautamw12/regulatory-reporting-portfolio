-- =============================================================================
-- 60_movement.sql  |  day-on-day movement explainer
-- -----------------------------------------------------------------------------
-- Question answered every morning: "the ratio moved by x points - why?"
--
-- With H = HQLA, N = net cash outflows, 0 = previous day, 1 = today:
--
--   LCR1 - LCR0  =  (H1 - H0) / N0          numerator effect
--                +  H1/N1 - H1/N0           denominator effect
--
-- The split is exact (no residual). Each effect is then allocated to driver
-- lines in proportion to the line's own change:
--
--   HQLA line i     impact = 100 * dH_i / N0
--   outflow line j  impact = -100 * H1 * dO_j / (N0 * N1)
--   inflow line k   impact = +100 * H1 * dI_k / (N0 * N1)
--
-- because H1/N1 - H1/N0 = -H1 * (N1 - N0) / (N0 * N1) and N = outflows - capped
-- inflows. The cap lines (H-CAP, I-CAP) are ordinary lines here, so a cap that
-- starts to bind shows up as its own driver. Line impacts sum to the change in
-- the ratio; control CA03 proves it on every run.
-- =============================================================================

DELETE FROM lcr_movement_summary;

INSERT INTO lcr_movement_summary
WITH seq AS (
    SELECT s.*, LAG(as_of_date) OVER (ORDER BY as_of_date) AS prev_date
    FROM lcr_daily_summary s
)
SELECT
    c.as_of_date, c.prev_date,
    p.lcr_pct, c.lcr_pct, c.lcr_pct - p.lcr_pct,
    p.hqla, c.hqla, c.hqla - p.hqla,
    p.net_outflows, c.net_outflows, c.net_outflows - p.net_outflows,
    100.0 * (c.hqla - p.hqla) / p.net_outflows,
    100.0 * (c.hqla / c.net_outflows - c.hqla / p.net_outflows)
FROM seq c
JOIN lcr_daily_summary p ON p.as_of_date = c.prev_date
WHERE p.net_outflows > 0 AND c.net_outflows > 0;

-- ----------------------------------------------------------------------------- by driver line
DELETE FROM lcr_movement_line;

INSERT INTO lcr_movement_line
SELECT
    m.as_of_date, m.prev_date, c.component, c.driver_line,
    p.weighted_amount, c.weighted_amount, c.weighted_amount - p.weighted_amount,
    CASE c.component
         WHEN 'HQLA'    THEN  100.0 * (c.weighted_amount - p.weighted_amount) / m.net_prev
         WHEN 'OUTFLOW' THEN -100.0 * m.hqla_curr * (c.weighted_amount - p.weighted_amount) / (m.net_prev * m.net_curr)
         WHEN 'INFLOW'  THEN  100.0 * m.hqla_curr * (c.weighted_amount - p.weighted_amount) / (m.net_prev * m.net_curr)
    END
FROM lcr_movement_summary m
JOIN lcr_daily_line c ON c.as_of_date = m.as_of_date
JOIN lcr_daily_line p ON p.as_of_date = m.prev_date AND p.driver_line = c.driver_line;

-- ----------------------------------------------------------------------------- by position
-- The 25 positions with the largest effect on the ratio each day, with a reason:
--   NEW                 not on the book yesterday
--   MATURED_OR_CLOSED   on the book yesterday, not today
--   ROLLED_OVER         a maturing trade replaced the same day by a new trade with the same
--                       counterparty, product and treatment - shown once, at its net effect
--   ENTERED_30D_WINDOW  crossed into the 30-day horizon (rule moved from an out-of-horizon rule)
--   LEFT_30D_WINDOW     rolled or extended beyond the horizon
--   BECAME_ELIGIBLE / BECAME_INELIGIBLE   liquid asset changed HQLA status
--   RECLASSIFIED        any other change of rule
--   BALANCE_CHANGE      same rule, different amount
-- Position impacts use pre-cap amounts; the cap effect is shown on its own line.
DELETE FROM lcr_movement_item;

INSERT INTO lcr_movement_item
WITH keys AS (
    SELECT m.as_of_date, m.prev_date, i.component, i.source, i.item_id
    FROM lcr_movement_summary m JOIN lcr_item i ON i.as_of_date = m.as_of_date
    UNION
    SELECT m.as_of_date, m.prev_date, i.component, i.source, i.item_id
    FROM lcr_movement_summary m JOIN lcr_item i ON i.as_of_date = m.prev_date
),
joined AS (
    SELECT
        k.as_of_date, k.prev_date, k.component, k.source, k.item_id,
        COALESCE(c.description, p.description)              AS description,
        COALESCE(c.driver_line, p.driver_line)              AS driver_line,
        p.rule_id                                           AS rule_prev,
        c.rule_id                                           AS rule_curr,
        p.in_unweighted_flag                                AS flag_prev,
        c.in_unweighted_flag                                AS flag_curr,
        COALESCE(p.unweighted_amount, 0)                    AS unweighted_prev,
        COALESCE(c.unweighted_amount, 0)                    AS unweighted_curr,
        COALESCE(p.weighted_amount, 0)                      AS weighted_prev,
        COALESCE(c.weighted_amount, 0)                      AS weighted_curr
    FROM keys k
    LEFT JOIN lcr_item c ON c.as_of_date = k.as_of_date AND c.component = k.component
                        AND c.source = k.source AND c.item_id = k.item_id
    LEFT JOIN lcr_item p ON p.as_of_date = k.prev_date AND p.component = k.component
                        AND p.source = k.source AND p.item_id = k.item_id
),
classified AS (
    SELECT
        j.as_of_date, j.prev_date, j.component, j.source, j.item_id, j.description, j.driver_line,
        j.rule_prev, j.rule_curr, j.unweighted_prev, j.unweighted_curr, j.weighted_prev, j.weighted_curr,
        CASE
            WHEN j.rule_prev IS NULL THEN 'NEW'
            WHEN j.rule_curr IS NULL THEN 'MATURED_OR_CLOSED'
            WHEN j.rule_prev <> j.rule_curr AND j.component = 'HQLA' AND j.flag_prev = 'N' AND j.flag_curr = 'Y' THEN 'BECAME_ELIGIBLE'
            WHEN j.rule_prev <> j.rule_curr AND j.component = 'HQLA' AND j.flag_prev = 'Y' AND j.flag_curr = 'N' THEN 'BECAME_INELIGIBLE'
            WHEN j.rule_prev <> j.rule_curr AND rp.horizon_flag = 'OUT' AND COALESCE(rc.horizon_flag, 'IN') <> 'OUT' THEN 'ENTERED_30D_WINDOW'
            WHEN j.rule_prev <> j.rule_curr AND rc.horizon_flag = 'OUT' AND COALESCE(rp.horizon_flag, 'IN') <> 'OUT' THEN 'LEFT_30D_WINDOW'
            WHEN j.rule_prev <> j.rule_curr THEN 'RECLASSIFIED'
            WHEN ABS(j.weighted_curr - j.weighted_prev) > 0.005 THEN 'BALANCE_CHANGE'
            ELSE 'NO_CHANGE'
        END AS reason_code
    FROM joined j
    LEFT JOIN ref_cashflow_rule rp ON rp.rule_id = j.rule_prev
    LEFT JOIN ref_cashflow_rule rc ON rc.rule_id = j.rule_curr
),
-- Roll-overs: exactly one trade matured and one new trade started for the same
-- counterparty / product (same description) and component on the same day.
rolls AS (
    SELECT
        as_of_date, prev_date, component, source, description,
        MAX(CASE WHEN reason_code = 'NEW' THEN item_id END)               AS new_id,
        MAX(CASE WHEN reason_code = 'MATURED_OR_CLOSED' THEN item_id END) AS old_id,
        MAX(CASE WHEN reason_code = 'NEW' THEN driver_line END)           AS driver_line,
        MAX(rule_prev) AS rule_prev, MAX(rule_curr) AS rule_curr,
        SUM(unweighted_prev) AS unweighted_prev, SUM(unweighted_curr) AS unweighted_curr,
        SUM(weighted_prev)   AS weighted_prev,   SUM(weighted_curr)   AS weighted_curr
    FROM classified
    WHERE reason_code IN ('NEW', 'MATURED_OR_CLOSED') AND source IN ('LOAN', 'SFT')
    GROUP BY as_of_date, prev_date, component, source, description
    HAVING SUM(CASE WHEN reason_code = 'NEW' THEN 1 ELSE 0 END) = 1
       AND SUM(CASE WHEN reason_code = 'MATURED_OR_CLOSED' THEN 1 ELSE 0 END) = 1
),
netted AS (
    SELECT c.as_of_date, c.prev_date, c.component, c.source, c.item_id, c.description, c.driver_line,
           c.rule_prev, c.rule_curr, c.unweighted_prev, c.unweighted_curr, c.weighted_prev, c.weighted_curr, c.reason_code
    FROM classified c
    LEFT JOIN rolls r ON r.as_of_date = c.as_of_date AND r.component = c.component AND r.source = c.source
                     AND r.description = c.description AND c.item_id IN (r.new_id, r.old_id)
    WHERE r.new_id IS NULL AND c.reason_code <> 'NO_CHANGE'
    UNION ALL
    SELECT as_of_date, prev_date, component, source, new_id, description || ' (rolled from ' || old_id || ')', driver_line,
           rule_prev, rule_curr, unweighted_prev, unweighted_curr, weighted_prev, weighted_curr, 'ROLLED_OVER'
    FROM rolls
),
scored AS (
    SELECT
        n.*,
        n.weighted_curr - n.weighted_prev AS delta_weighted,
        CASE n.component
             WHEN 'HQLA'    THEN  100.0 * (n.weighted_curr - n.weighted_prev) / m.net_prev
             WHEN 'OUTFLOW' THEN -100.0 * m.hqla_curr * (n.weighted_curr - n.weighted_prev) / (m.net_prev * m.net_curr)
             WHEN 'INFLOW'  THEN  100.0 * m.hqla_curr * (n.weighted_curr - n.weighted_prev) / (m.net_prev * m.net_curr)
        END AS lcr_impact_pp
    FROM netted n
    JOIN lcr_movement_summary m ON m.as_of_date = n.as_of_date
),
ranked AS (
    SELECT s.*,
           ROW_NUMBER() OVER (PARTITION BY s.as_of_date ORDER BY ABS(s.lcr_impact_pp) DESC, s.item_id) AS impact_rank
    FROM scored s
)
SELECT
    as_of_date, prev_date, component, source, item_id, description, driver_line, rule_prev, rule_curr,
    unweighted_prev, unweighted_curr, weighted_prev, weighted_curr, delta_weighted, lcr_impact_pp,
    reason_code, impact_rank
FROM ranked
WHERE impact_rank <= 25;

-- ----------------------------------------------------------------------------- one-line commentary
-- A first draft of the daily note: headline, the largest numerator and denominator
-- driver lines, the largest single position, and any cap that switched on or off.
-- (printf formatting is SQLite-specific; the numbers come from the tables above.)
DELETE FROM lcr_movement_commentary;

INSERT INTO lcr_movement_commentary (as_of_date, commentary)
WITH top_hqla AS (
    SELECT l.as_of_date, dl.line_name, l.delta_weighted,
           ROW_NUMBER() OVER (PARTITION BY l.as_of_date ORDER BY ABS(l.lcr_impact_pp) DESC) AS rn
    FROM lcr_movement_line l JOIN ref_driver_line dl ON dl.driver_line = l.driver_line
    WHERE l.component = 'HQLA'
),
top_net AS (
    SELECT l.as_of_date, dl.line_name, l.delta_weighted, l.component,
           ROW_NUMBER() OVER (PARTITION BY l.as_of_date ORDER BY ABS(l.lcr_impact_pp) DESC) AS rn
    FROM lcr_movement_line l JOIN ref_driver_line dl ON dl.driver_line = l.driver_line
    WHERE l.component IN ('OUTFLOW', 'INFLOW')
),
top_item AS (
    SELECT * FROM lcr_movement_item WHERE impact_rank = 1
)
SELECT
    m.as_of_date,
    printf('LCR %.1f%% to %.1f%% (%+.1f pp). ', m.lcr_prev, m.lcr_curr, ROUND(m.lcr_change_pp, 1) + 0.0)
    || printf('HQLA %+,d m (%+.1f pp); largest driver %s (%+,d m). ',
              CAST(ROUND(m.hqla_change / 1e6) AS INTEGER), ROUND(m.numerator_effect_pp, 1) + 0.0,
              h.line_name, CAST(ROUND(h.delta_weighted / 1e6) AS INTEGER))
    || printf('Net outflows %+,d m (%+.1f pp); largest driver %s (%+,d m). ',
              CAST(ROUND(m.net_change / 1e6) AS INTEGER), ROUND(m.denominator_effect_pp, 1) + 0.0,
              n.line_name, CAST(ROUND(n.delta_weighted / 1e6) AS INTEGER))
    || COALESCE(printf('Largest position: %s %s, %s, weighted %+,d m (%+.1f pp). ',
              t.item_id, t.description, t.reason_code,
              CAST(ROUND(t.delta_weighted / 1e6) AS INTEGER), ROUND(t.lcr_impact_pp, 1) + 0.0), '')
    || CASE WHEN c.l2b_cap_binding_flag = 'Y' AND p.l2b_cap_binding_flag = 'N' THEN 'Level 2B cap (15%) became binding. '
            WHEN c.l2b_cap_binding_flag = 'N' AND p.l2b_cap_binding_flag = 'Y' THEN 'Level 2B cap (15%) no longer binding. '
            ELSE '' END
    || CASE WHEN c.l2_cap_binding_flag = 'Y' AND p.l2_cap_binding_flag = 'N' THEN 'Level 2 cap (40%) became binding. '
            WHEN c.l2_cap_binding_flag = 'N' AND p.l2_cap_binding_flag = 'Y' THEN 'Level 2 cap (40%) no longer binding. '
            ELSE '' END
    || CASE WHEN c.inflow_cap_binding_flag = 'Y' AND p.inflow_cap_binding_flag = 'N' THEN 'Inflow cap (75%) became binding. '
            WHEN c.inflow_cap_binding_flag = 'N' AND p.inflow_cap_binding_flag = 'Y' THEN 'Inflow cap (75%) no longer binding. '
            ELSE '' END
    || CASE WHEN c.breach_flag = 'Y' THEN 'RATIO BELOW MINIMUM. ' ELSE '' END
FROM lcr_movement_summary m
JOIN lcr_daily_summary c ON c.as_of_date = m.as_of_date
JOIN lcr_daily_summary p ON p.as_of_date = m.prev_date
LEFT JOIN top_hqla h ON h.as_of_date = m.as_of_date AND h.rn = 1
LEFT JOIN top_net  n ON n.as_of_date = m.as_of_date AND n.rn = 1
LEFT JOIN top_item t ON t.as_of_date = m.as_of_date;
