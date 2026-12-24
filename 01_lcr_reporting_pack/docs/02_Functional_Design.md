# Functional Design Document — LCR Reporting Pack

| | |
|---|---|
| Document | 02 — Functional design |
| Version | 1.0 |
| Implements | BRD (01), requirements BR-01 to BR-17 |
| Code | `sql/00_schema.sql` to `sql/70_controls.sql`; orchestration in `src/` |

## 1. Design in one page

```mermaid
flowchart LR
    subgraph Sources["Source positions (daily snapshots)"]
        A1[pos_cash_reserves]
        A2[pos_securities]
        A3[pos_deposits]
        A4[pos_loans]
        A5[pos_credit_lines]
        A6[pos_secured_funding]
        A7[pos_other_flows]
    end
    subgraph Staging["10 Staging views: derivation rules D01-D09"]
        B1[stg_hqla_candidate]
        B2[stg_cashflow]
    end
    subgraph Rules["Rule tables"]
        R1[(ref_hqla_rule)]
        R2[(ref_cashflow_rule)]
    end
    subgraph Engine["Engine output"]
        C1[lcr_item<br/>audit trail]
        C2[lcr_daily_summary<br/>caps and ratio]
        C3[lcr_liq1_report]
        C4[lcr_movement_*]
        C5[lcr_dq_result]
    end
    A1 & A2 --> B1
    A3 & A4 & A5 & A6 & A7 --> B2
    B1 -- "20 classify" --> C1
    R1 --> C1
    B2 -- "30 apply rates" --> C1
    R2 --> C1
    C1 -- "40 caps, ratio" --> C2
    C2 -- "50 average" --> C3
    C1 & C2 -- "60 compare days" --> C4
    C1 & C2 -- "70 controls" --> C5
    C2 & C3 & C4 & C5 --> X[[Excel reporting pack]]
```

Three ideas carry the design.

1. **Rules are data.** Haircuts, run-off rates and their criteria sit in two rule tables. SQL contains one generic
   matching statement per table. A rate change is a row change (BR-15).
2. **Every position keeps its rule.** `lcr_item` holds one row per position per day with the rule ID, the rate and
   the weighted amount. Every total is a sum over this table, so every total can be drilled (BR-16).
3. **The explainer reuses the audit trail.** Two days of `lcr_item` joined on the position key give the movement
   at position level; no separate process is needed (BR-14).

## 2. Processing steps

| Step | Script | Reads | Writes | Requirement |
|---|---|---|---|---|
| 0 | `00_schema.sql` | — | All tables | — |
| 1 | `10_staging.sql` | `pos_*`, `ref_*` mappings, `run_parameter` | Views `v_param`, `stg_hqla_candidate`, `stg_cashflow` | BR-10 |
| 2 | `20_hqla.sql` | `stg_hqla_candidate`, `ref_hqla_rule` | `lcr_hqla_item`, HQLA rows of `lcr_item` | BR-01 to BR-03 |
| 3 | `30_cashflows.sql` | `stg_cashflow`, `ref_cashflow_rule` | Outflow and inflow rows of `lcr_item` | BR-05 to BR-09 |
| 4 | `40_lcr.sql` | `lcr_hqla_item`, `lcr_item` | `lcr_daily_summary`, `lcr_daily_line` | BR-04, BR-11, BR-12 |
| 5 | `50_liq1.sql` | `lcr_item`, `lcr_daily_summary` | `lcr_liq1_daily`, `lcr_liq1_report` | BR-13 |
| 6 | `60_movement.sql` | `lcr_daily_summary`, `lcr_daily_line`, `lcr_item` | `lcr_movement_summary`, `_line`, `_item`, `_commentary` | BR-14 |
| 7 | `70_controls.sql` | Everything above | `lcr_dq_result` | BR-17 |

Each script deletes and rebuilds its outputs, so a rerun is idempotent. Step 3 reads the result of step 2 (a
security that is not HQLA may be an inflow), so the order is fixed.

## 3. The rule engine

### 3.1 Matching

Each rule row has criteria columns and result columns. A candidate matches a rule when every non-empty criterion
equals the candidate's attribute. Among matching rules the lowest `priority` wins.

```sql
SELECT ... FROM (
    SELECT s.*, r.rule_id, r.rate_pct, ...,
           ROW_NUMBER() OVER (PARTITION BY s.as_of_date, s.source, s.direction, s.item_id
                              ORDER BY r.priority) AS rule_rank
    FROM stg_cashflow s
    JOIN ref_cashflow_rule r
      ON r.source = s.source AND r.direction = s.direction
     AND (r.cpty_group   IS NULL OR r.cpty_group   = s.cpty_group)
     AND (r.horizon_flag IS NULL OR r.horizon_flag = s.horizon_flag)
     ...
) WHERE rule_rank = 1;
```

Consequences of this design:

- **Specific before general.** "Operational deposit, fully insured" (priority 80) is tested before "operational
  deposit" (90).
- **Exclusions first.** An encumbered bond matches H010 at priority 10 before any level rule is tried.
- **Nothing drops out.** Each source has a catch-all at priority 999. If a deposit arrives with a counterparty type
  nobody has mapped, it runs off at 100% and control DQ07 reports it. The alternative, an inner join that silently
  loses the row, would understate outflows.
- **Missing data is unfavourable.** A range criterion on a NULL attribute is not satisfied, so an unrated bond
  cannot become Level 2.

### 3.2 Why derivations are in views and rates are in tables

A derivation such as "stable = insured and (transactional or relationship)" is logic: it combines columns. It
belongs in code, where it is reviewed and tested. A rate such as "5%" is a parameter set by a regulator: it belongs
in data, where it can change under change control without a release. The staging views do the first; the rule
tables hold the second. The Rule Catalogue (04) documents both.

## 4. HQLA

### 4.1 Classification and haircut

`stg_hqla_candidate` unions cash balances and securities and derives `asset_group`, `issuer_group` and
`rating_rank`. `20_hqla.sql` matches each candidate to `ref_hqla_rule` and computes
`weighted_value = market_value × (100 − haircut) / 100`.

### 4.2 Caps

With L1, L2A, L2B after haircuts:

```
adj_l2b_cap = MAX( L2B − 15/85 × (L1 + L2A),  L2B − 15/60 × L1,  0 )
adj_l2_cap  = MAX( L2A + L2B − adj_l2b_cap − 2/3 × L1,  0 )
HQLA        = L1 + L2A + L2B − adj_l2b_cap − adj_l2_cap
```

Why the fractions: if Level 2B may be at most 15% of the final stock, it may be at most 15/85 of everything else.
The second test, 15/60 × L1, handles the case where the 40% cap is also cutting Level 2A: Level 2 is then 40% of
the stock, Level 1 is 60%, and Level 2B's 15% is 15/60 of Level 1.

Worked example (UAT-C04): L1 = 60, L2A = 85, L2B = 30.

| Step | Calculation | Result |
|---|---|---|
| Test 1 | 30 − 15/85 × 145 | 4.41 |
| Test 2 | 30 − 15/60 × 60 | 15.00 |
| Level 2B adjustment | MAX(4.41, 15.00, 0) | 15.00 |
| Level 2 adjustment | MAX(85 + 30 − 15 − 2/3 × 60, 0) | 60.00 |
| HQLA | 175 − 15 − 60 | 100.00 |
| Check | Level 1 60%, Level 2A 25%, Level 2B 15% | Both caps exactly met |

The cap percentages are run parameters. The SQL derives the three fractions from them.

## 5. Cash flows

### 5.1 The horizon

`days = contractual date − reporting date` in calendar days. An item is inside the horizon when `days ≤ 30` or
when it has no contractual date (on demand). Day 30 is inside; day 31 is outside. The same expression is used for
deposits, repos, own debt and loans, so one test case per source (BR-10) proves consistency. An item whose date has
already passed is kept inside the horizon and reported by control DQ04.

### 5.2 Source by source

| Source | Exposure amount | Criteria derived in staging | Notes |
|---|---|---|---|
| Deposits | Balance | Counterparty group, stable, operational, insured, horizon | Term deposits with an early-withdrawal right stay inside the horizon |
| Secured funding | Cash amount | Collateral class, counterparty group, horizon | Repos are outflows; reverse repos and margin loans are inflows |
| Facilities | Limit − drawn, floored at 0 | Counterparty group; credit, liquidity or uncommitted | Uncommitted lines report in row 15, not row 13 |
| Other flows | Amount | Flow type, horizon | Direction comes from `ref_flow_type` |
| Loans | Balance if maturing inside the horizon, else next payment if due inside, else 0 | Counterparty group, performing, horizon | Revolving loans count only their minimum payment |
| Securities not in HQLA | Market value | Encumbered, horizon | Assets in the stock never appear here |

### 5.3 Unweighted amounts

LIQ1's unweighted column shows balances maturing or callable within 30 days. Each rule therefore carries
`in_unweighted_flag`. Rules that keep a balance out of the calculation (a term deposit due after day 30, a
non-performing loan) have the flag set to N. The balance stays in `lcr_item` for reconciliation but is left out of
the unweighted column.

## 6. Net outflows and the ratio

```
capped inflows = MIN( total inflows, 75% × total outflows )
net outflows   = total outflows − capped inflows
LCR            = HQLA ÷ net outflows          (NULL when net outflows = 0)
```

`lcr_daily_summary` keeps every intermediate value and three flags that say whether a cap changed the answer.

## 7. Template LIQ1

`50_liq1.sql` builds a daily value for each of the 23 rows and then averages over the period.

- Data rows come from `lcr_item` grouped by `liq1_row`.
- Sub-total and total rows come from `ref_liq1_rollup`.
- Row 1 is HQLA before caps; row 21 after caps; row 22 after the inflow cap.
- **Row 23 averages the daily ratios.** For the test quarter the average of ratios is 123.6% and row 21 ÷ row 22
  is 123.5%. The gap is small here and widens when the ratio is volatile; UAT-L02 shows 125% against 80%.
- Cells the template shades (rows 1, 9, 16, 21 to 23 unweighted) are NULL.

## 8. Movement explainer

### 8.1 Attribution

Let H be HQLA and N net outflows; 0 the previous day, 1 the reporting date.

```
LCR1 − LCR0  =  (H1 − H0) / N0        numerator effect
             +  H1/N1 − H1/N0         denominator effect
```

The identity is exact. The denominator effect equals `−H1 × (N1 − N0) / (N0 × N1)`, which is linear in the change
in N, so it can be shared out across lines in proportion to each line's change:

| Line type | Effect on the ratio (pp) |
|---|---|
| HQLA line i | 100 × ΔH_i / N0 |
| Outflow line j | −100 × H1 × ΔO_j / (N0 × N1) |
| Inflow line k | +100 × H1 × ΔI_k / (N0 × N1) |

Two synthetic lines make the lines add up to H and N on every day: **H-CAP** (minus the HQLA removed by the caps)
and **I-CAP** (minus the inflows removed by the 75% cap). When a cap starts to bind, its line moves and appears as
a driver in its own right.

Control CA03 checks, for every pair of days, that the line effects sum to the change in the ratio. The largest
residual over the test quarter is of the order of 1e-13 percentage points (floating-point noise).

### 8.2 Position level and reason codes

Positions on both days are joined on (component, source, item ID). The comparison of rule IDs gives the reason:

| Reason | Condition |
|---|---|
| NEW | Present today only |
| MATURED_OR_CLOSED | Present yesterday only |
| ROLLED_OVER | One NEW and one MATURED_OR_CLOSED trade on the same day with the same counterparty and product; shown once at the net effect |
| ENTERED_30D_WINDOW | Rule moved from an out-of-horizon rule to an in-horizon rule |
| LEFT_30D_WINDOW | The reverse (for example a term deposit rolled at maturity) |
| BECAME_ELIGIBLE / BECAME_INELIGIBLE | Liquid asset gained or lost HQLA status (for example pledged or released) |
| RECLASSIFIED | Any other change of rule (for example a flag changed at source) |
| BALANCE_CHANGE | Same rule, different amount |

Roll-over netting matters in practice: interbank placements and repos roll constantly, and without netting each
roll appears as two large offsetting lines that hide the real drivers.

The 25 positions with the largest absolute effect are kept per day. Position effects use amounts before the caps;
the cap effect is on the H-CAP line.

### 8.3 Draft commentary

`lcr_movement_commentary` assembles one paragraph per day: the headline, the largest HQLA line, the largest
net-outflow line, the largest position with its reason, and any cap that switched on or off. It is a first draft
for the analyst, not a finished explanation. It names the largest driver; it does not claim that driver explains
the whole move.

## 9. Controls

| ID | Type | Test | On failure |
|---|---|---|---|
| DQ01 | Data quality | Duplicate business keys | Stop; reload source |
| DQ02 | Data quality | Negative balances | Investigate with source owner |
| DQ03 | Data quality | Drawn above limit | Undrawn floored at zero; raise with limits team |
| DQ04 | Data quality | Contractual date already passed | Item kept in horizon; raise with source owner |
| DQ05 | Data quality | Code not in reference data | Conservative default applied; map the code |
| DQ06 | Data quality | Rating not on the scale | Asset not HQLA until fixed |
| DQ07 | Data quality | Position treated by a default rule | Review each hit before release |
| RC01 | Reconciliation | Source row count = audit-trail row count | Stop |
| RC02 | Reconciliation | Source balances = audit-trail unweighted amounts | Stop |
| RC03 | Reconciliation | All seven sources present for every date | Stop; feed missing |
| RC04 | Reconciliation | Row count swing above 10% day on day | Warn; confirm with source |
| CA01 | Calculation | Level 2 ≤ 40% and Level 2B ≤ 15% of HQLA after caps | Stop; defect |
| CA02 | Calculation | Net outflow identity; inflows capped | Stop; defect |
| CA03 | Calculation | Explainer has no residual | Stop; defect |
| CA04 | Calculation | Driver lines and LIQ1 totals equal the summary | Stop; defect |
| RG01 | Regulatory alert | Ratio below the minimum | Escalate immediately |
| RG02 | Regulatory alert | Ratio below the internal trigger | Escalate per liquidity policy |
| RG03 | Information | A cap is binding | Note in commentary |

## 10. Excel reporting pack

Built by `src/build_excel.py` from the engine database.

| Sheet | Content | How it is built |
|---|---|---|
| Cover | Headline figures, chart of the daily ratio, contents, assurance summary | Formulas over the other sheets |
| LIQ1 | Template in the disclosure layout | Data rows look up `d_liq1`; sub-totals are Excel sums compared with the engine's totals |
| Daily LCR | One row per day | Components from the engine; HQLA, cap limit, net outflows, ratio and flags recomputed by formula and compared with the engine |
| Movement | Explainer for a selected date | Date selector; SUMIFS and INDEX/MATCH over `d_mov_line` and `d_mov_item`; chart |
| Movement log | All days with commentary | Engine extract |
| HQLA | Composition by rule and cap workings for the selected date | SUMIFS over `d_rule_day`; cap formulas live |
| Cash flows | Outflows and inflows by rule for the selected date; inflow cap; ratio | SUMIFS; balance × rate by formula |
| Rules | The rule tables | Extract |
| Controls | Control results and UAT summary | Extract with count formulas |

The workbook is therefore a second implementation of the arithmetic above the rule level: caps, inflow cap, ratio
and attribution totals are all recomputed in Excel and must agree with SQL.

## 11. Daily procedure

1. Confirm the seven extracts for the reporting date are loaded.
2. Run the engine (`python src/run_lcr.py`), then the pack (`python src/build_excel.py`).
3. Open **Controls**. Any FAIL on a DQ, RC or CA control stops the release. Review DQ07 hits one by one.
4. Open **Movement** for the reporting date. Read the headline, then the lines, then the positions.
5. For each position in the top five, confirm the reason with the owner where it is not self-evident
   (Treasury for securities and wholesale funding; Finance for payables).
6. Edit the draft commentary and send the daily note.
7. If RG01 or RG02 is raised, follow the liquidity escalation procedure before anything else.

Document 06 walks through step 4 with real days from the test quarter.

## 12. Design decisions

| Decision | Alternative considered | Reason |
|---|---|---|
| Rules in tables with priority and wildcard criteria | CASE expressions in SQL | A rate change must not need a release; the rule catalogue can be generated from the tables and cannot drift |
| One generic match for all cash-flow sources | One statement per source | One place to test; adding a source means adding a staging block and rule rows |
| Catch-all default per source | Inner join to rules | A silently dropped row understates outflows; a default overstates them and is reported |
| Keep excluded balances in the audit trail with rate 0 | Filter them out in staging | Reconciliation to source stays exact; the explainer can say "entered the 30-day window" |
| Caps as synthetic driver lines | Scale every Level 2B position down pro rata | The analyst needs to see that a cap bound, not a small change spread over many positions |
| Position effects before caps | After caps | Position amounts stay equal to the audit trail; the cap is explained once |
| Average of daily ratios for row 23 | Ratio of averages | Required by DIS85 |
| SQLite for the demonstration | A server database | No installation; the SQL is portable (section 14) |

## 13. Limitations and backlog

| Ref | Item | Effect | Proposed approach |
|---|---|---|---|
| B-01 | Caps applied without unwinding short-term securities financing transactions | Stock could be over- or understated when repos of HQLA are material and the Level 2 share is near a cap | Add collateral level to `pos_secured_funding`; compute adjusted L1 / L2A / L2B before the cap formulas |
| B-02 | Single currency | No LCR by significant currency | Add currency to the partition of every aggregation; FX rates table |
| B-03 | Single entity | No consolidation | Entity dimension; intragroup elimination rules |
| B-04 | Maturing non-HQLA securities use market value as the redemption amount | Small misstatement for bonds trading away from par | Add nominal amount to `pos_securities` |
| B-05 | Fully insured treated as a flag | Partly insured deposits cannot be split | Carry insured amount; split in staging |
| B-06 | No holiday calendar | A holiday looks like a missing snapshot | Calendar table driving RC03 and the previous-day lookup |
| B-07 | Roll-over netting only when exactly one trade matures and one starts for a counterparty and product | Multi-trade rolls show gross | Net by counterparty and product group |

## 14. Portability

The SQL uses common table expressions and window functions (`ROW_NUMBER`, `LAG`), available on every current
platform. Three things are SQLite-specific:

| Used | Where | Replace with |
|---|---|---|
| `julianday(a) − julianday(b)` | `10_staging.sql`, `20_hqla.sql` | `DATEDIFF(day, b, a)` or date subtraction |
| Scalar `MAX(a, b, c)` / `MIN(a, b)` | `40_lcr.sql`, `10_staging.sql` | `GREATEST` / `LEAST` |
| `printf(...)`, `GROUP_CONCAT` | `60_movement.sql` commentary, `70_controls.sql` detail text | `FORMAT` / `TO_CHAR`, `STRING_AGG` / `LISTAGG` |

## 15. Traceability

| Requirement | Design section | Script | Rules | UAT |
|---|---|---|---|---|
| BR-01 to BR-03 | 4.1 | 20 | H010 to H990 | H01 to H12 |
| BR-04 | 4.2 | 40 | C01 to C03 | C01 to C07 |
| BR-05, BR-06 | 5 | 10, 30 | O100 to O199, O403 | O01 to O05, O08, O09 |
| BR-07 | 5 | 10, 30 | O200 to O207 | O07 |
| BR-08 | 5 | 10, 30 | O300 to O307, O401 to O407 | O06, O08 |
| BR-09 | 5 | 10, 30 | I100 to I499 | I01 to I04 |
| BR-10 | 5.1 | 10 | D04 | O02, O05, O07, O08, I01, I03, M02, D04 |
| BR-11, BR-12 | 6 | 40 | N01 to N05 | I05 to I07, R01 to R03 |
| BR-13 | 7 | 50 | L01 to L05 | L01, L02 |
| BR-14 | 8 | 60 | — | M01 to M05 |
| BR-15 | 3 | all | parameters | C07 |
| BR-16 | 1, 3 | 20, 30 | — | D05 |
| BR-17 | 9 | 70 | defaults | D01 to D06, H11 |
