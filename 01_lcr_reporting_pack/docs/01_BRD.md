# Business Requirements Document — LCR Reporting Pack

| | |
|---|---|
| Document | 01 — Business Requirements Document |
| Project | Daily Liquidity Coverage Ratio calculation, disclosure template and movement explainer |
| Version | 1.0 |
| Entity | Demo Bank Ltd (fictional; all data synthetic) |
| Regulatory basis | Basel Framework LCR20, LCR30, LCR40; disclosure requirement DIS85 (template LIQ1) |
| Related documents | 02 Functional Design, 03 Data Dictionary, 04 Rule Catalogue, 05 UAT Test Cases, 06 Movement Explainer Guide |

## 1. Purpose

> The business setting in this document (the team, the current process, the timings) is an illustrative scenario
> for a fictional bank. The regulatory content follows the Basel Framework.

The Liquidity Reporting team must report the Liquidity Coverage Ratio (LCR) every business day and publish the
quarterly Pillar 3 template LIQ1. Today the ratio is assembled in spreadsheets from seven system extracts. The
number is produced, but three things are hard:

1. **Explaining it.** When the ratio moves, finding the cause means comparing two days of extracts by hand.
2. **Proving it.** A reviewer cannot see which treatment was applied to which position, or why.
3. **Changing it.** Rates and classifications are embedded in formulas, so a rule change is a rebuild.

This document states what the business needs from a replacement. The Functional Design (02) states how it is met.

## 2. Objectives and measures of success

| # | Objective | Measure |
|---|---|---|
| O1 | Produce the daily LCR from position data with no manual calculation step | Ratio available from one run; zero manual adjustments in normal operation |
| O2 | Explain any day-on-day movement to position level | 100% of the change attributed to named lines, with no unexplained residual |
| O3 | Make every reported number traceable to a rule and a regulatory reference | Every position carries a rule ID; every rule carries a Basel paragraph |
| O4 | Produce template LIQ1 in the published layout | Template populated from the same run that produces the daily ratio |
| O5 | Let a rule or rate change without changing code | Change made by editing a rule row; shown by test |
| O6 | Detect bad data before it reaches the number | Controls run on every execution and are visible in the pack |

## 3. Stakeholders

| Role | Interest | Involvement |
|---|---|---|
| Head of Regulatory Reporting | Accountable for the returns and disclosures | Sponsor; signs off requirements and UAT |
| Liquidity Reporting analysts | Run the process and explain movements daily | Primary users; UAT testers |
| Treasury / ALM | Manages the liquidity buffer and funding; owns the cause of most movements | Consumes the daily ratio and the explainer; provides source data |
| Liquidity Risk (second line) | Sets the internal trigger; challenges the result | Reviews rule catalogue and controls |
| Finance Data / IT | Supplies the extracts; runs the platform | Delivers feeds; supports the build |
| Internal Audit | Independent assurance | Uses the audit trail and test evidence |

## 4. Scope

### 4.1 In scope

- Daily LCR for the reporting entity in the reporting currency.
- Classification of liquid assets into Level 1, Level 2A, Level 2B and not eligible; haircuts; the 40% and 15% caps.
- Cash outflows: retail and small-business deposits, unsecured wholesale funding, secured funding, derivatives and
  collateral, own debt, committed facilities, other contractual and contingent obligations.
- Cash inflows: secured lending, performing loans, maturing securities outside the stock, derivatives, other
  contractual inflows; the 75% cap.
- Template LIQ1: quarter averages of daily observations.
- Day-on-day movement explainer at line and position level, with draft commentary.
- Data-quality, reconciliation and calculation controls.
- An Excel reporting pack for review and sign-off.

### 4.2 Out of scope for version 1.0

| Item | Reason | Consequence |
|---|---|---|
| Unwinding of securities financing transactions when applying the caps (LCR30.34 to LCR30.37) | Needs trade-level collateral detail not in the current extracts | Caps are applied to the stock as held. Stated on the HQLA sheet. Backlog item B-01 |
| LCR by significant currency | Extracts are in reporting currency only | Single-currency ratio only. B-02 |
| Consolidation across entities; liquidity transfer restrictions | Single entity in this phase | B-03 |
| Derivative collateral calculations (downgrade triggers, look-back approach) | Calculated upstream by the derivatives system | Received as amounts in `pos_other_flows` and included at 100% |
| Net Stable Funding Ratio and other liquidity returns | Separate project | — |
| National variations to the Basel rates | No single jurisdiction chosen for the demonstration | Four rates left to national discretion are assumed; see Rule Catalogue section 10 |
| Submission format (XBRL / regulator portal) | Depends on jurisdiction | Pack is produced in Excel |

## 5. Current and target process

**Current.** Seven extracts arrive by 07:00. An analyst pastes them into a workbook, refreshes pivot tables that
apply the rates, checks totals against the prior day by eye, and sends the ratio by 09:30. When the ratio moves by
more than a few points, a second analyst compares both days' extracts to find the cause. The quarterly LIQ1 is
built by averaging saved daily workbooks.

**Target.** The extracts load into tables. One run classifies every position, applies the caps, computes the
ratio, compares it with the prior day and writes the pack. The analyst's time moves from building the number to
reading the explainer, checking the controls and talking to Treasury about the cause.

| Step | Current | Target |
|---|---|---|
| Load | Paste into workbook | Load to position tables; completeness control |
| Classify and weight | Lookup formulas and pivots | Rule tables applied in SQL; rule ID kept on every position |
| Caps and ratio | Hand-built formulas | SQL, recomputed independently in Excel |
| Explain movement | Manual comparison, 30 to 90 minutes on a bad day | Produced by the run |
| Evidence | Saved workbook | Audit-trail table, control results, rule catalogue |
| LIQ1 | Average of saved workbooks | Same engine, averaged over the quarter |

## 6. Business requirements

Priority: **M** must have, **S** should have. Each requirement is tested by the UAT cases listed (document 05).

| ID | Requirement | Priority | Acceptance criterion | UAT |
|---|---|---|---|---|
| BR-01 | Classify each liquid asset as Level 1, Level 2A, Level 2B or not eligible, following LCR30 | M | Each asset type and rating boundary classifies as the standard states | H01, H02, H03, H04, H05, H08, H09, H11, H12, R01 |
| BR-02 | Exclude assets that fail the operational requirements: encumbered, outside the control of the liquidity function, reserves that cannot be drawn | M | Such assets carry zero value and a reason code | H06, H07, H10, I04, R01 |
| BR-03 | Apply the haircut for the level: 0%, 15%, 25% or 50% | M | Weighted value equals market value less haircut | H01, H02, H03, H08, H09, H12, R01 |
| BR-04 | Apply the 40% cap on Level 2 and the 15% cap on Level 2B, including when both bind | M | Stock after caps matches the hand calculation in each cap scenario | C01, C02, C03, C04, C05, C06, C07, R01, M03 |
| BR-05 | Apply retail and small-business run-off: stable 5%, less stable 10%, term beyond 30 days 0% | M | Stable requires insurance and a transactional account or relationship | O01, O02, O03, O09, R01 |
| BR-06 | Apply unsecured wholesale run-off by counterparty and by operational status; own debt maturing at 100% | M | Rates match LCR40 for each counterparty class | O04, O05, O08, O09, R01 |
| BR-07 | Apply secured-funding run-off by collateral class and counterparty | M | Rates match the LCR40.48 table | O07, R01 |
| BR-08 | Apply additional requirements: derivatives, loss of funding on debt products, facility drawdowns, other contractual and contingent obligations | M | Drawdown rates match LCR40.64 for each counterparty and facility type | O06, O08, R01 |
| BR-09 | Recognise inflows only from performing exposures, at the rate for the counterparty; no inflow from assets already in the stock | M | Non-performing and operational balances contribute nothing; no double count | I01, I02, I03, I04, R01 |
| BR-10 | Apply a 30-calendar-day horizon consistently; day 30 is inside | M | Items due on day 30 are included, day 31 excluded, in every source | O02, O05, O07, O08, I01, I03, R01, M02, D04 |
| BR-11 | Cap inflows at 75% of outflows | M | Net outflows equal 25% of outflows when the cap binds | I05, I06, I07, R01 |
| BR-12 | Compute the daily ratio; flag a ratio below the regulatory minimum and below the internal trigger; handle a zero denominator | M | Flags raised at the thresholds; no error when outflows are zero | C05, I05, R01, R02, R03 |
| BR-13 | Produce template LIQ1 as simple averages of daily observations, with row 23 as the average of daily ratios | M | Rows match the hand calculation; row 23 differs from row 21 ÷ row 22 where expected | L01, L02 |
| BR-14 | Explain the day-on-day change by driver line and by position, with no residual, and name the reason | M | Sum of line effects equals the change; reason codes correct | M01, M02, M03, M04, M05 |
| BR-15 | Hold rates, haircuts, caps and thresholds as data so they can change without a code change | S | A cap parameter change alters the result with no code change | C07 |
| BR-16 | Keep, for every position and day, the rule applied and the weighted amount | M | Audit trail row count equals source row count | D05 |
| BR-17 | Run data-quality and reconciliation controls on every execution; treat unrecognised data conservatively and report it | M | Each bad-data scenario is both handled conservatively and reported | H11, R03, D01, D02, D03, D04, D05, D06 |

## 7. Non-functional requirements

| ID | Requirement | Target | Result in version 1.0 |
|---|---|---|---|
| NFR-01 | Run time for one quarter of daily snapshots (about 46,000 positions) | Under 5 minutes | Under 5 seconds in testing |
| NFR-02 | Reproducibility | Same inputs and rule tables give the same outputs | Deterministic; rebuild from scratch on every run |
| NFR-03 | Auditability | Any reported figure traceable to positions and rules in under 5 minutes | One query on `lcr_item` by date and LIQ1 row |
| NFR-04 | Independence of check | Result confirmed by a second method | Excel recomputation in the pack, and an independent Python re-performance (`src/independent_check.py`) |
| NFR-05 | Portability | No dependence on a proprietary database feature | ANSI-style SQL; three dialect-specific functions, listed in the Functional Design |
| NFR-06 | Change control | Rule tables versioned with the code | Rule tables are CSV files under version control |

## 8. Data requirements

| Source table | Content | Frequency | Needed by |
|---|---|---|---|
| `pos_cash_reserves` | Vault cash and central bank balances | Daily, close of business | 07:00 next business day |
| `pos_securities` | Own securities with rating, risk weight, encumbrance | Daily | 07:00 |
| `pos_deposits` | Deposits with customer type, insurance, relationship and operational flags | Daily | 07:00 |
| `pos_loans` | Loans with performance status, maturity and next payment | Daily | 07:00 |
| `pos_credit_lines` | Facilities with limit, drawn amount, type and commitment | Daily | 07:00 |
| `pos_secured_funding` | Repos and reverse repos with collateral class | Daily | 07:00 |
| `pos_other_flows` | Derivatives, own debt, payables, contingent items | Daily | 07:00 |

Column-level definitions are in the Data Dictionary (03). Four attributes are critical because they move a
position between treatments, and each needs a named data owner: `insured_flag`, `operational_flag`,
`encumbered_flag` and `credit_rating`.

## 9. Outputs

| Output | Audience | Frequency |
|---|---|---|
| Daily LCR with composition and flags | Treasury, Liquidity Risk, Head of Regulatory Reporting | Daily |
| Movement explainer and draft commentary | Liquidity Reporting, Treasury | Daily |
| Control results | Liquidity Reporting | Daily |
| Template LIQ1 | Pillar 3 disclosure; regulator | Quarterly |
| Audit trail (`lcr_item`) | Internal Audit, second line | On request |

## 10. Assumptions and dependencies

| # | Assumption or dependency | Effect if wrong |
|---|---|---|
| A1 | The home sovereign is 0% risk-weighted | Rule for non-0% domestic sovereign debt would be needed |
| A2 | The deposit insurance scheme does not meet the extra criteria for the 3% rate | Stable deposits could run off at 3% instead of 5% |
| A3 | Rating and index-membership attributes already reflect the qualitative Level 2 eligibility tests | Some Level 2 assets could be overstated |
| A4 | Retail and small-business positions arrive pooled by segment with homogeneous flags | Pools would need splitting upstream |
| A5 | Sovereign and PSE counterparties in secured funding are domestic | The 25% secured-funding rate could be misapplied |
| A6 | Business days are Monday to Friday; no holiday calendar | A holiday would appear as a missing snapshot (control RC03) |
| D1 | Source systems deliver all seven extracts for each business day | Run fails completeness control and is not released |

## 11. Risks

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Source flags (insured, operational) are wrong or stale | Medium | High: moves balances between 5%, 25%, 40% and 100% | Named data owners; reason codes show reclassifications in the explainer |
| A national rule differs from the Basel rate used | High on a real implementation | Medium | Rates held as data with a basis label; assumptions register |
| Caps misstated because securities financing unwind is missing | Low while the Level 2 share is far from the caps | Medium | Disclosed limitation; backlog B-01; cap headroom visible daily |
| Analysts rely on the draft commentary without reading the detail | Medium | Medium | Commentary states only the largest line and position; guide (06) sets out what to check |

## 12. Glossary

| Term | Meaning |
|---|---|
| HQLA | High-quality liquid assets: assets that can be turned into cash at little or no loss in a stress |
| Level 1 / 2A / 2B | Tiers of HQLA by quality. Level 1 has no haircut and no cap; Level 2A 15%; Level 2B 25% or 50% |
| Haircut | Percentage deducted from market value |
| Run-off rate | Share of a liability assumed to leave within 30 days in the stress |
| Operational deposit | Wholesale deposit held for clearing, custody or cash-management services |
| Encumbered | Pledged or otherwise not freely available to be sold or repoed |
| Unweighted / weighted | Balance before / after applying the haircut or rate |
| LIQ1 | Basel Pillar 3 disclosure template for the LCR |
| pp | Percentage points of LCR |

## 13. Version history

| Version | Change |
|---|---|
| 0.1 | First draft |
| 1.0 | Baselined for build, with the scope exclusions in section 4.2 |
