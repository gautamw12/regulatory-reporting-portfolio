-- =============================================================================
-- 20_hqla.sql  |  classify liquid assets and apply haircuts
-- -----------------------------------------------------------------------------
-- Every candidate is matched against ref_hqla_rule. A NULL criterion matches
-- anything; the lowest priority number wins. Eligibility exclusions (encumbered,
-- not under treasury control) carry the lowest numbers so they are tested first.
-- H990 is a catch-all, so every candidate gets exactly one rule.
--
-- A NULL attribute never satisfies a range criterion (an unrated bond cannot
-- pass a rating test), so missing data always falls towards NON_HQLA.
-- =============================================================================

DELETE FROM lcr_hqla_item;

INSERT INTO lcr_hqla_item (
    as_of_date, source, item_id, description, asset_group, issuer_group, credit_rating, risk_weight_pct,
    maturity_date, market_value, rule_id, hqla_level, haircut_pct, weighted_value, exclusion_reason, driver_line)
SELECT
    as_of_date, source, item_id, description, asset_group, issuer_group, credit_rating, risk_weight_pct,
    maturity_date, market_value, rule_id, hqla_level, haircut_pct,
    market_value * (100.0 - haircut_pct) / 100.0,
    exclusion_reason, driver_line
FROM (
    SELECT
        c.*,
        r.rule_id, r.hqla_level, r.haircut_pct, r.exclusion_reason, r.driver_line,
        ROW_NUMBER() OVER (PARTITION BY c.as_of_date, c.source, c.item_id ORDER BY r.priority) AS rule_rank
    FROM stg_hqla_candidate c
    JOIN ref_hqla_rule r
      ON (r.asset_group           IS NULL OR r.asset_group           = c.asset_group)
     AND (r.issuer_group          IS NULL OR r.issuer_group          = c.issuer_group)
     AND (r.encumbered_flag       IS NULL OR r.encumbered_flag       = c.encumbered_flag)
     AND (r.treasury_control_flag IS NULL OR r.treasury_control_flag = c.treasury_control_flag)
     AND (r.rw_min_excl           IS NULL OR c.risk_weight_pct       >  r.rw_min_excl)
     AND (r.rw_max_incl           IS NULL OR c.risk_weight_pct       <= r.rw_max_incl)
     AND (r.rating_rank_min       IS NULL OR c.rating_rank           >= r.rating_rank_min)
     AND (r.rating_rank_max       IS NULL OR c.rating_rank           <= r.rating_rank_max)
     AND (r.main_index_flag       IS NULL OR r.main_index_flag       = c.main_index_flag)
) matched
WHERE rule_rank = 1;

-- Audit trail: HQLA items join the cash-flow items in lcr_item.
DELETE FROM lcr_item;

INSERT INTO lcr_item (
    as_of_date, component, source, item_id, description, counterparty_type, rule_id, driver_line, liq1_row,
    unweighted_amount, rate_pct, weighted_amount, in_unweighted_flag, days_to_maturity)
SELECT
    as_of_date, 'HQLA', source, item_id, description, issuer_group, rule_id, driver_line, 1,
    market_value,
    100.0 - haircut_pct,
    weighted_value,
    CASE WHEN hqla_level = 'NON_HQLA' THEN 'N' ELSE 'Y' END,
    CAST(julianday(maturity_date) - julianday(as_of_date) AS INTEGER)
FROM lcr_hqla_item;
