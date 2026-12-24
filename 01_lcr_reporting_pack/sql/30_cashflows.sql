-- =============================================================================
-- 30_cashflows.sql  |  apply run-off, drawdown and inflow rates
-- -----------------------------------------------------------------------------
-- One generic statement serves every source. The staging view supplies the
-- criteria; ref_cashflow_rule supplies the rate, the LIQ1 row and the driver
-- line. Changing a rate, or adding a treatment, is a change to rule rows.
--
-- Every source has a priority-999 default so no position can drop out of the
-- calculation. Defaults are conservative (100% outflow / 0% inflow) and each
-- hit is reported by control DQ07.
-- =============================================================================

DELETE FROM lcr_item WHERE component IN ('OUTFLOW', 'INFLOW');

INSERT INTO lcr_item (
    as_of_date, component, source, item_id, description, counterparty_type, rule_id, driver_line, liq1_row,
    unweighted_amount, rate_pct, weighted_amount, in_unweighted_flag, days_to_maturity)
SELECT
    as_of_date,
    CASE WHEN direction = 'OUT' THEN 'OUTFLOW' ELSE 'INFLOW' END,
    source, item_id, description, counterparty_type, rule_id, driver_line, liq1_row,
    amount,
    rate_pct,
    amount * rate_pct / 100.0,
    in_unweighted_flag,
    days_to_maturity
FROM (
    SELECT
        s.*,
        r.rule_id, r.rate_pct, r.in_unweighted_flag, r.liq1_row, r.driver_line,
        ROW_NUMBER() OVER (PARTITION BY s.as_of_date, s.source, s.direction, s.item_id ORDER BY r.priority) AS rule_rank
    FROM stg_cashflow s
    JOIN ref_cashflow_rule r
      ON r.source    = s.source
     AND r.direction = s.direction
     AND (r.cpty_group       IS NULL OR r.cpty_group       = s.cpty_group)
     AND (r.product_class    IS NULL OR r.product_class    = s.product_class)
     AND (r.stable_flag      IS NULL OR r.stable_flag      = s.stable_flag)
     AND (r.operational_flag IS NULL OR r.operational_flag = s.operational_flag)
     AND (r.insured_flag     IS NULL OR r.insured_flag     = s.insured_flag)
     AND (r.horizon_flag     IS NULL OR r.horizon_flag     = s.horizon_flag)
     AND (r.performing_flag  IS NULL OR r.performing_flag  = s.performing_flag)
) matched
WHERE rule_rank = 1;
