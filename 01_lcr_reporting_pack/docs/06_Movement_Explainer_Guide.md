# Movement Explainer Guide — "Why did the ratio move?"

| | |
|---|---|
| Document | 06 — How to read the day-on-day explainer |
| Audience | Liquidity Reporting analysts; Treasury |
| Where | Excel pack, sheets **Movement** and **Movement log**; tables `lcr_movement_*` |

Every figure below comes from the test quarter in this repository (Q3 2026, synthetic data). Open
`output/LCR_Reporting_Pack.xlsx`, go to **Movement**, and type the date into the yellow cell to follow along.

## 1. Read it in three passes

| Pass | Look at | Question it answers |
|---|---|---|
| 1 | Headline block | Did the numerator (HQLA) or the denominator (net outflows) move? |
| 2 | Driver-line table and chart | Which line? Are several lines offsetting each other? |
| 3 | Top ten positions | Which position, and what happened to it: balance, calendar, or classification? |

The reason code in pass 3 tells you who to call. A **BALANCE_CHANGE** is a business event: someone moved money.
An **ENTERED_30D_WINDOW** is the calendar: nothing happened today, a maturity came into range. A **RECLASSIFIED**
is a data event: a flag changed at source, and the first question is whether it should have.

## 2. Worked examples

### 2.1 11 August 2026: the calendar moved the ratio by 13 points

| | Previous day | Reporting date | Change |
|---|---|---|---|
| LCR | 130.5% | 117.1% | −13.4 pp |
| HQLA (USD m) | 9,171 | 9,160 | −12 |
| Net outflows (USD m) | 7,029 | 7,821 | +792 |

**Pass 1.** HQLA is flat. The whole move is the denominator: −13.2 pp of the −13.4 pp.

**Pass 2.** One line: *Non-operational deposits – financial and other legal entities*, +794m, −13.2 pp.

**Pass 3.** One position: `DEP-OFI-0015` Glenmore Life Assurance, **ENTERED_30D_WINDOW**, rule O120 → O141,
weighted +800m, −13.3 pp.

**What happened.** Nothing happened on 11 August. An USD 800m term deposit from an insurer matures on
10 September. On 10 August that was 31 days away and outside the calculation. On 11 August it is 30 days away, so
the full balance runs off at 100% (financial counterparty, LCR40.42).

**What to say.** "LCR down 13 points to 117% on a single USD 800m insurer term deposit entering the 30-day
window. No change in the liquidity buffer. Ratio recovers if the deposit is rolled; Treasury to confirm intention."

**Follow-up.** On 10 September the same deposit shows **LEFT_30D_WINDOW** (rolled for six months): −800m outflows,
+14.8 pp. An analyst who saw the first move knew the second was coming.

**Lesson.** Large wholesale maturities are known in advance. A forward look at term deposits and own debt
maturing in 31 to 45 days would have predicted this drop three weeks earlier.

### 2.2 15 July 2026: three things on one day, two of them offsetting

| | Previous day | Reporting date | Change |
|---|---|---|---|
| LCR | 130.0% | 121.9% | −8.1 pp |
| HQLA (USD m) | 9,450 | 8,868 | −582 |
| Net outflows (USD m) | 7,268 | 7,276 | +8 |

**Pass 1.** Looks simple: HQLA fell, net outflows did not move. Numerator effect −8.0 pp, denominator −0.1 pp.

**Pass 2.** Not simple. Net outflows are flat because two lines cancel:

| Line | Change (USD m) | Effect |
|---|---|---|
| Level 1 – central bank reserves | −582 | −8.0 pp |
| Non-operational deposits – non-financial | −241 | +4.0 pp |
| Other contractual funding obligations | +199 | −3.3 pp |

**Pass 3.**

| Position | Reason | Weighted | Effect |
|---|---|---|---|
| `CB-RES-01` central bank settlement account | BALANCE_CHANGE | −582 | −8.0 pp |
| `DEP-CORP-0061` Hawksworth Energy | BALANCE_CHANGE | −238 | +4.0 pp |
| `OTH-0018` interim dividend payable 14 Aug | ENTERED_30D_WINDOW | +200 | −3.4 pp |

**What happened.** A corporate client withdrew about USD 600m. Cash left the central bank account (HQLA down by
about 600) and the deposit's 40% run-off left the outflows (down by about 240). Net effect of the withdrawal
alone: about −4 pp. On the same day the bank's own USD 200m dividend, payable on 14 August, came inside 30 days
and added 200 to outflows. (The other small daily flows explain why the table shows 582 and 238.)

**Lesson.** A flat total is not "no movement". The draft commentary reports net outflows as "+8m" and names the
largest line; the analyst must still read the lines. This is why the commentary is a draft.

### 2.3 24 August 2026: a cap starts to bind

| | Previous day | Reporting date | Change |
|---|---|---|---|
| LCR | 121.8% | 110.3% | −11.5 pp |
| HQLA (USD m) | 8,975 | 8,207 | −768 |
| Net outflows (USD m) | 7,370 | 7,439 | +69 |

**Pass 2.**

| Line | Change (USD m) | Effect |
|---|---|---|
| Level 1 – securities | −1,000 | −13.6 pp |
| Level 2B securities (after haircut) | +501 | +6.8 pp |
| **Cap adjustment (40% Level 2 / 15% Level 2B)** | **−266** | **−3.6 pp** |
| Non-operational deposits – financial | +212 | −3.2 pp |

**What happened.** Treasury sold USD 1,000m of government bonds and bought USD 800m of corporate bonds rated A to
BBB and USD 200m of index equities. The yield is better; the liquidity value is not. Two effects stack:

1. **Haircut.** 1,000 of Level 1 at 100% became 1,000 of Level 2B at 50%: −500 of HQLA.
2. **Cap.** Level 2B rose to 1,498 after haircut. With Level 1 at 5,193 and Level 2A at 1,783, the limit is
   15/85 × (5,193 + 1,783) = 1,231. The excess, 266, does not count at all.

So USD 1,000m of bonds switched cost USD 766m of HQLA, not the 500 the haircut alone suggests. The **HQLA** sheet
shows the cap workings for the selected date as live formulas.

**What to say.** "LCR down 11.5 points to 110%. Portfolio switch from government to corporate bonds and equities:
−500m from haircuts and a further −266m because Level 2B now exceeds 15% of the buffer. Each further dollar of
Level 2B adds nothing to HQLA until Level 1 is rebuilt."

**Follow-up.** The cap bound for 11 business days. On 7 September the ratio touched 109.5%, below the 110%
internal trigger (control RG02). On 8 September Treasury sold the corporate bonds; the cap line returned to zero
and the commentary reads "Level 2B cap (15%) no longer binding".

## 3. Patterns worth recognising

| What you see | Usual cause | Check |
|---|---|---|
| Reserves down, a deposit line down by 5% to 40% of the same amount | Customer withdrawal | Which client; one-off or trend |
| Reserves up, no outflow change | Term funding raised beyond 30 days | Issuance or long-dated deposit |
| A 100% line jumps, reason ENTERED_30D_WINDOW | Wholesale maturity came into range | Roll intention; forward maturity ladder |
| Level 1 down, Level 2 up, cap line negative | Portfolio switch into lower-quality assets | Cap headroom on the HQLA sheet |
| Facilities line down, reserves down | Customers drawing committed lines | Whether drawings are concentrated |
| Several ROLLED_OVER lines, small net | Routine roll of placements and repos | Nothing, unless the net is large |
| RECLASSIFIED on a large deposit | A flag changed: insured, operational, customer type | Source data owner: is the change intended |
| BECAME_INELIGIBLE on a bond | Pledged as collateral | Collateral management: for how long |
| Large NEW with no matching exit | Genuinely new business | Treasury |
| Change is large but no single position stands out | Broad move across a pooled segment (for example month-end retail salary flows) | Line level is the right level of explanation |

## 4. What the explainer does not do

- It explains **what** moved, not **why** the client or the desk acted. That still takes a conversation.
- Position effects are before the HQLA caps. When the cap line is non-zero, read it together with the Level 2B positions.
- Retail and small-business balances are pooled, so the lowest level for them is the pool.
- A roll into a new trade with a different counterparty appears as NEW plus MATURED_OR_CLOSED, not ROLLED_OVER.
- The attribution splits the change into a numerator part and a denominator part in that order. Reversing the
  order would give slightly different parts with the same total. The convention is fixed and documented
  (Functional Design 8.1) so that numbers are comparable from day to day.

## 5. Query the same thing in SQL

```sql
-- Headline
SELECT * FROM lcr_movement_summary WHERE as_of_date = '2026-08-11';

-- By line, largest first
SELECT d.line_name, ROUND(m.delta_weighted / 1e6, 1) AS change_usd_m, ROUND(m.lcr_impact_pp, 2) AS impact_pp
FROM lcr_movement_line m JOIN ref_driver_line d ON d.driver_line = m.driver_line
WHERE m.as_of_date = '2026-08-11'
ORDER BY ABS(m.lcr_impact_pp) DESC;

-- By position
SELECT impact_rank, item_id, description, reason_code, rule_prev, rule_curr,
       ROUND(delta_weighted / 1e6, 1) AS change_usd_m, ROUND(lcr_impact_pp, 2) AS impact_pp
FROM lcr_movement_item
WHERE as_of_date = '2026-08-11' AND impact_rank <= 10
ORDER BY impact_rank;

-- Forward look: wholesale funding that will enter the window in the next 15 days
SELECT item_id, description, days_to_maturity, ROUND(unweighted_amount / 1e6, 1) AS balance_usd_m
FROM lcr_item
WHERE as_of_date = '2026-08-10' AND component = 'OUTFLOW'
  AND days_to_maturity BETWEEN 31 AND 45
ORDER BY unweighted_amount DESC;
```
