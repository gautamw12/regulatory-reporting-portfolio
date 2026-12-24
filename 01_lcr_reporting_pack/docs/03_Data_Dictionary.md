# Data Dictionary — LCR Reporting Pack

| | |
|---|---|
| Document | 03 — Data dictionary |
| Version | 1.0 |
| Generated from | `sql/00_schema.sql` and the descriptions in `src/build_docs.py` |

> Regenerate with `python src/build_docs.py`. The build fails if any column lacks a description.

## 1. Conventions

- **Dates** are ISO text, `YYYY-MM-DD`. One snapshot per business day; `as_of_date` is close of business.
- **Amounts** are in reporting-currency units (USD), not thousands or millions. Reports convert to millions.
- **Flags** are `Y` or `N`.
- **Keys**: every source table is unique on `as_of_date` plus its own identifier. Control DQ01 tests this.
- **Empty values**: an empty maturity date means "no contractual maturity". An empty rating means "unrated".
  Missing data never makes a treatment more favourable (see Rule Catalogue, section 1).
- **Layers**: `pos_` source positions, `ref_` reference and rule tables, `lcr_` engine output.

## 2. Table inventory

| Table | Layer | Content | Owner / produced by | Business key |
|---|---|---|---|---|
| `pos_cash_reserves` | Source | Cash and central bank balances | Treasury ledger / central bank statement | as_of_date + account_id |
| `pos_securities` | Source | Securities held by the bank (own portfolio) | Securities sub-ledger and collateral management system | as_of_date + security_id |
| `pos_deposits` | Source | Customer and interbank deposits. Retail and small-business balances are pooled by segment; wholesale is one row per account | Core banking system | as_of_date + account_id |
| `pos_loans` | Source | Loans, placements and nostro balances | Loan system and treasury system | as_of_date + loan_id |
| `pos_credit_lines` | Source | Credit and liquidity facilities granted to customers | Limits system | as_of_date + facility_id |
| `pos_secured_funding` | Source | Repos, reverse repos and margin loans | Treasury / securities financing system | as_of_date + trade_id |
| `pos_other_flows` | Source | Other contractual and contingent items: derivatives, own debt, payables, trade finance | Treasury, derivatives and finance systems | as_of_date + item_id |
| `run_parameter` | Reference | Run parameters: horizon, caps, minimum ratio, disclosure period | Liquidity reporting team | param_name |
| `ref_rating_scale` | Reference | Rating scale with a numeric rank so that rating tests are simple comparisons | Liquidity reporting team | credit_rating |
| `ref_instrument_type` | Reference | Maps source instrument and balance types to the asset groups used by HQLA rules | Liquidity reporting team | instrument_type |
| `ref_issuer_type` | Reference | Maps issuer types to the issuer groups used by HQLA rules | Liquidity reporting team | issuer_type |
| `ref_counterparty_type` | Reference | Maps counterparty types to the four groupings the Basel text uses for deposits, facilities, inflows and secured funding | Liquidity reporting team | counterparty_type |
| `ref_flow_type` | Reference | Direction (outflow or inflow) of each other-flow type | Liquidity reporting team | flow_type |
| `ref_driver_line` | Reference | Lines used by the movement explainer | Liquidity reporting team | driver_line |
| `ref_liq1_row` | Reference | Rows of disclosure template LIQ1 | Basel DIS85 | row_no |
| `ref_liq1_rollup` | Reference | Which leaf rows add up to each LIQ1 total row | Basel DIS85 | total_row + leaf_row |
| `ref_hqla_rule` | Rule | HQLA classification and haircut rules | Liquidity policy owner; change-controlled | rule_id |
| `ref_cashflow_rule` | Rule | Run-off, drawdown and inflow rate rules | Liquidity policy owner; change-controlled | rule_id |
| `lcr_hqla_item` | Output | Every liquid-asset candidate with its level, haircut and the rule applied | 20_hqla.sql | as_of_date + source + item_id |
| `lcr_item` | Output | Audit trail: every position, every day, with the rule applied and the weighted amount | 20_hqla.sql, 30_cashflows.sql | as_of_date + component + source + item_id |
| `lcr_daily_summary` | Output | One row per day: stock, caps, flows, net outflows, ratio, flags | 40_lcr.sql | as_of_date |
| `lcr_daily_line` | Output | Daily amounts by driver line, including the two cap lines | 40_lcr.sql | as_of_date + driver_line |
| `lcr_liq1_daily` | Output | Daily value of each LIQ1 row | 50_liq1.sql | as_of_date + row_no |
| `lcr_liq1_report` | Output | LIQ1 disclosure values: simple averages over the period | 50_liq1.sql | row_no |
| `lcr_movement_summary` | Output | Day-on-day change in the ratio split into numerator and denominator effects | 60_movement.sql | as_of_date |
| `lcr_movement_line` | Output | Day-on-day change by driver line with its effect on the ratio | 60_movement.sql | as_of_date + driver_line |
| `lcr_movement_item` | Output | The 25 positions with the largest effect on the ratio each day, with a reason code | 60_movement.sql | as_of_date + impact_rank |
| `lcr_movement_commentary` | Output | One-paragraph draft commentary per day | 60_movement.sql | as_of_date |
| `lcr_dq_result` | Output | Result of each control for the run | 70_controls.sql | check_id |

## 3. Source position tables

### `pos_cash_reserves`

Cash and central bank balances.

| Column | Type | Required | Description |
|---|---|---|---|
| `as_of_date` | TEXT | Yes | Reporting date of the snapshot (close of business) |
| `account_id` | TEXT | Yes | Ledger account identifier |
| `balance_type` | TEXT | Yes | COINS_BANKNOTES, CB_RESERVES (can be drawn down in stress) or CB_REQUIRED_RESERVES (cannot) |
| `description` | TEXT | No | Free-text description |
| `currency` | TEXT | Yes | Currency of the amount. Version 1.0 holds reporting currency (USD) only |
| `amount` | REAL | Yes | Balance at close of business |

### `pos_securities`

Securities held by the bank (own portfolio).

| Column | Type | Required | Description |
|---|---|---|---|
| `as_of_date` | TEXT | Yes | Reporting date of the snapshot (close of business) |
| `security_id` | TEXT | Yes | Internal position identifier |
| `isin` | TEXT | No | Security identifier (synthetic, ZZ prefix) |
| `security_name` | TEXT | No | Issuer and maturity year |
| `issuer_type` | TEXT | Yes | Issuer classification; must exist in ref_issuer_type |
| `instrument_type` | TEXT | Yes | Instrument classification; must exist in ref_instrument_type |
| `issuer_risk_weight_pct` | REAL | No | Basel standardised credit risk weight of the issuer (0, 20, 50, 100). Empty for equities |
| `credit_rating` | TEXT | No | Long-term external rating; must exist in ref_rating_scale. Empty when unrated |
| `currency` | TEXT | Yes | Currency of the amount. Version 1.0 holds reporting currency (USD) only |
| `market_value` | REAL | Yes | Current market value. The haircut is applied to this amount |
| `maturity_date` | TEXT | No | Contractual maturity date; empty when there is none |
| `encumbered_flag` | TEXT | Yes | Y when pledged or otherwise not freely transferable. Encumbered assets are not HQLA (LCR30.16) |
| `treasury_control_flag` | TEXT | Yes | Y when the liquidity management function can monetise the asset (LCR30.13 to LCR30.25) |
| `main_index_flag` | TEXT | Yes | Y when the equity is a constituent of a major stock index |

### `pos_deposits`

Customer and interbank deposits. Retail and small-business balances are pooled by segment; wholesale is one row per account.

| Column | Type | Required | Description |
|---|---|---|---|
| `as_of_date` | TEXT | Yes | Reporting date of the snapshot (close of business) |
| `account_id` | TEXT | Yes | Account or pool identifier |
| `customer_id` | TEXT | No | Customer identifier; POOLED for segment pools |
| `customer_name` | TEXT | No | Customer name or pool description |
| `customer_type` | TEXT | Yes | Depositor classification; must exist in ref_counterparty_type |
| `product_type` | TEXT | Yes | CURRENT, SAVINGS, TERM, VOSTRO or CUSTODY_CASH |
| `currency` | TEXT | Yes | Currency of the amount. Version 1.0 holds reporting currency (USD) only |
| `balance` | REAL | Yes | Balance at close of business |
| `insured_flag` | TEXT | Yes | Y when fully covered by an effective deposit insurance scheme |
| `transactional_flag` | TEXT | Yes | Y when salaries are credited to, or payments made from, the account |
| `relationship_flag` | TEXT | Yes | Y when the depositor has other established relationships with the bank that make withdrawal unlikely |
| `operational_flag` | TEXT | Yes | Y when held for clearing, custody or cash-management services. Honoured for wholesale depositors only |
| `maturity_date` | TEXT | No | Contractual maturity date; empty when there is none |
| `early_withdrawal_flag` | TEXT | Yes | Y when a term deposit can be withdrawn within 30 days without a significant penalty |

### `pos_loans`

Loans, placements and nostro balances.

| Column | Type | Required | Description |
|---|---|---|---|
| `as_of_date` | TEXT | Yes | Reporting date of the snapshot (close of business) |
| `loan_id` | TEXT | Yes | Loan, pool or account identifier |
| `counterparty_type` | TEXT | Yes | Counterparty classification; must exist in ref_counterparty_type |
| `counterparty_name` | TEXT | No | Counterparty name, or a segment description for pooled rows |
| `product_type` | TEXT | Yes | MORTGAGE, PERSONAL, CREDIT_CARD, TERM_LOAN, TRADE_LOAN, INTERBANK_PLACEMENT or NOSTRO_OPERATIONAL |
| `currency` | TEXT | Yes | Currency of the amount. Version 1.0 holds reporting currency (USD) only |
| `outstanding_balance` | REAL | Yes | Principal outstanding |
| `performing_flag` | TEXT | Yes | N when past due or impaired; such loans generate no inflow |
| `maturity_date` | TEXT | No | Contractual maturity date; empty when there is none |
| `next_payment_date` | TEXT | No | Date of the next contractual instalment or minimum payment |
| `next_payment_amount` | REAL | No | Amount of that payment (principal and interest) |

### `pos_credit_lines`

Credit and liquidity facilities granted to customers.

| Column | Type | Required | Description |
|---|---|---|---|
| `as_of_date` | TEXT | Yes | Reporting date of the snapshot (close of business) |
| `facility_id` | TEXT | Yes | Facility or pool identifier |
| `counterparty_type` | TEXT | Yes | Counterparty classification; must exist in ref_counterparty_type |
| `counterparty_name` | TEXT | No | Counterparty name, or a segment description for pooled rows |
| `facility_type` | TEXT | Yes | CREDIT (general lending commitment) or LIQUIDITY (back-up to refinance the customer's debt, LCR40.61) |
| `committed_flag` | TEXT | Yes | N when the bank can cancel unconditionally; treated as a contingent obligation |
| `currency` | TEXT | Yes | Currency of the amount. Version 1.0 holds reporting currency (USD) only |
| `limit_amount` | REAL | Yes | Committed or advised limit |
| `drawn_amount` | REAL | Yes | Amount drawn. Undrawn = limit less drawn, floored at zero |

### `pos_secured_funding`

Repos, reverse repos and margin loans.

| Column | Type | Required | Description |
|---|---|---|---|
| `as_of_date` | TEXT | Yes | Reporting date of the snapshot (close of business) |
| `trade_id` | TEXT | Yes | Trade identifier |
| `trade_type` | TEXT | Yes | REPO (bank borrows cash), REVERSE_REPO (bank lends cash) or MARGIN_LOAN |
| `counterparty_type` | TEXT | Yes | Counterparty classification; must exist in ref_counterparty_type |
| `counterparty_name` | TEXT | No | Counterparty name, or a segment description for pooled rows |
| `collateral_class` | TEXT | Yes | LCR class of the collateral: LEVEL_1, LEVEL_2A, LEVEL_2B_RMBS, LEVEL_2B_OTHER or NON_HQLA |
| `currency` | TEXT | Yes | Currency of the amount. Version 1.0 holds reporting currency (USD) only |
| `cash_amount` | REAL | Yes | Cash leg of the trade |
| `collateral_market_value` | REAL | No | Market value of the collateral (informational) |
| `maturity_date` | TEXT | Yes | Contractual maturity date; empty when there is none |

### `pos_other_flows`

Other contractual and contingent items: derivatives, own debt, payables, trade finance.

| Column | Type | Required | Description |
|---|---|---|---|
| `as_of_date` | TEXT | Yes | Reporting date of the snapshot (close of business) |
| `item_id` | TEXT | Yes | Business key of the position in its source table |
| `flow_type` | TEXT | Yes | Type of item; must exist in ref_flow_type |
| `description` | TEXT | No | Free-text description |
| `currency` | TEXT | Yes | Currency of the amount. Version 1.0 holds reporting currency (USD) only |
| `amount` | REAL | Yes | Contractual amount, or exposure amount for contingent items |
| `due_date` | TEXT | No | Contractual payment date. Empty when the amount is already a 30-day figure or the item is contingent |


## 4. Reference tables

### `run_parameter`

Run parameters: horizon, caps, minimum ratio, disclosure period.

| Column | Type | Required | Description |
|---|---|---|---|
| `param_name` | TEXT | Yes | Parameter name |
| `param_value` | TEXT | Yes | Value, held as text |
| `description` | TEXT | No | Free-text description |

### `ref_rating_scale`

Rating scale with a numeric rank so that rating tests are simple comparisons.

| Column | Type | Required | Description |
|---|---|---|---|
| `credit_rating` | TEXT | Yes | Rating symbol |
| `rating_rank` | INTEGER | Yes | 1 = AAA; a higher number is a lower rating |
| `rating_band` | TEXT | No | Band used in the Basel text |

### `ref_instrument_type`

Maps source instrument and balance types to the asset groups used by HQLA rules.

| Column | Type | Required | Description |
|---|---|---|---|
| `instrument_type` | TEXT | Yes | Source instrument or balance type |
| `asset_group` | TEXT | Yes | Group tested by HQLA rules |
| `description` | TEXT | No | Free-text description |

### `ref_issuer_type`

Maps issuer types to the issuer groups used by HQLA rules.

| Column | Type | Required | Description |
|---|---|---|---|
| `issuer_type` | TEXT | Yes | Source issuer type |
| `issuer_group` | TEXT | Yes | PUBLIC, NON_FINANCIAL, FINANCIAL or SPV |
| `description` | TEXT | No | Free-text description |

### `ref_counterparty_type`

Maps counterparty types to the four groupings the Basel text uses for deposits, facilities, inflows and secured funding.

| Column | Type | Required | Description |
|---|---|---|---|
| `counterparty_type` | TEXT | Yes | Counterparty classification; must exist in ref_counterparty_type |
| `description` | TEXT | No | Free-text description |
| `deposit_group` | TEXT | Yes | Grouping for deposit run-off: RETAIL, SME, NON_FIN_WHOLESALE, FIN_AND_OTHER |
| `facility_group` | TEXT | Yes | Grouping for facility drawdown: RETAIL_SME, NON_FIN_WHOLESALE, BANK, OTHER_FINANCIAL, OTHER_LEGAL_ENTITY |
| `inflow_group` | TEXT | Yes | Grouping for loan inflows: RETAIL_SME, NON_FIN_WHOLESALE, FINANCIAL |
| `sft_group` | TEXT | Yes | Grouping for secured funding: CENTRAL_BANK, DOM_PUBLIC, OTHER |

### `ref_flow_type`

Direction (outflow or inflow) of each other-flow type.

| Column | Type | Required | Description |
|---|---|---|---|
| `flow_type` | TEXT | Yes | Other-flow type |
| `direction` | TEXT | Yes | OUT or IN |
| `description` | TEXT | No | Free-text description |

### `ref_driver_line`

Lines used by the movement explainer.

| Column | Type | Required | Description |
|---|---|---|---|
| `driver_line` | TEXT | Yes | Movement-explainer line; joins to ref_driver_line |
| `component` | TEXT | Yes | HQLA, OUTFLOW or INFLOW |
| `sort_order` | INTEGER | Yes | Display order |
| `line_name` | TEXT | Yes | Display name |

### `ref_liq1_row`

Rows of disclosure template LIQ1.

| Column | Type | Required | Description |
|---|---|---|---|
| `row_no` | INTEGER | Yes | LIQ1 row number (1 to 23) |
| `section` | TEXT | No | Template section |
| `label` | TEXT | No | Row label as in the template |
| `row_type` | TEXT | No | DATA, SUBTOTAL, TOTAL or ADJUSTED |
| `indent` | INTEGER | No | Indent level for display |
| `has_unweighted` | TEXT | No | N when the template shades the unweighted cell |
| `has_weighted` | TEXT | No | N when the template shades the weighted cell |

### `ref_liq1_rollup`

Which leaf rows add up to each LIQ1 total row.

| Column | Type | Required | Description |
|---|---|---|---|
| `total_row` | INTEGER | Yes | Sub-total or total row |
| `leaf_row` | INTEGER | Yes | Data row included in it |


## 5. Rule tables

### `ref_hqla_rule`

HQLA classification and haircut rules.

| Column | Type | Required | Description |
|---|---|---|---|
| `rule_id` | TEXT | Yes | Identifier of the rule applied; joins to the rule tables |
| `priority` | INTEGER | Yes | Order in which rules are tested; the lowest number that matches wins |
| `rule_name` | TEXT | Yes | Plain-language statement of the treatment |
| `asset_group` | TEXT | No | Criterion: asset group |
| `issuer_group` | TEXT | No | Criterion: issuer group |
| `encumbered_flag` | TEXT | No | Criterion: encumbrance |
| `treasury_control_flag` | TEXT | No | Criterion: control by the liquidity function |
| `rw_min_excl` | REAL | No | Criterion: issuer risk weight strictly above this value |
| `rw_max_incl` | REAL | No | Criterion: issuer risk weight at or below this value |
| `rating_rank_min` | INTEGER | No | Criterion: rating rank at or above (i.e. rating no better than) |
| `rating_rank_max` | INTEGER | No | Criterion: rating rank at or below (i.e. rating at least as good as) |
| `main_index_flag` | TEXT | No | Criterion: index membership |
| `hqla_level` | TEXT | Yes | Result: LEVEL_1, LEVEL_2A, LEVEL_2B or NON_HQLA |
| `haircut_pct` | REAL | Yes | Result: haircut applied to market value |
| `driver_line` | TEXT | Yes | Movement-explainer line; joins to ref_driver_line |
| `exclusion_reason` | TEXT | No | Result: reason code when the asset is not HQLA |
| `basel_ref` | TEXT | No | Paragraph of the Basel Framework that the rule implements |

### `ref_cashflow_rule`

Run-off, drawdown and inflow rate rules.

| Column | Type | Required | Description |
|---|---|---|---|
| `rule_id` | TEXT | Yes | Identifier of the rule applied; joins to the rule tables |
| `direction` | TEXT | Yes | OUT (outflow) or IN (inflow) |
| `source` | TEXT | Yes | Which source feeds the item: CASH, SECURITY, DEPOSIT, SFT, FACILITY, OTHER or LOAN |
| `priority` | INTEGER | Yes | Order in which rules are tested; the lowest number that matches wins |
| `rule_name` | TEXT | Yes | Plain-language statement of the treatment |
| `cpty_group` | TEXT | No | Criterion: counterparty grouping (meaning depends on source) |
| `product_class` | TEXT | No | Criterion: product, collateral or flow class (meaning depends on source) |
| `stable_flag` | TEXT | No | Criterion: derived stable-deposit flag |
| `operational_flag` | TEXT | No | Criterion: derived operational-deposit flag |
| `insured_flag` | TEXT | No | Criterion: deposit insurance |
| `horizon_flag` | TEXT | No | Criterion: IN when due or callable within the 30-day horizon, OUT otherwise |
| `performing_flag` | TEXT | No | Criterion: loan performance |
| `rate_pct` | REAL | Yes | Result: run-off, drawdown or inflow rate |
| `in_unweighted_flag` | TEXT | Yes | Result: Y when the balance is shown in the LIQ1 unweighted column |
| `liq1_row` | INTEGER | No | Row of template LIQ1 that the item reports in |
| `driver_line` | TEXT | Yes | Movement-explainer line; joins to ref_driver_line |
| `rate_basis` | TEXT | Yes | BASEL (rate set by the standard), NATIONAL_DISCRETION_ASSUMED (assumption), INTERNAL_POLICY or CONSERVATIVE_DEFAULT |
| `basel_ref` | TEXT | No | Paragraph of the Basel Framework that the rule implements |


## 6. Engine output tables

### `lcr_hqla_item`

Every liquid-asset candidate with its level, haircut and the rule applied.

| Column | Type | Required | Description |
|---|---|---|---|
| `as_of_date` | TEXT | No | Reporting date of the snapshot (close of business) |
| `source` | TEXT | No | Which source feeds the item: CASH, SECURITY, DEPOSIT, SFT, FACILITY, OTHER or LOAN |
| `item_id` | TEXT | No | Business key of the position in its source table |
| `description` | TEXT | No | Free-text description |
| `asset_group` | TEXT | No | Derived asset group (D01) |
| `issuer_group` | TEXT | No | Derived issuer group (D02) |
| `credit_rating` | TEXT | No | Rating as received |
| `risk_weight_pct` | REAL | No | Issuer risk weight as received |
| `maturity_date` | TEXT | No | Contractual maturity date; empty when there is none |
| `market_value` | REAL | No | Market value as received |
| `rule_id` | TEXT | No | Identifier of the rule applied; joins to the rule tables |
| `hqla_level` | TEXT | No | Level assigned |
| `haircut_pct` | REAL | No | Haircut assigned |
| `weighted_value` | REAL | No | Market value x (1 - haircut) |
| `exclusion_reason` | TEXT | No | Why the asset is not HQLA, when it is not |
| `driver_line` | TEXT | No | Movement-explainer line; joins to ref_driver_line |

### `lcr_item`

Audit trail: every position, every day, with the rule applied and the weighted amount.

| Column | Type | Required | Description |
|---|---|---|---|
| `as_of_date` | TEXT | Yes | Reporting date of the snapshot (close of business) |
| `component` | TEXT | Yes | HQLA, OUTFLOW or INFLOW |
| `source` | TEXT | Yes | Which source feeds the item: CASH, SECURITY, DEPOSIT, SFT, FACILITY, OTHER or LOAN |
| `item_id` | TEXT | Yes | Business key of the position in its source table |
| `description` | TEXT | No | Free-text description |
| `counterparty_type` | TEXT | No | Counterparty classification; must exist in ref_counterparty_type |
| `rule_id` | TEXT | Yes | Identifier of the rule applied; joins to the rule tables |
| `driver_line` | TEXT | Yes | Movement-explainer line; joins to ref_driver_line |
| `liq1_row` | INTEGER | No | Row of template LIQ1 that the item reports in |
| `unweighted_amount` | REAL | Yes | Balance before any rate or haircut |
| `rate_pct` | REAL | Yes | HQLA: 100 less haircut. Cash flows: run-off or inflow rate |
| `weighted_amount` | REAL | Yes | Balance after haircut (HQLA) or after run-off / inflow rate (cash flows) |
| `in_unweighted_flag` | TEXT | Yes | Y when the balance counts in the LIQ1 unweighted column |
| `days_to_maturity` | INTEGER | No | Calendar days from the reporting date to the contractual date |

### `lcr_daily_summary`

One row per day: stock, caps, flows, net outflows, ratio, flags.

| Column | Type | Required | Description |
|---|---|---|---|
| `as_of_date` | TEXT | Yes | Reporting date of the snapshot (close of business) |
| `level_1` | REAL | No | Level 1 assets |
| `level_2a` | REAL | No | Level 2A assets after the 15% haircut, before caps |
| `level_2b` | REAL | No | Level 2B assets after haircuts, before caps |
| `hqla_pre_cap` | REAL | No | Level 1 + 2A + 2B before caps (LIQ1 row 1) |
| `adj_l2b_cap` | REAL | No | Amount removed by the 15% Level 2B cap |
| `adj_l2_cap` | REAL | No | Amount removed by the 40% Level 2 cap |
| `hqla` | REAL | No | Stock of HQLA after caps: the numerator (LIQ1 row 21) |
| `total_outflows` | REAL | No | Total weighted outflows (LIQ1 row 16) |
| `total_inflows` | REAL | No | Total weighted inflows before the cap (LIQ1 row 20) |
| `inflow_cap_limit` | REAL | No | 75% of total outflows |
| `capped_inflows` | REAL | No | Lower of total inflows and the cap limit |
| `net_outflows` | REAL | No | Outflows less capped inflows: the denominator (LIQ1 row 22) |
| `lcr_pct` | REAL | No | HQLA / net outflows x 100. NULL when net outflows are zero |
| `surplus` | REAL | No | HQLA less net outflows |
| `l2b_cap_binding_flag` | TEXT | No | Y when the Level 2B cap removed anything |
| `l2_cap_binding_flag` | TEXT | No | Y when the Level 2 cap removed anything |
| `inflow_cap_binding_flag` | TEXT | No | Y when inflows exceeded the cap |
| `breach_flag` | TEXT | No | Y when the ratio is below the regulatory minimum |

### `lcr_daily_line`

Daily amounts by driver line, including the two cap lines.

| Column | Type | Required | Description |
|---|---|---|---|
| `as_of_date` | TEXT | Yes | Reporting date of the snapshot (close of business) |
| `component` | TEXT | No | HQLA, OUTFLOW or INFLOW |
| `driver_line` | TEXT | Yes | Movement-explainer line; joins to ref_driver_line |
| `unweighted_amount` | REAL | No | In-scope balance of the line |
| `weighted_amount` | REAL | No | Weighted amount of the line; the cap lines carry the (negative) cap effect |

### `lcr_liq1_daily`

Daily value of each LIQ1 row.

| Column | Type | Required | Description |
|---|---|---|---|
| `as_of_date` | TEXT | Yes | Reporting date of the snapshot (close of business) |
| `row_no` | INTEGER | Yes | LIQ1 row number (1 to 23) |
| `unweighted_amount` | REAL | No | Daily unweighted value; NULL where the template shades the cell |
| `weighted_amount` | REAL | No | Daily weighted value; row 23 holds the ratio in percent |

### `lcr_liq1_report`

LIQ1 disclosure values: simple averages over the period.

| Column | Type | Required | Description |
|---|---|---|---|
| `period_start` | TEXT | No | First day of the disclosure period |
| `period_end` | TEXT | No | Last day of the disclosure period |
| `row_no` | INTEGER | No | LIQ1 row number (1 to 23) |
| `section` | TEXT | No | Template section |
| `label` | TEXT | No | Row label |
| `unweighted_avg` | REAL | No | Simple average of the daily unweighted values |
| `weighted_avg` | REAL | No | Simple average of the daily weighted values; row 23 is the average of daily ratios |
| `n_observations` | INTEGER | No | Number of daily observations in the average |

### `lcr_movement_summary`

Day-on-day change in the ratio split into numerator and denominator effects.

| Column | Type | Required | Description |
|---|---|---|---|
| `as_of_date` | TEXT | Yes | Reporting date of the snapshot (close of business) |
| `prev_date` | TEXT | No | Previous reporting date |
| `lcr_prev` | REAL | No | Ratio on the previous date |
| `lcr_curr` | REAL | No | Ratio on the reporting date |
| `lcr_change_pp` | REAL | No | Change in percentage points |
| `hqla_prev` | REAL | No | HQLA on the previous date |
| `hqla_curr` | REAL | No | HQLA on the reporting date |
| `hqla_change` | REAL | No | Change in HQLA |
| `net_prev` | REAL | No | Net outflows on the previous date |
| `net_curr` | REAL | No | Net outflows on the reporting date |
| `net_change` | REAL | No | Change in net outflows |
| `numerator_effect_pp` | REAL | No | Part of the change due to HQLA: 100 x (H1 - H0) / N0 |
| `denominator_effect_pp` | REAL | No | Part of the change due to net outflows: 100 x (H1/N1 - H1/N0) |

### `lcr_movement_line`

Day-on-day change by driver line with its effect on the ratio.

| Column | Type | Required | Description |
|---|---|---|---|
| `as_of_date` | TEXT | Yes | Reporting date of the snapshot (close of business) |
| `prev_date` | TEXT | No | Previous reporting date |
| `component` | TEXT | No | HQLA, OUTFLOW or INFLOW |
| `driver_line` | TEXT | Yes | Movement-explainer line; joins to ref_driver_line |
| `weighted_prev` | REAL | No | Weighted amount on the previous reporting date |
| `weighted_curr` | REAL | No | Weighted amount on the reporting date |
| `delta_weighted` | REAL | No | Change in weighted amount |
| `lcr_impact_pp` | REAL | No | Effect of the change on the ratio, in percentage points (sign: positive raises the LCR) |

### `lcr_movement_item`

The 25 positions with the largest effect on the ratio each day, with a reason code.

| Column | Type | Required | Description |
|---|---|---|---|
| `as_of_date` | TEXT | No | Reporting date of the snapshot (close of business) |
| `prev_date` | TEXT | No | Previous reporting date |
| `component` | TEXT | No | HQLA, OUTFLOW or INFLOW |
| `source` | TEXT | No | Which source feeds the item: CASH, SECURITY, DEPOSIT, SFT, FACILITY, OTHER or LOAN |
| `item_id` | TEXT | No | Business key of the position in its source table |
| `description` | TEXT | No | Free-text description |
| `driver_line` | TEXT | No | Movement-explainer line; joins to ref_driver_line |
| `rule_prev` | TEXT | No | Rule on the previous date; empty for a new position |
| `rule_curr` | TEXT | No | Rule on the reporting date; empty for a matured position |
| `unweighted_prev` | REAL | No | Balance on the previous date |
| `unweighted_curr` | REAL | No | Balance on the reporting date |
| `weighted_prev` | REAL | No | Weighted amount on the previous reporting date |
| `weighted_curr` | REAL | No | Weighted amount on the reporting date |
| `delta_weighted` | REAL | No | Change in weighted amount |
| `lcr_impact_pp` | REAL | No | Effect of the change on the ratio, in percentage points (sign: positive raises the LCR) |
| `reason_code` | TEXT | No | NEW, MATURED_OR_CLOSED, ROLLED_OVER, ENTERED_30D_WINDOW, LEFT_30D_WINDOW, BECAME_ELIGIBLE, BECAME_INELIGIBLE, RECLASSIFIED or BALANCE_CHANGE |
| `impact_rank` | INTEGER | No | 1 = largest absolute effect on the ratio that day |

### `lcr_movement_commentary`

One-paragraph draft commentary per day.

| Column | Type | Required | Description |
|---|---|---|---|
| `as_of_date` | TEXT | Yes | Reporting date of the snapshot (close of business) |
| `commentary` | TEXT | No | Draft text: headline, largest numerator and denominator lines, largest position, cap changes |

### `lcr_dq_result`

Result of each control for the run.

| Column | Type | Required | Description |
|---|---|---|---|
| `check_id` | TEXT | Yes | Control identifier (DQ, RC, CA or RG prefix) |
| `check_name` | TEXT | No | What the control tests |
| `check_type` | TEXT | No | DATA_QUALITY, RECONCILIATION, CALCULATION or REGULATORY_ALERT |
| `severity` | TEXT | No | HIGH, MEDIUM or INFO |
| `failed_count` | INTEGER | No | Number of exceptions |
| `status` | TEXT | No | PASS, FAIL, WARN, ALERT or INFO |
| `detail` | TEXT | No | Supporting figures |

## 7. Code lists

### Counterparty types (`ref_counterparty_type`)

| counterparty_type | description | deposit_group | facility_group | inflow_group | sft_group |
|---|---|---|---|---|---|
| RETAIL | Natural person | RETAIL | RETAIL_SME | RETAIL_SME | OTHER |
| SME | Small business customer managed as retail | SME | RETAIL_SME | RETAIL_SME | OTHER |
| NON_FIN_CORPORATE | Non-financial corporate | NON_FIN_WHOLESALE | NON_FIN_WHOLESALE | NON_FIN_WHOLESALE | OTHER |
| SOVEREIGN | Domestic sovereign | NON_FIN_WHOLESALE | NON_FIN_WHOLESALE | NON_FIN_WHOLESALE | DOM_PUBLIC |
| PSE | Domestic public sector entity | NON_FIN_WHOLESALE | NON_FIN_WHOLESALE | NON_FIN_WHOLESALE | DOM_PUBLIC |
| MDB | Multilateral development bank | NON_FIN_WHOLESALE | NON_FIN_WHOLESALE | NON_FIN_WHOLESALE | DOM_PUBLIC |
| CENTRAL_BANK | Central bank | NON_FIN_WHOLESALE | NON_FIN_WHOLESALE | FINANCIAL | CENTRAL_BANK |
| BANK | Bank subject to prudential supervision | FIN_AND_OTHER | BANK | FINANCIAL | OTHER |
| OTHER_FINANCIAL | Other financial institution (insurer / fund / securities firm) | FIN_AND_OTHER | OTHER_FINANCIAL | FINANCIAL | OTHER |
| OTHER_LEGAL_ENTITY | Other legal entity (SPE / conduit / fiduciary) | FIN_AND_OTHER | OTHER_LEGAL_ENTITY | NON_FIN_WHOLESALE | OTHER |

### Instrument types (`ref_instrument_type`)

| instrument_type | asset_group | description |
|---|---|---|
| COINS_BANKNOTES | CASH | Coins and banknotes |
| CB_RESERVES | CB_RESERVES | Central bank reserves that can be drawn down in times of stress |
| CB_REQUIRED_RESERVES | CB_REQUIRED_RESERVES | Minimum reserve requirement that cannot be drawn down in stress |
| GOVT_BOND | PUBLIC_SECTOR_DEBT | Marketable security issued or guaranteed by a sovereign |
| CB_BILL | PUBLIC_SECTOR_DEBT | Marketable security issued by a central bank |
| PSE_BOND | PUBLIC_SECTOR_DEBT | Marketable security issued or guaranteed by a public sector entity |
| MDB_BOND | PUBLIC_SECTOR_DEBT | Marketable security issued by a multilateral development bank |
| CORPORATE_BOND | CORPORATE_DEBT | Corporate debt security including commercial paper |
| COVERED_BOND | COVERED_BOND | Covered bond |
| RMBS | RMBS | Residential mortgage-backed security |
| EQUITY | EQUITY | Common equity share |

### Issuer types (`ref_issuer_type`)

| issuer_type | issuer_group | description |
|---|---|---|
| SOVEREIGN | PUBLIC | Sovereign |
| CENTRAL_BANK | PUBLIC | Central bank |
| PSE | PUBLIC | Public sector entity |
| MDB | PUBLIC | Multilateral development bank |
| NON_FIN_CORPORATE | NON_FINANCIAL | Non-financial corporate |
| BANK | FINANCIAL | Bank |
| OTHER_FINANCIAL | FINANCIAL | Other financial institution (insurer / fund / securities firm) |
| SPV | SPV | Securitisation special purpose vehicle |

### Other-flow types (`ref_flow_type`)

| flow_type | direction | description |
|---|---|---|
| DERIV_NET_OUTFLOW | OUT | Net derivative cash outflows by netting set |
| DERIV_COLLATERAL_OUTFLOW | OUT | Additional collateral needs on derivatives (downgrade triggers / valuation changes) |
| UNSECURED_DEBT_ISSUED | OUT | Unsecured debt securities issued by the bank |
| STRUCTURED_FUNDING_ISSUED | OUT | Covered bonds / ABS / structured funding issued by the bank |
| OTHER_CONTRACTUAL_OUTFLOW | OUT | Other contractual cash outflows |
| TRADE_FINANCE_CONTINGENT | OUT | Contingent trade finance obligations |
| GUARANTEE_NON_TRADE | OUT | Guarantees and letters of credit unrelated to trade finance |
| DERIV_NET_INFLOW | IN | Net derivative cash inflows by netting set |
| OTHER_CONTRACTUAL_INFLOW | IN | Other contractual cash inflows |

### Driver lines (`ref_driver_line`)

| driver_line | component | line_name |
|---|---|---|
| H-L1-CASH | HQLA | Level 1 - coins and banknotes |
| H-L1-CB | HQLA | Level 1 - central bank reserves |
| H-L1-SEC | HQLA | Level 1 - securities |
| H-L2A | HQLA | Level 2A securities (after 15% haircut) |
| H-L2B | HQLA | Level 2B securities (after 25% / 50% haircut) |
| H-CAP | HQLA | Cap adjustment (40% Level 2 / 15% Level 2B) |
| H-NON | HQLA | Not HQLA (memo) |
| O-RET-STABLE | OUTFLOW | Retail and small business deposits - stable |
| O-RET-LESS | OUTFLOW | Retail and small business deposits - less stable |
| O-OPER | OUTFLOW | Operational deposits |
| O-NONOP-NONFIN | OUTFLOW | Non-operational deposits - non-financial counterparties |
| O-NONOP-FIN | OUTFLOW | Non-operational deposits - financial and other legal entities |
| O-DEBT | OUTFLOW | Unsecured debt issued |
| O-SECURED | OUTFLOW | Secured wholesale funding |
| O-DERIV | OUTFLOW | Derivatives and collateral requirements |
| O-DEBT-PRODUCTS | OUTFLOW | Loss of funding on debt products |
| O-FACILITIES | OUTFLOW | Committed credit and liquidity facilities |
| O-OTHER-CONTRACTUAL | OUTFLOW | Other contractual funding obligations |
| O-CONTINGENT | OUTFLOW | Other contingent funding obligations |
| I-SECURED | INFLOW | Secured lending (reverse repos and margin loans) |
| I-LOANS-RETAIL | INFLOW | Loan inflows - retail and small business |
| I-LOANS-NONFIN | INFLOW | Loan inflows - non-financial wholesale |
| I-LOANS-FIN | INFLOW | Loan inflows - financial institutions and central banks |
| I-SEC-MATURING | INFLOW | Maturing securities not in HQLA |
| I-OTHER | INFLOW | Other cash inflows (derivatives and other contractual) |
| I-CAP | INFLOW | Inflow cap adjustment (75% of outflows) |

### Rating scale (`ref_rating_scale`)

AAA = 1, AA+ = 2, AA = 3, AA- = 4, A+ = 5, A = 6, A- = 7, BBB+ = 8, BBB = 9, BBB- = 10, BB+ = 11, BB = 12, BB- = 13, B+ = 14, B = 15, B- = 16, CCC = 17.

## 8. Lineage: from source column to reported number

| Reported number | Built from | Through |
|---|---|---|
| Level 1 / 2A / 2B (LIQ1 row 1) | `pos_cash_reserves.amount`, `pos_securities.market_value` | `stg_hqla_candidate` → `ref_hqla_rule` → `lcr_hqla_item` |
| HQLA after caps (row 21) | Level 1 / 2A / 2B | Cap formulas in `40_lcr.sql` → `lcr_daily_summary.hqla` |
| Deposit outflows (rows 3, 4, 6, 7) | `pos_deposits.balance` and its flags | `stg_cashflow` → `ref_cashflow_rule` → `lcr_item` |
| Unsecured debt, derivatives, other (rows 8, 11, 12, 14, 15) | `pos_other_flows.amount`, `due_date` | same |
| Secured funding (row 9) and secured lending (row 17) | `pos_secured_funding.cash_amount`, `collateral_class`, `maturity_date` | same |
| Facilities (row 13) and uncommitted lines (row 15) | `pos_credit_lines.limit_amount - drawn_amount` | same |
| Loan inflows (row 18) | `pos_loans.outstanding_balance`, `next_payment_amount`, dates | same |
| Maturing non-HQLA securities (row 18) | `pos_securities.market_value` of assets classified NON_HQLA | `lcr_hqla_item` → `stg_cashflow` → `lcr_item` |
| Net outflows (row 22), LCR (row 23) | Outflows, inflows | `40_lcr.sql` → `lcr_daily_summary` → `50_liq1.sql` |
| Movement explainer | `lcr_daily_line`, `lcr_item` for two consecutive dates | `60_movement.sql` |
