-- =============================================================================
-- 10_staging.sql  |  standardise the seven source tables into two shapes
-- -----------------------------------------------------------------------------
--   stg_hqla_candidate : everything that could be a liquid asset
--   stg_cashflow       : everything that could be a 30-day outflow or inflow
--
-- The staging views hold the DERIVATION rules (D01-D09 in the rule catalogue):
-- they turn raw attributes into the criteria that the rule tables match on.
-- Rates and haircuts are never hard-coded here - they live in ref_hqla_rule
-- and ref_cashflow_rule.
--
-- Dialect note: julianday() is the only SQLite-specific function used for
-- date arithmetic. On another platform replace it with DATEDIFF / date
-- subtraction; it appears only in this file.
-- =============================================================================

-- Run parameters pivoted to one row so every query can CROSS JOIN it.
DROP VIEW IF EXISTS v_param;
CREATE VIEW v_param AS
SELECT
    MAX(CASE WHEN param_name = 'HORIZON_DAYS'   THEN CAST(param_value AS INTEGER) END) AS horizon_days,
    MAX(CASE WHEN param_name = 'INFLOW_CAP_PCT' THEN CAST(param_value AS REAL)    END) AS inflow_cap_pct,
    MAX(CASE WHEN param_name = 'L2_CAP_PCT'     THEN CAST(param_value AS REAL)    END) AS l2_cap_pct,
    MAX(CASE WHEN param_name = 'L2B_CAP_PCT'    THEN CAST(param_value AS REAL)    END) AS l2b_cap_pct,
    MAX(CASE WHEN param_name = 'MIN_LCR_PCT'    THEN CAST(param_value AS REAL)    END) AS min_lcr_pct,
    MAX(CASE WHEN param_name = 'INTERNAL_TRIGGER_PCT' THEN CAST(param_value AS REAL) END) AS internal_trigger_pct,
    MAX(CASE WHEN param_name = 'PERIOD_START'   THEN param_value END)                  AS period_start,
    MAX(CASE WHEN param_name = 'PERIOD_END'     THEN param_value END)                  AS period_end
FROM run_parameter;

-- ----------------------------------------------------------------------------- HQLA candidates
-- D01  asset_group  = instrument type mapped through ref_instrument_type
-- D02  issuer_group = issuer type mapped through ref_issuer_type
-- D03  rating_rank  = credit rating mapped through ref_rating_scale (1 = AAA)
DROP VIEW IF EXISTS stg_hqla_candidate;
CREATE VIEW stg_hqla_candidate AS
SELECT
    c.as_of_date,
    'CASH'                                  AS source,
    c.account_id                            AS item_id,
    c.description,
    COALESCE(it.asset_group, 'UNKNOWN')     AS asset_group,
    'PUBLIC'                                AS issuer_group,
    NULL                                    AS credit_rating,
    NULL                                    AS rating_rank,
    0.0                                     AS risk_weight_pct,
    'N'                                     AS encumbered_flag,
    'Y'                                     AS treasury_control_flag,
    'N'                                     AS main_index_flag,
    NULL                                    AS maturity_date,
    c.amount                                AS market_value
FROM pos_cash_reserves c
LEFT JOIN ref_instrument_type it ON it.instrument_type = c.balance_type
UNION ALL
SELECT
    s.as_of_date,
    'SECURITY',
    s.security_id,
    s.security_name,
    COALESCE(it.asset_group, 'UNKNOWN'),
    COALESCE(iu.issuer_group, 'UNKNOWN'),
    s.credit_rating,
    rs.rating_rank,
    s.issuer_risk_weight_pct,
    s.encumbered_flag,
    s.treasury_control_flag,
    s.main_index_flag,
    s.maturity_date,
    s.market_value
FROM pos_securities s
LEFT JOIN ref_instrument_type it ON it.instrument_type = s.instrument_type
LEFT JOIN ref_issuer_type     iu ON iu.issuer_type     = s.issuer_type
LEFT JOIN ref_rating_scale    rs ON rs.credit_rating   = s.credit_rating;

-- ----------------------------------------------------------------------------- cash-flow candidates
-- Common shape. The meaning of cpty_group and product_class depends on source:
--
--   source     cpty_group                       product_class
--   DEPOSIT    ref_counterparty_type.deposit_group   deposit product type (informational)
--   SFT        ref_counterparty_type.sft_group       collateral class (MARGIN_NON_HQLA for margin loans on non-HQLA)
--   FACILITY   ref_counterparty_type.facility_group  CREDIT | LIQUIDITY | UNCOMMITTED
--   OTHER      n/a                                   flow type
--   LOAN       ref_counterparty_type.inflow_group    loan product type
--   SECURITY   n/a                                   ENCUMBERED or NULL
--
-- D04  horizon_flag = IN when the item falls due, or can be called, within HORIZON_DAYS.
--      Days are counted as (contractual date - as-of date); day 30 is inside the horizon.
--      Items already past their contractual date are kept IN (conservative) and raised by DQ04.
DROP VIEW IF EXISTS stg_cashflow;
CREATE VIEW stg_cashflow AS

-- Deposits ------------------------------------------------------------------
-- D05  stable_flag      = retail / small business AND fully insured AND (transactional account OR established relationship)
-- D06  operational_flag = only wholesale counterparties can hold operational deposits
-- D07  term deposits stay IN the horizon when the depositor has an early-withdrawal right
SELECT
    d.as_of_date,
    'DEPOSIT'                                           AS source,
    'OUT'                                               AS direction,
    d.account_id                                        AS item_id,
    COALESCE(d.customer_name, d.account_id)             AS description,
    d.customer_type                                     AS counterparty_type,
    COALESCE(c.deposit_group, 'UNKNOWN')                AS cpty_group,
    d.product_type                                      AS product_class,
    CASE WHEN c.deposit_group IN ('RETAIL', 'SME')
              AND d.insured_flag = 'Y'
              AND (d.transactional_flag = 'Y' OR d.relationship_flag = 'Y')
         THEN 'Y' ELSE 'N' END                          AS stable_flag,
    CASE WHEN d.operational_flag = 'Y'
              AND c.deposit_group NOT IN ('RETAIL', 'SME')
         THEN 'Y' ELSE 'N' END                          AS operational_flag,
    d.insured_flag                                      AS insured_flag,
    CASE WHEN d.maturity_date IS NULL THEN 'IN'
         WHEN julianday(d.maturity_date) - julianday(d.as_of_date) <= p.horizon_days THEN 'IN'
         WHEN d.early_withdrawal_flag = 'Y' THEN 'IN'
         ELSE 'OUT' END                                 AS horizon_flag,
    NULL                                                AS performing_flag,
    d.balance                                           AS amount,
    CAST(julianday(d.maturity_date) - julianday(d.as_of_date) AS INTEGER) AS days_to_maturity
FROM pos_deposits d
CROSS JOIN v_param p
LEFT JOIN ref_counterparty_type c ON c.counterparty_type = d.customer_type

UNION ALL
-- Repos (outflow), reverse repos and margin loans (inflow) ---------------------
SELECT
    s.as_of_date,
    'SFT',
    CASE WHEN s.trade_type = 'REPO' THEN 'OUT' ELSE 'IN' END,
    s.trade_id,
    s.trade_type || ' / ' || s.collateral_class || ' / ' || COALESCE(s.counterparty_name, ''),
    s.counterparty_type,
    COALESCE(c.sft_group, 'OTHER'),
    CASE WHEN s.trade_type = 'MARGIN_LOAN' AND s.collateral_class = 'NON_HQLA'
         THEN 'MARGIN_NON_HQLA' ELSE s.collateral_class END,
    NULL, NULL, NULL,
    CASE WHEN julianday(s.maturity_date) - julianday(s.as_of_date) <= p.horizon_days THEN 'IN' ELSE 'OUT' END,
    NULL,
    s.cash_amount,
    CAST(julianday(s.maturity_date) - julianday(s.as_of_date) AS INTEGER)
FROM pos_secured_funding s
CROSS JOIN v_param p
LEFT JOIN ref_counterparty_type c ON c.counterparty_type = s.counterparty_type

UNION ALL
-- Credit and liquidity facilities ---------------------------------------------
-- D08  the exposure is the undrawn amount (limit - drawn, floored at zero);
--      an uncommitted facility is a contingent obligation, not a committed facility
SELECT
    f.as_of_date,
    'FACILITY',
    'OUT',
    f.facility_id,
    COALESCE(f.counterparty_name, f.facility_id),
    f.counterparty_type,
    COALESCE(c.facility_group, 'UNKNOWN'),
    CASE WHEN f.committed_flag = 'N' THEN 'UNCOMMITTED' ELSE f.facility_type END,
    NULL, NULL, NULL,
    'IN',
    NULL,
    MAX(f.limit_amount - f.drawn_amount, 0),
    NULL
FROM pos_credit_lines f
LEFT JOIN ref_counterparty_type c ON c.counterparty_type = f.counterparty_type

UNION ALL
-- Other contractual and contingent items -----------------------------------------
-- An unrecognised flow type is treated as an outflow (conservative) and raised by DQ05.
SELECT
    o.as_of_date,
    'OTHER',
    COALESCE(ft.direction, 'OUT'),
    o.item_id,
    o.description,
    NULL,
    NULL,
    o.flow_type,
    NULL, NULL, NULL,
    CASE WHEN o.due_date IS NULL THEN 'IN'
         WHEN julianday(o.due_date) - julianday(o.as_of_date) <= p.horizon_days THEN 'IN'
         ELSE 'OUT' END,
    NULL,
    o.amount,
    CAST(julianday(o.due_date) - julianday(o.as_of_date) AS INTEGER)
FROM pos_other_flows o
CROSS JOIN v_param p
LEFT JOIN ref_flow_type ft ON ft.flow_type = o.flow_type

UNION ALL
-- Loans ---------------------------------------------------------------------------
-- D09  contractual inflow within the horizon =
--        the outstanding balance, if the loan matures inside the horizon; otherwise
--        the next contractual payment, if it falls due inside the horizon; otherwise nothing.
--      Revolving loans (no maturity date) therefore contribute only their minimum payment.
SELECT
    l.as_of_date,
    'LOAN',
    'IN',
    l.loan_id,
    COALESCE(l.counterparty_name, l.loan_id) || ' / ' || l.product_type,
    l.counterparty_type,
    COALESCE(c.inflow_group, 'UNKNOWN'),
    l.product_type,
    NULL, NULL, NULL,
    CASE WHEN l.maturity_date IS NOT NULL
              AND julianday(l.maturity_date) - julianday(l.as_of_date) <= p.horizon_days THEN 'IN'
         WHEN l.next_payment_date IS NOT NULL
              AND julianday(l.next_payment_date) - julianday(l.as_of_date) <= p.horizon_days
              AND COALESCE(l.next_payment_amount, 0) > 0 THEN 'IN'
         ELSE 'OUT' END,
    l.performing_flag,
    CASE WHEN l.product_type = 'NOSTRO_OPERATIONAL' THEN l.outstanding_balance
         WHEN l.maturity_date IS NOT NULL
              AND julianday(l.maturity_date) - julianday(l.as_of_date) <= p.horizon_days THEN l.outstanding_balance
         WHEN l.next_payment_date IS NOT NULL
              AND julianday(l.next_payment_date) - julianday(l.as_of_date) <= p.horizon_days
              THEN COALESCE(l.next_payment_amount, 0)
         ELSE 0 END,
    CAST(julianday(l.maturity_date) - julianday(l.as_of_date) AS INTEGER)
FROM pos_loans l
CROSS JOIN v_param p
LEFT JOIN ref_counterparty_type c ON c.counterparty_type = l.counterparty_type

UNION ALL
-- Securities that are NOT in the HQLA stock: redemption within the horizon is an inflow.
-- Reads the classification result, so 20_hqla.sql must run before 30_cashflows.sql.
SELECT
    h.as_of_date,
    'SECURITY',
    'IN',
    h.item_id,
    h.description,
    NULL,
    NULL,
    CASE WHEN h.exclusion_reason = 'ENCUMBERED' THEN 'ENCUMBERED' END,
    NULL, NULL, NULL,
    CASE WHEN julianday(h.maturity_date) - julianday(h.as_of_date) <= p.horizon_days THEN 'IN' ELSE 'OUT' END,
    NULL,
    h.market_value,
    CAST(julianday(h.maturity_date) - julianday(h.as_of_date) AS INTEGER)
FROM lcr_hqla_item h
CROSS JOIN v_param p
WHERE h.source = 'SECURITY'
  AND h.hqla_level = 'NON_HQLA'
  AND h.maturity_date IS NOT NULL;
