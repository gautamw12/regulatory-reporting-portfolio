# Rule Catalogue — LCR Reporting Pack

| | |
|---|---|
| Document | 04 — Rule catalogue |
| Version | 1.0 |
| Regulatory basis | Basel Framework: LCR20 (calculation), LCR30 (HQLA), LCR40 (cash flows), DIS85 (disclosure) |
| Generated from | `data/reference/ref_hqla_rule.csv` (16 rules) and `ref_cashflow_rule.csv` (61 rules) |

> Regenerate with `python src/build_docs.py`. The rule tables are the system of record; this document is their readable form.
> Every rule ID here appears against the positions it touched in `lcr_item`, so any reported number can be traced to a rule and a Basel paragraph.

## 1. How rules are applied

1. **Derivation rules** (section 3) turn raw source attributes into the criteria that rules test, for example "stable" or "inside the 30-day horizon". They live in `sql/10_staging.sql`.
2. **Classification rules** (sections 4, 6, 7) assign a level and haircut, or a rate. They live in tables, not code.
3. A position is tested against the rules for its source **in priority order; the first match wins**. An empty criterion matches anything.
4. Every source ends with a **catch-all default** so no position can fall out of the calculation. Defaults are conservative: 100% outflow, 0% inflow, not HQLA. Control DQ07 reports every default hit.
5. **Missing data is never favourable.** An unrated bond cannot pass a rating test. An unknown counterparty type gets the default.
6. **Calculation rules** (sections 5 and 8) apply the caps and compute the ratio. Their percentages are run parameters.

## 2. Parameters

| Parameter | Value | Meaning | Basis |
|---|---|---|---|
| `HORIZON_DAYS` | 30 | Stress horizon in calendar days (LCR20) | Basel |
| `INFLOW_CAP_PCT` | 75 | Cap on inflows as a percentage of outflows (LCR40.1) | Basel |
| `L2_CAP_PCT` | 40 | Cap on Level 2 assets as a percentage of HQLA (LCR30.33-30.35) | Basel |
| `L2B_CAP_PCT` | 15 | Cap on Level 2B assets as a percentage of HQLA (LCR30.36) | Basel |
| `MIN_LCR_PCT` | 100 | Regulatory minimum ratio (LCR20) | Basel |
| `INTERNAL_TRIGGER_PCT` | 110 | Internal early-warning trigger set by the bank's risk appetite (not a Basel number) | Bank risk appetite (illustrative) |

## 3. Derivation rules

| ID | Derived attribute | Rule | Why |
|---|---|---|---|
| D01 | `asset_group` | Instrument or balance type mapped through `ref_instrument_type` | HQLA rules are written per asset group, not per source code |
| D02 | `issuer_group` | Issuer type mapped through `ref_issuer_type` (PUBLIC, NON_FINANCIAL, FINANCIAL, SPV) | Financial issuers are excluded from Level 2 corporate debt and equity |
| D03 | `rating_rank` | Rating mapped through `ref_rating_scale`; 1 = AAA | Makes "AA- or higher" a numeric comparison |
| D04 | `horizon_flag` | IN when (contractual date − reporting date) ≤ 30 calendar days, or there is no contractual date. Day 30 is inside. Past-due dates stay IN | The LCR measures a 30-calendar-day stress (LCR20) |
| D05 | `stable_flag` | Retail or small-business deposit AND fully insured AND (transactional account OR established relationship) | LCR40.7 to LCR40.12 |
| D06 | `operational_flag` | Source flag honoured only for wholesale depositors | Operational deposits are a wholesale concept (LCR40.26 to LCR40.36) |
| D07 | early withdrawal | A term deposit beyond 30 days stays IN the horizon when the depositor may withdraw without significant penalty | LCR40.16 and LCR40.17 |
| D08 | facility exposure | Undrawn amount = limit − drawn, floored at zero. An uncommitted facility is classed UNCOMMITTED | LCR40.60 to LCR40.64; LCR40.67 |
| D09 | loan inflow amount | Outstanding balance if the loan matures inside the horizon; otherwise the next contractual payment if it falls inside; otherwise nothing | LCR40.75, LCR40.85: only contractual amounts, nothing for loans with no specific maturity beyond minimum payments |

## 4. HQLA classification rules

| Rule | Priority | Treatment | Criteria | Level | Haircut | Basel ref |
|---|---|---|---|---|---|---|
| H010 | 10 | Encumbered asset - excluded from the stock | encumbered = Y | Not HQLA | — | LCR30.16 |
| H020 | 20 | Not under the control of the liquidity management function - excluded | treasury control = N | Not HQLA | — | LCR30.13 to LCR30.25 |
| H030 | 30 | Central bank reserves that cannot be drawn down in stress - excluded | asset group = CB_REQUIRED_RESERVES | Not HQLA | — | LCR30.41(2) |
| H110 | 110 | Coins and banknotes | asset group = CASH | Level 1 | 0% | LCR30.41(1) |
| H120 | 120 | Central bank reserves that can be drawn down in stress | asset group = CB_RESERVES | Level 1 | 0% | LCR30.41(2) |
| H130 | 130 | Marketable securities of sovereigns, central banks, PSEs and MDBs with a 0% risk weight | asset group = PUBLIC_SECTOR_DEBT; issuer group = PUBLIC; risk weight ≤ 0% | Level 1 | 0% | LCR30.41(3) |
| H210 | 210 | Marketable securities of sovereigns, central banks, PSEs and MDBs with a 20% risk weight | asset group = PUBLIC_SECTOR_DEBT; issuer group = PUBLIC; risk weight > 0%; risk weight ≤ 20% | Level 2A | 15% | LCR30.43(1) |
| H220 | 220 | Corporate debt of a non-financial issuer rated AA- or higher | asset group = CORPORATE_DEBT; issuer group = NON_FINANCIAL; rating AAA to AA- | Level 2A | 15% | LCR30.43(2) |
| H230 | 230 | Covered bond rated AA- or higher (not own-issued) | asset group = COVERED_BOND; rating AAA to AA- | Level 2A | 15% | LCR30.43(2) |
| H310 | 310 | Residential mortgage-backed security rated AA or higher | asset group = RMBS; rating AAA to AA | Level 2B | 25% | LCR30.45(1) |
| H320 | 320 | Corporate debt of a non-financial issuer rated A+ to BBB- | asset group = CORPORATE_DEBT; issuer group = NON_FINANCIAL; rating A+ to BBB- | Level 2B | 50% | LCR30.45(2) |
| H330 | 330 | Common equity of a non-financial issuer in a major index | asset group = EQUITY; issuer group = NON_FINANCIAL; main index = Y | Level 2B | 50% | LCR30.45(3) |
| H340 | 340 | Sovereign or central bank debt rated BBB+ to BBB- not already in Level 1 or 2A | asset group = PUBLIC_SECTOR_DEBT; issuer group = PUBLIC; rating BBB+ to BBB- | Level 2B | 50% | LCR30.45 FAQ3 |
| H910 | 910 | Corporate debt issued by a financial institution - not eligible | asset group = CORPORATE_DEBT; issuer group = FINANCIAL | Not HQLA | — | LCR30.43(2) and LCR30.45(2) |
| H920 | 920 | Common equity issued by a financial institution - not eligible | asset group = EQUITY; issuer group = FINANCIAL | Not HQLA | — | LCR30.45(3) |
| H990 | 990 | Default - meets no HQLA definition | any (catch-all) | Not HQLA | — | LCR30 |

Notes

- Exclusion rules H010 to H030 are tested first, so an encumbered government bond is excluded before its level is considered.
- Covered bonds are issued by banks by nature, so the financial-issuer exclusion (H910) applies to corporate debt and equity only.
- Not implemented in version 1.0: non-0% risk-weighted domestic sovereign debt as Level 1 (LCR30.41(4) and (5)), which is not relevant to a bank whose home sovereign is 0% risk-weighted; the additional qualitative tests for Level 2 assets (proven record of liquidity, price-decline history), which are assumed to be evidenced upstream when the rating and index flags are set.

## 5. Stock of HQLA and the caps

| ID | Rule | Formula | Basel ref |
|---|---|---|---|
| C01 | 15% cap on Level 2B | adjustment = MAX( L2B − 15/85 × (L1 + L2A), L2B − 15/60 × L1, 0 ) | LCR30.36, LCR30.39 |
| C02 | 40% cap on Level 2 | adjustment = MAX( L2A + L2B − C01 adjustment − 2/3 × L1, 0 ) | LCR30.35, LCR30.39 |
| C03 | Stock of HQLA | HQLA = L1 + L2A + L2B − C01 adjustment − C02 adjustment | LCR30.38 |

L1, L2A and L2B are after haircuts. The fractions come from the cap parameters: 15/85 = L2B cap ÷ (100 − L2B cap); 15/60 = L2B cap ÷ (100 − L2 cap); 2/3 = L2 cap ÷ (100 − L2 cap).

Scope limit: the standard applies the caps after unwinding securities financing transactions that mature within 30 days and exchange HQLA (LCR30.34 to LCR30.37). Version 1.0 applies the caps to the stock as held. See BRD section 4.2.

## 6. Cash outflow rules

### Deposits

| Rule | Priority | Treatment | Criteria | Rate | LIQ1 row | In unweighted | Basis | Basel ref |
|---|---|---|---|---|---|---|---|---|
| O190 | 5 | Deposit with unrecognised counterparty type - conservative 100% | counterparty group = UNKNOWN | 100% | 7 | Y | Conservative default | Internal control |
| O100 | 10 | Retail term deposit with residual maturity over 30 days and no early withdrawal right | counterparty group = RETAIL; horizon = OUT | 0% | 3 | N | Basel | LCR40.16 |
| O101 | 20 | Retail deposit - stable (insured and transactional or established relationship) | counterparty group = RETAIL; stable = Y; horizon = IN | 5% | 3 | Y | Basel | LCR40.7 |
| O102 | 30 | Retail deposit - less stable | counterparty group = RETAIL; stable = N; horizon = IN | 10% | 4 | Y | Basel | LCR40.13 |
| O110 | 40 | Small business term deposit with residual maturity over 30 days | counterparty group = SME; horizon = OUT | 0% | 3 | N | Basel | LCR40.16 and LCR40.22 to LCR40.25 |
| O111 | 50 | Small business deposit - stable | counterparty group = SME; stable = Y; horizon = IN | 5% | 3 | Y | Basel | LCR40.22 to LCR40.25 |
| O112 | 60 | Small business deposit - less stable | counterparty group = SME; stable = N; horizon = IN | 10% | 4 | Y | Basel | LCR40.22 to LCR40.25 |
| O120 | 70 | Wholesale term deposit not callable within 30 days - outside the horizon | horizon = OUT | 0% | 7 | N | Basel | LCR40.19 to LCR40.21 |
| O121 | 80 | Operational deposit fully covered by deposit insurance | operational = Y; insured = Y; horizon = IN | 5% | 6 | Y | Basel | LCR40.26 to LCR40.36 |
| O122 | 90 | Operational deposit (clearing, custody, cash management) | operational = Y; horizon = IN | 25% | 6 | Y | Basel | LCR40.26 to LCR40.36 |
| O131 | 100 | Non-operational deposit from non-financial corporate, sovereign, central bank, MDB or PSE - fully insured | counterparty group = NON_FIN_WHOLESALE; operational = N; insured = Y; horizon = IN | 20% | 7 | Y | Basel | LCR40.41 |
| O132 | 110 | Non-operational deposit from non-financial corporate, sovereign, central bank, MDB or PSE | counterparty group = NON_FIN_WHOLESALE; operational = N; horizon = IN | 40% | 7 | Y | Basel | LCR40.40 |
| O141 | 120 | Non-operational deposit from financial institution or other legal entity | counterparty group = FIN_AND_OTHER; operational = N; horizon = IN | 100% | 7 | Y | Basel | LCR40.42 |
| O199 | 999 | Default - deposit matched no rule | any (catch-all) | 100% | 7 | Y | Conservative default | Internal control |

### Secured funding (repos)

| Rule | Priority | Treatment | Criteria | Rate | LIQ1 row | In unweighted | Basis | Basel ref |
|---|---|---|---|---|---|---|---|---|
| O200 | 10 | Secured funding maturing beyond 30 days - outside the horizon | horizon = OUT | 0% | 9 | N | Basel | LCR40.45 |
| O201 | 20 | Secured funding backed by Level 1 assets | class = LEVEL_1; horizon = IN | 0% | 9 | Y | Basel | LCR40.48 |
| O202 | 30 | Secured funding with a central bank | counterparty group = CENTRAL_BANK; horizon = IN | 0% | 9 | Y | Basel | LCR40.48 |
| O203 | 40 | Secured funding backed by Level 2A assets | class = LEVEL_2A; horizon = IN | 15% | 9 | Y | Basel | LCR40.48 |
| O204 | 50 | Secured funding with domestic sovereign, PSE or MDB not backed by Level 1 or 2A assets | counterparty group = DOM_PUBLIC; horizon = IN | 25% | 9 | Y | Basel | LCR40.47 and LCR40.48 |
| O205 | 60 | Secured funding backed by Level 2B RMBS | class = LEVEL_2B_RMBS; horizon = IN | 25% | 9 | Y | Basel | LCR40.48 |
| O206 | 70 | Secured funding backed by other Level 2B assets | class = LEVEL_2B_OTHER; horizon = IN | 50% | 9 | Y | Basel | LCR40.48 |
| O207 | 80 | All other secured funding | horizon = IN | 100% | 9 | Y | Basel | LCR40.48 |

### Credit and liquidity facilities

| Rule | Priority | Treatment | Criteria | Rate | LIQ1 row | In unweighted | Basis | Basel ref |
|---|---|---|---|---|---|---|---|---|
| O300 | 10 | Uncommitted / unconditionally revocable facility | class = UNCOMMITTED | 2% | 15 | Y | **Assumed** (national discretion) | LCR40.67 to LCR40.69 |
| O301 | 20 | Committed facility to retail or small business customer | counterparty group = RETAIL_SME | 5% | 13 | Y | Basel | LCR40.64(1) |
| O302 | 30 | Committed credit facility to non-financial corporate, sovereign, central bank, PSE or MDB | counterparty group = NON_FIN_WHOLESALE; class = CREDIT | 10% | 13 | Y | Basel | LCR40.64(2) |
| O303 | 40 | Committed liquidity facility to non-financial corporate, sovereign, central bank, PSE or MDB | counterparty group = NON_FIN_WHOLESALE; class = LIQUIDITY | 30% | 13 | Y | Basel | LCR40.64(3) |
| O304 | 50 | Committed credit or liquidity facility to a prudentially supervised bank | counterparty group = BANK | 40% | 13 | Y | Basel | LCR40.64(4) |
| O305 | 60 | Committed credit facility to other financial institution | counterparty group = OTHER_FINANCIAL; class = CREDIT | 40% | 13 | Y | Basel | LCR40.64(5) |
| O306 | 70 | Committed liquidity facility to other financial institution | counterparty group = OTHER_FINANCIAL; class = LIQUIDITY | 100% | 13 | Y | Basel | LCR40.64(6) |
| O307 | 80 | Committed credit or liquidity facility to other legal entity | counterparty group = OTHER_LEGAL_ENTITY | 100% | 13 | Y | Basel | LCR40.64(7) |
| O399 | 999 | Default - facility matched no rule | any (catch-all) | 100% | 13 | Y | Conservative default | Internal control |

### Derivatives, own debt, other contractual and contingent items

| Rule | Priority | Treatment | Criteria | Rate | LIQ1 row | In unweighted | Basis | Basel ref |
|---|---|---|---|---|---|---|---|---|
| O400 | 10 | Contractual outflow due beyond 30 days - outside the horizon | horizon = OUT | 0% | 14 | N | Basel | LCR40.1 |
| O401 | 20 | Net derivative cash outflows | class = DERIV_NET_OUTFLOW; horizon = IN | 100% | 11 | Y | Basel | LCR40.49 |
| O402 | 30 | Additional derivative collateral requirements | class = DERIV_COLLATERAL_OUTFLOW; horizon = IN | 100% | 11 | Y | Basel | LCR40.50 to LCR40.56 |
| O403 | 40 | Unsecured debt issued by the bank maturing within 30 days | class = UNSECURED_DEBT_ISSUED; horizon = IN | 100% | 8 | Y | Basel | LCR40.43 |
| O404 | 50 | Maturing covered bonds, ABS and other structured funding | class = STRUCTURED_FUNDING_ISSUED; horizon = IN | 100% | 12 | Y | Basel | LCR40.57 and LCR40.58 |
| O405 | 60 | Other contractual cash outflows | class = OTHER_CONTRACTUAL_OUTFLOW; horizon = IN | 100% | 14 | Y | Basel | LCR40.65 and LCR40.74 |
| O406 | 70 | Contingent trade finance obligations | class = TRADE_FINANCE_CONTINGENT; horizon = IN | 5% | 15 | Y | **Assumed** (national discretion) | LCR40.71 |
| O407 | 80 | Guarantees and letters of credit unrelated to trade finance | class = GUARANTEE_NON_TRADE; horizon = IN | 10% | 15 | Y | **Assumed** (national discretion) | LCR40.67 to LCR40.69 |
| O499 | 999 | Default - unrecognised outflow type treated as contractual outflow | any (catch-all) | 100% | 14 | Y | Conservative default | Internal control |

## 7. Cash inflow rules

### Secured lending (reverse repos, margin loans)

| Rule | Priority | Treatment | Criteria | Rate | LIQ1 row | In unweighted | Basis | Basel ref |
|---|---|---|---|---|---|---|---|---|
| I100 | 10 | Secured lending maturing beyond 30 days - outside the horizon | horizon = OUT | 0% | 17 | N | Basel | LCR40.78 |
| I101 | 20 | Reverse repo backed by Level 1 assets | class = LEVEL_1; horizon = IN | 0% | 17 | Y | Basel | LCR40.79 |
| I102 | 30 | Reverse repo backed by Level 2A assets | class = LEVEL_2A; horizon = IN | 15% | 17 | Y | Basel | LCR40.79 |
| I103 | 40 | Reverse repo backed by Level 2B RMBS | class = LEVEL_2B_RMBS; horizon = IN | 25% | 17 | Y | Basel | LCR40.79 |
| I104 | 50 | Reverse repo backed by other Level 2B assets | class = LEVEL_2B_OTHER; horizon = IN | 50% | 17 | Y | Basel | LCR40.79 |
| I105 | 60 | Margin lending backed by non-HQLA collateral | class = MARGIN_NON_HQLA; horizon = IN | 50% | 17 | Y | Basel | LCR40.79 |
| I106 | 70 | Secured lending backed by other collateral | horizon = IN | 100% | 17 | Y | Basel | LCR40.79 |

### Loans, placements and nostro balances

| Rule | Priority | Treatment | Criteria | Rate | LIQ1 row | In unweighted | Basis | Basel ref |
|---|---|---|---|---|---|---|---|---|
| I200 | 10 | Non-performing exposure - no inflow recognised | performing = N | 0% | 18 | N | Basel | LCR40.75 |
| I201 | 20 | Operational balance held at another financial institution | class = NOSTRO_OPERATIONAL | 0% | 18 | N | Basel | LCR40.89 |
| I202 | 30 | No contractual payment due within 30 days (includes loans with no specific maturity) | horizon = OUT | 0% | 18 | N | Basel | LCR40.85 |
| I203 | 40 | Contractual inflow from retail or small business customer | counterparty group = RETAIL_SME; horizon = IN; performing = Y | 50% | 18 | Y | Basel | LCR40.86 |
| I204 | 50 | Contractual inflow from non-financial wholesale counterparty | counterparty group = NON_FIN_WHOLESALE; horizon = IN; performing = Y | 50% | 18 | Y | Basel | LCR40.87 |
| I205 | 60 | Contractual inflow from financial institution or central bank | counterparty group = FINANCIAL; horizon = IN; performing = Y | 100% | 18 | Y | Basel | LCR40.87 |
| I299 | 999 | Default - unrecognised counterparty: no inflow recognised | any (catch-all) | 0% | 18 | N | Conservative default | Internal control |

### Securities not in the HQLA stock

| Rule | Priority | Treatment | Criteria | Rate | LIQ1 row | In unweighted | Basis | Basel ref |
|---|---|---|---|---|---|---|---|---|
| I300 | 10 | Encumbered security - redemption proceeds not available | class = ENCUMBERED | 0% | 18 | N | Internal policy | Internal policy |
| I301 | 20 | Non-HQLA security maturing beyond 30 days - outside the horizon | horizon = OUT | 0% | 18 | N | Basel | LCR40.88 |
| I302 | 30 | Non-HQLA security maturing within 30 days | horizon = IN | 100% | 18 | Y | Basel | LCR40.88 |

### Derivatives and other contractual inflows

| Rule | Priority | Treatment | Criteria | Rate | LIQ1 row | In unweighted | Basis | Basel ref |
|---|---|---|---|---|---|---|---|---|
| I400 | 10 | Contractual inflow due beyond 30 days - outside the horizon | horizon = OUT | 0% | 19 | N | Basel | LCR40.75 |
| I401 | 20 | Net derivative cash inflows | class = DERIV_NET_INFLOW; horizon = IN | 100% | 19 | Y | Basel | LCR40.91 |
| I402 | 30 | Other contractual cash inflows | class = OTHER_CONTRACTUAL_INFLOW; horizon = IN | 50% | 19 | Y | **Assumed** (national discretion) | LCR40.93 |
| I499 | 999 | Default - unrecognised inflow type: no inflow recognised | any (catch-all) | 0% | 19 | N | Conservative default | Internal control |

## 8. Net cash outflows and the ratio

| ID | Rule | Formula | Basel ref |
|---|---|---|---|
| N01 | Cap on inflows | capped inflows = MIN( total inflows, 75% × total outflows ) | LCR40.1, LCR40.77 |
| N02 | Net cash outflows | outflows − capped inflows | LCR40.1 |
| N03 | Liquidity Coverage Ratio | HQLA ÷ net cash outflows; not computed when net outflows are zero | LCR20 |
| N04 | Regulatory alert | Ratio below `MIN_LCR_PCT` sets `breach_flag` and control RG01 | LCR20 |
| N05 | Internal early warning | Ratio below `INTERNAL_TRIGGER_PCT` raises control RG02 | Bank risk appetite |

## 9. Disclosure rules (template LIQ1)

| ID | Rule | Basel ref |
|---|---|---|
| L01 | Each row is the simple average of its daily values over the quarter; the number of observations is disclosed | DIS85 |
| L02 | Unweighted = balances maturing or callable within 30 days (`in_unweighted_flag = Y`) | DIS85 |
| L03 | Row 1 is after haircuts and before caps; row 21 is after caps | DIS85 |
| L04 | Row 22 is after the inflow cap; it need not equal row 16 less row 20 | DIS85 |
| L05 | Row 23 is the average of the daily ratios, not row 21 divided by row 22 | DIS85 |

## 10. Register of assumed rates

The standard leaves these rates to the national supervisor. The values below are placeholders chosen for the demonstration.
On a real implementation each one is replaced by the local rule and its reference; that is a change to rows, not to code.

| Rule | Item | Rate used | What the standard says |
|---|---|---|---|
| O300 | Uncommitted / unconditionally revocable facility | 2% | Rate set at national discretion (LCR40.67 to LCR40.69) |
| O406 | Contingent trade finance obligations | 5% | A low rate, 5% or less (LCR40.71) |
| O407 | Guarantees and letters of credit unrelated to trade finance | 10% | Rate set at national discretion (LCR40.67 to LCR40.69) |
| I402 | Other contractual cash inflows | 50% | Treatment set at national discretion (LCR40.93) |

Also assumed: the deposit insurance scheme does not meet the additional criteria for the 3% stable-deposit rate (LCR40.11), so stable deposits run off at 5%.

## 11. Changing a rule

| Change | What is edited | Code change | Evidence required |
|---|---|---|---|
| A rate or haircut changes | One value in a rule row | None | UAT case for the rule re-run; before / after LIQ1 comparison |
| A new treatment is added | New rule row with criteria and priority | None, if existing criteria are enough | New UAT case; DQ07 confirms nothing falls to default |
| A new attribute is needed to tell cases apart | New source column, derivation in `10_staging.sql`, new criterion column | Staging view and the generic match | Design update, regression run of all UAT cases |
| A cap or the horizon changes | `run_parameter` | None | UAT-C07 shows the cap is parameter-driven |
