-- =============================================================================
-- 70_controls.sql  |  data-quality, reconciliation and calculation controls
-- -----------------------------------------------------------------------------
-- One row per control in lcr_dq_result. failed_count = 0 means PASS.
--   DQxx  input data quality          (would normally block or flag the run)
--   RCxx  source-to-engine reconciliation (nothing lost, nothing counted twice)
--   CAxx  calculation integrity       (identities that must hold by construction)
--   RGxx  regulatory alerts           (the number is right, but needs attention)
-- =============================================================================

DELETE FROM lcr_dq_result;

-- DQ01 duplicate business keys ------------------------------------------------
INSERT INTO lcr_dq_result
SELECT 'DQ01', 'Duplicate business key in a position table', 'DATA_QUALITY', 'HIGH', COUNT(*),
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
       COALESCE(GROUP_CONCAT(tbl || ':' || id, '; '), 'No duplicates')
FROM (
    SELECT 'pos_cash_reserves' tbl, account_id id FROM pos_cash_reserves GROUP BY as_of_date, account_id HAVING COUNT(*) > 1
    UNION ALL SELECT 'pos_securities', security_id FROM pos_securities GROUP BY as_of_date, security_id HAVING COUNT(*) > 1
    UNION ALL SELECT 'pos_deposits', account_id FROM pos_deposits GROUP BY as_of_date, account_id HAVING COUNT(*) > 1
    UNION ALL SELECT 'pos_loans', loan_id FROM pos_loans GROUP BY as_of_date, loan_id HAVING COUNT(*) > 1
    UNION ALL SELECT 'pos_credit_lines', facility_id FROM pos_credit_lines GROUP BY as_of_date, facility_id HAVING COUNT(*) > 1
    UNION ALL SELECT 'pos_secured_funding', trade_id FROM pos_secured_funding GROUP BY as_of_date, trade_id HAVING COUNT(*) > 1
    UNION ALL SELECT 'pos_other_flows', item_id FROM pos_other_flows GROUP BY as_of_date, item_id HAVING COUNT(*) > 1
);

-- DQ02 negative balances ---------------------------------------------------------
INSERT INTO lcr_dq_result
SELECT 'DQ02', 'Negative balance or amount', 'DATA_QUALITY', 'HIGH', COUNT(*),
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
       COALESCE(GROUP_CONCAT(DISTINCT tbl), 'No negative amounts')
FROM (
    SELECT 'pos_cash_reserves' tbl FROM pos_cash_reserves WHERE amount < 0
    UNION ALL SELECT 'pos_securities' FROM pos_securities WHERE market_value < 0
    UNION ALL SELECT 'pos_deposits' FROM pos_deposits WHERE balance < 0
    UNION ALL SELECT 'pos_loans' FROM pos_loans WHERE outstanding_balance < 0
    UNION ALL SELECT 'pos_credit_lines' FROM pos_credit_lines WHERE limit_amount < 0 OR drawn_amount < 0
    UNION ALL SELECT 'pos_secured_funding' FROM pos_secured_funding WHERE cash_amount < 0
    UNION ALL SELECT 'pos_other_flows' FROM pos_other_flows WHERE amount < 0
);

-- DQ03 drawn amount above the facility limit ------------------------------------------
INSERT INTO lcr_dq_result
SELECT 'DQ03', 'Facility drawn amount exceeds its limit', 'DATA_QUALITY', 'MEDIUM', COUNT(*),
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
       COALESCE(GROUP_CONCAT(DISTINCT facility_id), 'All drawn amounts within limits')
FROM pos_credit_lines WHERE drawn_amount > limit_amount + 0.005;

-- DQ04 contractual date already passed ---------------------------------------------------
INSERT INTO lcr_dq_result
SELECT 'DQ04', 'Maturity or due date on or before the as-of date', 'DATA_QUALITY', 'MEDIUM', COUNT(*),
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
       COALESCE(GROUP_CONCAT(DISTINCT tbl), 'No stale contractual dates')
FROM (
    SELECT 'pos_securities' tbl FROM pos_securities WHERE maturity_date <= as_of_date
    UNION ALL SELECT 'pos_deposits' FROM pos_deposits WHERE maturity_date <= as_of_date
    UNION ALL SELECT 'pos_loans' FROM pos_loans WHERE maturity_date <= as_of_date
    UNION ALL SELECT 'pos_secured_funding' FROM pos_secured_funding WHERE maturity_date <= as_of_date
    UNION ALL SELECT 'pos_other_flows' FROM pos_other_flows WHERE due_date <= as_of_date
);

-- DQ05 code values missing from reference data --------------------------------------------
INSERT INTO lcr_dq_result
SELECT 'DQ05', 'Code value not found in reference data', 'DATA_QUALITY', 'HIGH', COUNT(*),
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
       COALESCE(GROUP_CONCAT(DISTINCT what), 'All codes recognised')
FROM (
    SELECT 'customer_type=' || customer_type what FROM pos_deposits
        WHERE customer_type NOT IN (SELECT counterparty_type FROM ref_counterparty_type)
    UNION ALL SELECT 'counterparty_type=' || counterparty_type FROM pos_loans
        WHERE counterparty_type NOT IN (SELECT counterparty_type FROM ref_counterparty_type)
    UNION ALL SELECT 'counterparty_type=' || counterparty_type FROM pos_credit_lines
        WHERE counterparty_type NOT IN (SELECT counterparty_type FROM ref_counterparty_type)
    UNION ALL SELECT 'counterparty_type=' || counterparty_type FROM pos_secured_funding
        WHERE counterparty_type NOT IN (SELECT counterparty_type FROM ref_counterparty_type)
    UNION ALL SELECT 'flow_type=' || flow_type FROM pos_other_flows
        WHERE flow_type NOT IN (SELECT flow_type FROM ref_flow_type)
    UNION ALL SELECT 'instrument_type=' || instrument_type FROM pos_securities
        WHERE instrument_type NOT IN (SELECT instrument_type FROM ref_instrument_type)
    UNION ALL SELECT 'issuer_type=' || issuer_type FROM pos_securities
        WHERE issuer_type NOT IN (SELECT issuer_type FROM ref_issuer_type)
    UNION ALL SELECT 'balance_type=' || balance_type FROM pos_cash_reserves
        WHERE balance_type NOT IN (SELECT instrument_type FROM ref_instrument_type)
);

-- DQ06 rating not on the scale ---------------------------------------------------------------
INSERT INTO lcr_dq_result
SELECT 'DQ06', 'Credit rating not on the rating scale', 'DATA_QUALITY', 'MEDIUM', COUNT(*),
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
       COALESCE(GROUP_CONCAT(DISTINCT credit_rating), 'All ratings recognised')
FROM pos_securities
WHERE credit_rating IS NOT NULL AND credit_rating NOT IN (SELECT credit_rating FROM ref_rating_scale);

-- DQ07 positions that fell through to a conservative default rule ------------------------------
INSERT INTO lcr_dq_result
SELECT 'DQ07', 'Position treated by a conservative default rule', 'DATA_QUALITY', 'HIGH', COUNT(*),
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
       COALESCE(GROUP_CONCAT(DISTINCT i.rule_id), 'No default-rule hits')
FROM lcr_item i
JOIN ref_cashflow_rule r ON r.rule_id = i.rule_id
WHERE r.rate_basis = 'CONSERVATIVE_DEFAULT';

-- RC01 every source row is in the engine output exactly once --------------------------------------
INSERT INTO lcr_dq_result
WITH src AS (
    SELECT 'CASH+SECURITY' src, (SELECT COUNT(*) FROM pos_cash_reserves) + (SELECT COUNT(*) FROM pos_securities) n
    UNION ALL SELECT 'DEPOSIT',  (SELECT COUNT(*) FROM pos_deposits)
    UNION ALL SELECT 'LOAN',     (SELECT COUNT(*) FROM pos_loans)
    UNION ALL SELECT 'FACILITY', (SELECT COUNT(*) FROM pos_credit_lines)
    UNION ALL SELECT 'SFT',      (SELECT COUNT(*) FROM pos_secured_funding)
    UNION ALL SELECT 'OTHER',    (SELECT COUNT(*) FROM pos_other_flows)
),
eng AS (
    SELECT 'CASH+SECURITY' src, COUNT(*) n FROM lcr_item WHERE component = 'HQLA'
    UNION ALL
    SELECT source, COUNT(*) FROM lcr_item
    WHERE component <> 'HQLA' AND source <> 'SECURITY' GROUP BY source
)
SELECT 'RC01', 'Row count: source positions equal engine items', 'RECONCILIATION', 'HIGH',
       SUM(CASE WHEN s.n <> COALESCE(e.n, 0) THEN 1 ELSE 0 END),
       CASE WHEN SUM(CASE WHEN s.n <> COALESCE(e.n, 0) THEN 1 ELSE 0 END) = 0 THEN 'PASS' ELSE 'FAIL' END,
       GROUP_CONCAT(s.src || ' ' || s.n || '/' || COALESCE(e.n, 0), '; ')
FROM src s LEFT JOIN eng e ON e.src = s.src;

-- RC02 amounts reconcile source to engine --------------------------------------------------------------
INSERT INTO lcr_dq_result
WITH src AS (
    SELECT 'CASH+SECURITY' src, (SELECT SUM(amount) FROM pos_cash_reserves) + (SELECT SUM(market_value) FROM pos_securities) amt
    UNION ALL SELECT 'DEPOSIT',  (SELECT SUM(balance) FROM pos_deposits)
    UNION ALL SELECT 'FACILITY', (SELECT SUM(MAX(limit_amount - drawn_amount, 0)) FROM pos_credit_lines)
    UNION ALL SELECT 'SFT',      (SELECT SUM(cash_amount) FROM pos_secured_funding)
    UNION ALL SELECT 'OTHER',    (SELECT SUM(amount) FROM pos_other_flows)
),
eng AS (
    SELECT 'CASH+SECURITY' src, SUM(unweighted_amount) amt FROM lcr_item WHERE component = 'HQLA'
    UNION ALL
    SELECT source, SUM(unweighted_amount) FROM lcr_item
    WHERE component <> 'HQLA' AND source IN ('DEPOSIT', 'FACILITY', 'SFT', 'OTHER') GROUP BY source
)
SELECT 'RC02', 'Amount: source balances equal engine unweighted amounts', 'RECONCILIATION', 'HIGH',
       SUM(CASE WHEN ABS(s.amt - COALESCE(e.amt, 0)) > 1 THEN 1 ELSE 0 END),
       CASE WHEN SUM(CASE WHEN ABS(s.amt - COALESCE(e.amt, 0)) > 1 THEN 1 ELSE 0 END) = 0 THEN 'PASS' ELSE 'FAIL' END,
       GROUP_CONCAT(s.src || ' diff ' || printf('%.2f', ABS(COALESCE(s.amt, 0) - COALESCE(e.amt, 0))), '; ')
FROM src s LEFT JOIN eng e ON e.src = s.src;

-- RC03 every reporting date has all seven source snapshots ------------------------------------------------
INSERT INTO lcr_dq_result
WITH cal AS (SELECT DISTINCT as_of_date FROM pos_deposits),
miss AS (
    SELECT c.as_of_date FROM cal c
    WHERE NOT EXISTS (SELECT 1 FROM pos_cash_reserves x   WHERE x.as_of_date = c.as_of_date)
       OR NOT EXISTS (SELECT 1 FROM pos_securities x      WHERE x.as_of_date = c.as_of_date)
       OR NOT EXISTS (SELECT 1 FROM pos_loans x           WHERE x.as_of_date = c.as_of_date)
       OR NOT EXISTS (SELECT 1 FROM pos_credit_lines x    WHERE x.as_of_date = c.as_of_date)
       OR NOT EXISTS (SELECT 1 FROM pos_secured_funding x WHERE x.as_of_date = c.as_of_date)
       OR NOT EXISTS (SELECT 1 FROM pos_other_flows x     WHERE x.as_of_date = c.as_of_date)
)
SELECT 'RC03', 'Snapshot completeness: all source tables present for every date', 'RECONCILIATION', 'HIGH',
       (SELECT COUNT(*) FROM miss),
       CASE WHEN (SELECT COUNT(*) FROM miss) = 0 THEN 'PASS' ELSE 'FAIL' END,
       (SELECT COUNT(*) FROM cal) || ' reporting dates checked';

-- RC04 day-on-day row-count swing above 10% ------------------------------------------------------------------
INSERT INTO lcr_dq_result
WITH cnt AS (
    SELECT 'pos_deposits' tbl, as_of_date, COUNT(*) n FROM pos_deposits GROUP BY as_of_date
    UNION ALL SELECT 'pos_loans', as_of_date, COUNT(*) FROM pos_loans GROUP BY as_of_date
    UNION ALL SELECT 'pos_securities', as_of_date, COUNT(*) FROM pos_securities GROUP BY as_of_date
    UNION ALL SELECT 'pos_credit_lines', as_of_date, COUNT(*) FROM pos_credit_lines GROUP BY as_of_date
    UNION ALL SELECT 'pos_secured_funding', as_of_date, COUNT(*) FROM pos_secured_funding GROUP BY as_of_date
    UNION ALL SELECT 'pos_other_flows', as_of_date, COUNT(*) FROM pos_other_flows GROUP BY as_of_date
),
swing AS (
    SELECT tbl, as_of_date, n, LAG(n) OVER (PARTITION BY tbl ORDER BY as_of_date) AS n_prev FROM cnt
)
SELECT 'RC04', 'Row count swing above 10% versus previous day', 'RECONCILIATION', 'MEDIUM',
       COUNT(*),
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'WARN' END,
       COALESCE(GROUP_CONCAT(tbl || ' ' || as_of_date, '; '), 'No swing above threshold')
FROM swing
WHERE n_prev IS NOT NULL AND ABS(n - n_prev) > 0.10 * n_prev;

-- CA01 HQLA composition respects the caps after adjustment -----------------------------------------------------
INSERT INTO lcr_dq_result
SELECT 'CA01', 'Level 2 at most 40% and Level 2B at most 15% of HQLA after caps', 'CALCULATION', 'HIGH',
       COUNT(*),
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
       'Max Level 2 share ' || printf('%.2f%%', (SELECT MAX(100.0 * (hqla - level_1) / hqla) FROM lcr_daily_summary WHERE hqla > 0))
       || '; max Level 2B share '
       || printf('%.2f%%', (SELECT MAX(100.0 * (level_2b - adj_l2b_cap) / hqla) FROM lcr_daily_summary WHERE hqla > 0))
FROM lcr_daily_summary s CROSS JOIN v_param p
WHERE s.hqla > 0
  AND (   (s.hqla - s.level_1)             > p.l2_cap_pct  / 100.0 * s.hqla + 0.01
       OR (s.level_2b - s.adj_l2b_cap)     > p.l2b_cap_pct / 100.0 * s.hqla + 0.01
       OR ABS(s.hqla - (s.level_1 + s.level_2a + s.level_2b - s.adj_l2b_cap - s.adj_l2_cap)) > 0.01);

-- CA02 net outflows: identity and inflow cap --------------------------------------------------------------------
INSERT INTO lcr_dq_result
SELECT 'CA02', 'Net outflows = outflows - capped inflows; capped inflows at most 75% of outflows', 'CALCULATION', 'HIGH',
       COUNT(*),
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
       'Max inflows / outflows ' || printf('%.1f%%', (SELECT MAX(100.0 * total_inflows / total_outflows) FROM lcr_daily_summary))
FROM lcr_daily_summary s CROSS JOIN v_param p
WHERE s.capped_inflows > p.inflow_cap_pct / 100.0 * s.total_outflows + 0.01
   OR ABS(s.net_outflows - (s.total_outflows - s.capped_inflows)) > 0.01
   OR s.net_outflows < (100 - p.inflow_cap_pct) / 100.0 * s.total_outflows - 0.01;

-- CA03 movement attribution has no residual ----------------------------------------------------------------------
INSERT INTO lcr_dq_result
WITH chk AS (
    SELECT m.as_of_date, m.lcr_change_pp, SUM(l.lcr_impact_pp) AS explained
    FROM lcr_movement_summary m JOIN lcr_movement_line l ON l.as_of_date = m.as_of_date
    GROUP BY m.as_of_date, m.lcr_change_pp
)
SELECT 'CA03', 'Movement explainer: line impacts sum to the change in the ratio', 'CALCULATION', 'HIGH',
       COALESCE(SUM(CASE WHEN ABS(lcr_change_pp - explained) > 1e-6 THEN 1 ELSE 0 END), 0),
       CASE WHEN COALESCE(SUM(CASE WHEN ABS(lcr_change_pp - explained) > 1e-6 THEN 1 ELSE 0 END), 0) = 0 THEN 'PASS' ELSE 'FAIL' END,
       CASE WHEN COUNT(*) = 0 THEN 'Single reporting date: no day pair to explain'
            ELSE COUNT(*) || ' day pairs; largest residual ' || printf('%.2e', MAX(ABS(lcr_change_pp - explained))) || ' pp' END
FROM chk;

-- CA04 driver lines and LIQ1 rows agree with the summary ---------------------------------------------------------------
INSERT INTO lcr_dq_result
WITH lines AS (
    SELECT as_of_date,
           SUM(CASE WHEN component = 'HQLA'    THEN weighted_amount ELSE 0 END) AS h,
           SUM(CASE WHEN component = 'OUTFLOW' THEN weighted_amount ELSE 0 END) AS o,
           SUM(CASE WHEN component = 'INFLOW'  THEN weighted_amount ELSE 0 END) AS i
    FROM lcr_daily_line GROUP BY as_of_date
),
liq AS (
    SELECT as_of_date,
           SUM(CASE WHEN row_no = 16 THEN weighted_amount END) AS r16,
           SUM(CASE WHEN row_no = 20 THEN weighted_amount END) AS r20
    FROM lcr_liq1_daily GROUP BY as_of_date
)
SELECT 'CA04', 'Driver lines and LIQ1 totals agree with the daily summary', 'CALCULATION', 'HIGH',
       COUNT(*),
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
       'HQLA, outflows, capped inflows, LIQ1 rows 16 and 20 compared for every date'
FROM lcr_daily_summary s
JOIN lines l ON l.as_of_date = s.as_of_date
JOIN liq   q ON q.as_of_date = s.as_of_date
WHERE ABS(l.h - s.hqla) > 0.01 OR ABS(l.o - s.total_outflows) > 0.01 OR ABS(l.i - s.capped_inflows) > 0.01
   OR ABS(q.r16 - s.total_outflows) > 0.01 OR ABS(q.r20 - s.total_inflows) > 0.01;

-- RG01 ratio below the regulatory minimum -------------------------------------------------------------------------------
INSERT INTO lcr_dq_result
SELECT 'RG01', 'LCR below the regulatory minimum', 'REGULATORY_ALERT', 'HIGH',
       COUNT(*),
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'ALERT' END,
       'Lowest daily LCR ' || printf('%.1f%%', (SELECT MIN(lcr_pct) FROM lcr_daily_summary))
       || ' on ' || (SELECT as_of_date FROM lcr_daily_summary ORDER BY lcr_pct LIMIT 1)
FROM lcr_daily_summary WHERE breach_flag = 'Y';

-- RG02 ratio inside the internal early-warning zone ------------------------------------------------------------------------
INSERT INTO lcr_dq_result
SELECT 'RG02', 'LCR below the internal early-warning trigger', 'REGULATORY_ALERT', 'MEDIUM',
       COUNT(*),
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'ALERT' END,
       COALESCE('Trigger ' || printf('%.0f%%', MAX(p.internal_trigger_pct)) || '; below on '
                || GROUP_CONCAT(s.as_of_date || ' (' || printf('%.1f%%', s.lcr_pct) || ')', ', '),
                'Never below the trigger')
FROM lcr_daily_summary s CROSS JOIN v_param p
WHERE s.lcr_pct < p.internal_trigger_pct;

-- RG03 a cap is binding (information for the reviewer) ---------------------------------------------------------------------
INSERT INTO lcr_dq_result
SELECT 'RG03', 'HQLA or inflow cap binding on one or more days', 'REGULATORY_ALERT', 'INFO',
       COUNT(*),
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'INFO' END,
       COALESCE('Binding from ' || MIN(as_of_date) || ' to ' || MAX(as_of_date) || ' (' || COUNT(*) || ' days)', 'No cap binding')
FROM lcr_daily_summary
WHERE l2b_cap_binding_flag = 'Y' OR l2_cap_binding_flag = 'Y' OR inflow_cap_binding_flag = 'Y';
