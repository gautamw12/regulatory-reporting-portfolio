"""
Generate the two documents that must never drift from the system:

  docs/03_Data_Dictionary.md   from the table definitions (sql/00_schema.sql) plus the descriptions below
  docs/04_Rule_Catalogue.md    from the rule tables (data/reference/ref_*_rule.csv)

The script fails if a column has no description, so a schema change cannot be
released without the dictionary being updated.

Usage:  python src/build_docs.py
"""
from __future__ import annotations

import csv
import sys

import lcr_engine as eng

DOCS = eng.ROOT / "docs"

# ----------------------------------------------------------------------------- table descriptions
TABLES = {
    # source positions
    "pos_cash_reserves": ("Source", "Cash and central bank balances", "Treasury ledger / central bank statement", "as_of_date + account_id"),
    "pos_securities": ("Source", "Securities held by the bank (own portfolio)", "Securities sub-ledger and collateral management system", "as_of_date + security_id"),
    "pos_deposits": ("Source", "Customer and interbank deposits. Retail and small-business balances are pooled by segment; wholesale is one row per account", "Core banking system", "as_of_date + account_id"),
    "pos_loans": ("Source", "Loans, placements and nostro balances", "Loan system and treasury system", "as_of_date + loan_id"),
    "pos_credit_lines": ("Source", "Credit and liquidity facilities granted to customers", "Limits system", "as_of_date + facility_id"),
    "pos_secured_funding": ("Source", "Repos, reverse repos and margin loans", "Treasury / securities financing system", "as_of_date + trade_id"),
    "pos_other_flows": ("Source", "Other contractual and contingent items: derivatives, own debt, payables, trade finance", "Treasury, derivatives and finance systems", "as_of_date + item_id"),
    # reference
    "run_parameter": ("Reference", "Run parameters: horizon, caps, minimum ratio, disclosure period", "Liquidity reporting team", "param_name"),
    "ref_rating_scale": ("Reference", "Rating scale with a numeric rank so that rating tests are simple comparisons", "Liquidity reporting team", "credit_rating"),
    "ref_instrument_type": ("Reference", "Maps source instrument and balance types to the asset groups used by HQLA rules", "Liquidity reporting team", "instrument_type"),
    "ref_issuer_type": ("Reference", "Maps issuer types to the issuer groups used by HQLA rules", "Liquidity reporting team", "issuer_type"),
    "ref_counterparty_type": ("Reference", "Maps counterparty types to the four groupings the Basel text uses for deposits, facilities, inflows and secured funding", "Liquidity reporting team", "counterparty_type"),
    "ref_flow_type": ("Reference", "Direction (outflow or inflow) of each other-flow type", "Liquidity reporting team", "flow_type"),
    "ref_driver_line": ("Reference", "Lines used by the movement explainer", "Liquidity reporting team", "driver_line"),
    "ref_liq1_row": ("Reference", "Rows of disclosure template LIQ1", "Basel DIS85", "row_no"),
    "ref_liq1_rollup": ("Reference", "Which leaf rows add up to each LIQ1 total row", "Basel DIS85", "total_row + leaf_row"),
    "ref_hqla_rule": ("Rule", "HQLA classification and haircut rules", "Liquidity policy owner; change-controlled", "rule_id"),
    "ref_cashflow_rule": ("Rule", "Run-off, drawdown and inflow rate rules", "Liquidity policy owner; change-controlled", "rule_id"),
    # output
    "lcr_hqla_item": ("Output", "Every liquid-asset candidate with its level, haircut and the rule applied", "20_hqla.sql", "as_of_date + source + item_id"),
    "lcr_item": ("Output", "Audit trail: every position, every day, with the rule applied and the weighted amount", "20_hqla.sql, 30_cashflows.sql", "as_of_date + component + source + item_id"),
    "lcr_daily_summary": ("Output", "One row per day: stock, caps, flows, net outflows, ratio, flags", "40_lcr.sql", "as_of_date"),
    "lcr_daily_line": ("Output", "Daily amounts by driver line, including the two cap lines", "40_lcr.sql", "as_of_date + driver_line"),
    "lcr_liq1_daily": ("Output", "Daily value of each LIQ1 row", "50_liq1.sql", "as_of_date + row_no"),
    "lcr_liq1_report": ("Output", "LIQ1 disclosure values: simple averages over the period", "50_liq1.sql", "row_no"),
    "lcr_movement_summary": ("Output", "Day-on-day change in the ratio split into numerator and denominator effects", "60_movement.sql", "as_of_date"),
    "lcr_movement_line": ("Output", "Day-on-day change by driver line with its effect on the ratio", "60_movement.sql", "as_of_date + driver_line"),
    "lcr_movement_item": ("Output", "The 25 positions with the largest effect on the ratio each day, with a reason code", "60_movement.sql", "as_of_date + impact_rank"),
    "lcr_movement_commentary": ("Output", "One-paragraph draft commentary per day", "60_movement.sql", "as_of_date"),
    "lcr_dq_result": ("Output", "Result of each control for the run", "70_controls.sql", "check_id"),
}

COMMON = {
    "as_of_date": "Reporting date of the snapshot (close of business)",
    "currency": "Currency of the amount. Version 1.0 holds reporting currency (USD) only",
    "counterparty_type": "Counterparty classification; must exist in ref_counterparty_type",
    "counterparty_name": "Counterparty name, or a segment description for pooled rows",
    "description": "Free-text description",
    "maturity_date": "Contractual maturity date; empty when there is none",
    "rule_id": "Identifier of the rule applied; joins to the rule tables",
    "driver_line": "Movement-explainer line; joins to ref_driver_line",
    "liq1_row": "Row of template LIQ1 that the item reports in",
    "component": "HQLA, OUTFLOW or INFLOW",
    "source": "Which source feeds the item: CASH, SECURITY, DEPOSIT, SFT, FACILITY, OTHER or LOAN",
    "item_id": "Business key of the position in its source table",
    "prev_date": "Previous reporting date",
    "priority": "Order in which rules are tested; the lowest number that matches wins",
    "rule_name": "Plain-language statement of the treatment",
    "basel_ref": "Paragraph of the Basel Framework that the rule implements",
    "weighted_prev": "Weighted amount on the previous reporting date",
    "weighted_curr": "Weighted amount on the reporting date",
    "delta_weighted": "Change in weighted amount",
    "lcr_impact_pp": "Effect of the change on the ratio, in percentage points (sign: positive raises the LCR)",
    "unweighted_amount": "Balance before any rate or haircut",
    "weighted_amount": "Balance after haircut (HQLA) or after run-off / inflow rate (cash flows)",
    "row_no": "LIQ1 row number (1 to 23)",
}

COLS = {
    "pos_cash_reserves": {
        "account_id": "Ledger account identifier", "balance_type": "COINS_BANKNOTES, CB_RESERVES (can be drawn down in stress) or CB_REQUIRED_RESERVES (cannot)",
        "amount": "Balance at close of business"},
    "pos_securities": {
        "security_id": "Internal position identifier", "isin": "Security identifier (synthetic, ZZ prefix)", "security_name": "Issuer and maturity year",
        "issuer_type": "Issuer classification; must exist in ref_issuer_type", "instrument_type": "Instrument classification; must exist in ref_instrument_type",
        "issuer_risk_weight_pct": "Basel standardised credit risk weight of the issuer (0, 20, 50, 100). Empty for equities",
        "credit_rating": "Long-term external rating; must exist in ref_rating_scale. Empty when unrated",
        "market_value": "Current market value. The haircut is applied to this amount",
        "encumbered_flag": "Y when pledged or otherwise not freely transferable. Encumbered assets are not HQLA (LCR30.16)",
        "treasury_control_flag": "Y when the liquidity management function can monetise the asset (LCR30.13 to LCR30.25)",
        "main_index_flag": "Y when the equity is a constituent of a major stock index"},
    "pos_deposits": {
        "account_id": "Account or pool identifier", "customer_id": "Customer identifier; POOLED for segment pools", "customer_name": "Customer name or pool description",
        "customer_type": "Depositor classification; must exist in ref_counterparty_type", "product_type": "CURRENT, SAVINGS, TERM, VOSTRO or CUSTODY_CASH",
        "balance": "Balance at close of business", "insured_flag": "Y when fully covered by an effective deposit insurance scheme",
        "transactional_flag": "Y when salaries are credited to, or payments made from, the account",
        "relationship_flag": "Y when the depositor has other established relationships with the bank that make withdrawal unlikely",
        "operational_flag": "Y when held for clearing, custody or cash-management services. Honoured for wholesale depositors only",
        "early_withdrawal_flag": "Y when a term deposit can be withdrawn within 30 days without a significant penalty"},
    "pos_loans": {
        "loan_id": "Loan, pool or account identifier", "product_type": "MORTGAGE, PERSONAL, CREDIT_CARD, TERM_LOAN, TRADE_LOAN, INTERBANK_PLACEMENT or NOSTRO_OPERATIONAL",
        "outstanding_balance": "Principal outstanding", "performing_flag": "N when past due or impaired; such loans generate no inflow",
        "next_payment_date": "Date of the next contractual instalment or minimum payment", "next_payment_amount": "Amount of that payment (principal and interest)"},
    "pos_credit_lines": {
        "facility_id": "Facility or pool identifier", "facility_type": "CREDIT (general lending commitment) or LIQUIDITY (back-up to refinance the customer's debt, LCR40.61)",
        "committed_flag": "N when the bank can cancel unconditionally; treated as a contingent obligation",
        "limit_amount": "Committed or advised limit", "drawn_amount": "Amount drawn. Undrawn = limit less drawn, floored at zero"},
    "pos_secured_funding": {
        "trade_id": "Trade identifier", "trade_type": "REPO (bank borrows cash), REVERSE_REPO (bank lends cash) or MARGIN_LOAN",
        "collateral_class": "LCR class of the collateral: LEVEL_1, LEVEL_2A, LEVEL_2B_RMBS, LEVEL_2B_OTHER or NON_HQLA",
        "cash_amount": "Cash leg of the trade", "collateral_market_value": "Market value of the collateral (informational)"},
    "pos_other_flows": {
        "flow_type": "Type of item; must exist in ref_flow_type", "amount": "Contractual amount, or exposure amount for contingent items",
        "due_date": "Contractual payment date. Empty when the amount is already a 30-day figure or the item is contingent"},
    "run_parameter": {"param_name": "Parameter name", "param_value": "Value, held as text", },
    "ref_rating_scale": {"credit_rating": "Rating symbol", "rating_rank": "1 = AAA; a higher number is a lower rating", "rating_band": "Band used in the Basel text"},
    "ref_instrument_type": {"instrument_type": "Source instrument or balance type", "asset_group": "Group tested by HQLA rules"},
    "ref_issuer_type": {"issuer_type": "Source issuer type", "issuer_group": "PUBLIC, NON_FINANCIAL, FINANCIAL or SPV"},
    "ref_counterparty_type": {
        "deposit_group": "Grouping for deposit run-off: RETAIL, SME, NON_FIN_WHOLESALE, FIN_AND_OTHER",
        "facility_group": "Grouping for facility drawdown: RETAIL_SME, NON_FIN_WHOLESALE, BANK, OTHER_FINANCIAL, OTHER_LEGAL_ENTITY",
        "inflow_group": "Grouping for loan inflows: RETAIL_SME, NON_FIN_WHOLESALE, FINANCIAL",
        "sft_group": "Grouping for secured funding: CENTRAL_BANK, DOM_PUBLIC, OTHER"},
    "ref_flow_type": {"flow_type": "Other-flow type", "direction": "OUT or IN"},
    "ref_driver_line": {"sort_order": "Display order", "line_name": "Display name"},
    "ref_liq1_row": {"section": "Template section", "label": "Row label as in the template", "row_type": "DATA, SUBTOTAL, TOTAL or ADJUSTED",
                     "indent": "Indent level for display", "has_unweighted": "N when the template shades the unweighted cell",
                     "has_weighted": "N when the template shades the weighted cell"},
    "ref_liq1_rollup": {"total_row": "Sub-total or total row", "leaf_row": "Data row included in it"},
    "ref_hqla_rule": {
        "asset_group": "Criterion: asset group", "issuer_group": "Criterion: issuer group", "encumbered_flag": "Criterion: encumbrance",
        "treasury_control_flag": "Criterion: control by the liquidity function", "rw_min_excl": "Criterion: issuer risk weight strictly above this value",
        "rw_max_incl": "Criterion: issuer risk weight at or below this value", "rating_rank_min": "Criterion: rating rank at or above (i.e. rating no better than)",
        "rating_rank_max": "Criterion: rating rank at or below (i.e. rating at least as good as)", "main_index_flag": "Criterion: index membership",
        "hqla_level": "Result: LEVEL_1, LEVEL_2A, LEVEL_2B or NON_HQLA", "haircut_pct": "Result: haircut applied to market value",
        "exclusion_reason": "Result: reason code when the asset is not HQLA"},
    "ref_cashflow_rule": {
        "direction": "OUT (outflow) or IN (inflow)", "cpty_group": "Criterion: counterparty grouping (meaning depends on source)",
        "product_class": "Criterion: product, collateral or flow class (meaning depends on source)", "stable_flag": "Criterion: derived stable-deposit flag",
        "operational_flag": "Criterion: derived operational-deposit flag", "insured_flag": "Criterion: deposit insurance",
        "horizon_flag": "Criterion: IN when due or callable within the 30-day horizon, OUT otherwise", "performing_flag": "Criterion: loan performance",
        "rate_pct": "Result: run-off, drawdown or inflow rate", "in_unweighted_flag": "Result: Y when the balance is shown in the LIQ1 unweighted column",
        "rate_basis": "BASEL (rate set by the standard), NATIONAL_DISCRETION_ASSUMED (assumption), INTERNAL_POLICY or CONSERVATIVE_DEFAULT"},
    "lcr_hqla_item": {
        "asset_group": "Derived asset group (D01)", "issuer_group": "Derived issuer group (D02)", "credit_rating": "Rating as received",
        "risk_weight_pct": "Issuer risk weight as received", "market_value": "Market value as received", "hqla_level": "Level assigned",
        "haircut_pct": "Haircut assigned", "weighted_value": "Market value x (1 - haircut)", "exclusion_reason": "Why the asset is not HQLA, when it is not"},
    "lcr_item": {"rate_pct": "HQLA: 100 less haircut. Cash flows: run-off or inflow rate", "in_unweighted_flag": "Y when the balance counts in the LIQ1 unweighted column",
                 "days_to_maturity": "Calendar days from the reporting date to the contractual date"},
    "lcr_daily_summary": {
        "level_1": "Level 1 assets", "level_2a": "Level 2A assets after the 15% haircut, before caps", "level_2b": "Level 2B assets after haircuts, before caps",
        "hqla_pre_cap": "Level 1 + 2A + 2B before caps (LIQ1 row 1)", "adj_l2b_cap": "Amount removed by the 15% Level 2B cap",
        "adj_l2_cap": "Amount removed by the 40% Level 2 cap", "hqla": "Stock of HQLA after caps: the numerator (LIQ1 row 21)",
        "total_outflows": "Total weighted outflows (LIQ1 row 16)", "total_inflows": "Total weighted inflows before the cap (LIQ1 row 20)",
        "inflow_cap_limit": "75% of total outflows", "capped_inflows": "Lower of total inflows and the cap limit",
        "net_outflows": "Outflows less capped inflows: the denominator (LIQ1 row 22)", "lcr_pct": "HQLA / net outflows x 100. NULL when net outflows are zero",
        "surplus": "HQLA less net outflows", "l2b_cap_binding_flag": "Y when the Level 2B cap removed anything",
        "l2_cap_binding_flag": "Y when the Level 2 cap removed anything", "inflow_cap_binding_flag": "Y when inflows exceeded the cap",
        "breach_flag": "Y when the ratio is below the regulatory minimum"},
    "lcr_daily_line": {"unweighted_amount": "In-scope balance of the line", "weighted_amount": "Weighted amount of the line; the cap lines carry the (negative) cap effect"},
    "lcr_liq1_daily": {"unweighted_amount": "Daily unweighted value; NULL where the template shades the cell", "weighted_amount": "Daily weighted value; row 23 holds the ratio in percent"},
    "lcr_liq1_report": {"period_start": "First day of the disclosure period", "period_end": "Last day of the disclosure period", "section": "Template section",
                        "label": "Row label", "unweighted_avg": "Simple average of the daily unweighted values", "weighted_avg": "Simple average of the daily weighted values; row 23 is the average of daily ratios",
                        "n_observations": "Number of daily observations in the average"},
    "lcr_movement_summary": {
        "lcr_prev": "Ratio on the previous date", "lcr_curr": "Ratio on the reporting date", "lcr_change_pp": "Change in percentage points",
        "hqla_prev": "HQLA on the previous date", "hqla_curr": "HQLA on the reporting date", "hqla_change": "Change in HQLA",
        "net_prev": "Net outflows on the previous date", "net_curr": "Net outflows on the reporting date", "net_change": "Change in net outflows",
        "numerator_effect_pp": "Part of the change due to HQLA: 100 x (H1 - H0) / N0", "denominator_effect_pp": "Part of the change due to net outflows: 100 x (H1/N1 - H1/N0)"},
    "lcr_movement_line": {},
    "lcr_movement_item": {
        "rule_prev": "Rule on the previous date; empty for a new position", "rule_curr": "Rule on the reporting date; empty for a matured position",
        "unweighted_prev": "Balance on the previous date", "unweighted_curr": "Balance on the reporting date",
        "reason_code": "NEW, MATURED_OR_CLOSED, ROLLED_OVER, ENTERED_30D_WINDOW, LEFT_30D_WINDOW, BECAME_ELIGIBLE, BECAME_INELIGIBLE, RECLASSIFIED or BALANCE_CHANGE",
        "impact_rank": "1 = largest absolute effect on the ratio that day"},
    "lcr_movement_commentary": {"commentary": "Draft text: headline, largest numerator and denominator lines, largest position, cap changes"},
    "lcr_dq_result": {"check_id": "Control identifier (DQ, RC, CA or RG prefix)", "check_name": "What the control tests", "check_type": "DATA_QUALITY, RECONCILIATION, CALCULATION or REGULATORY_ALERT",
                      "severity": "HIGH, MEDIUM or INFO", "failed_count": "Number of exceptions", "status": "PASS, FAIL, WARN, ALERT or INFO", "detail": "Supporting figures"},
}


def describe(table: str, col: str) -> str:
    if col in COLS.get(table, {}):
        return COLS[table][col]
    if col in COMMON:
        return COMMON[col]
    raise KeyError(f"no description for {table}.{col}")


def read_csv(name: str) -> list[dict]:
    with open(eng.REF_DIR / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ----------------------------------------------------------------------------- 03 data dictionary
def data_dictionary() -> str:
    conn = eng.connect()
    eng.create_schema(conn)
    out = ["""# Data Dictionary — LCR Reporting Pack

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
|---|---|---|---|---|"""]
    for t, (layer, content, owner, key) in TABLES.items():
        out.append(f"| `{t}` | {layer} | {content} | {owner} | {key} |")
    n = 3
    for layer, heading in (("Source", "Source position tables"), ("Reference", "Reference tables"), ("Rule", "Rule tables"),
                           ("Output", "Engine output tables")):
        out.append(f"\n## {n}. {heading}\n")
        n += 1
        for t, (lay, content, owner, key) in TABLES.items():
            if lay != layer:
                continue
            out.append(f"### `{t}`\n\n{content}.\n")
            out.append("| Column | Type | Required | Description |\n|---|---|---|---|")
            for c in conn.execute(f"PRAGMA table_info({t})"):
                req = "Yes" if (c["notnull"] or c["pk"]) else "No"
                out.append(f"| `{c['name']}` | {c['type']} | {req} | {describe(t, c['name'])} |")
            out.append("")
    missing = [r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'") if r["name"] not in TABLES]
    if missing:
        raise KeyError(f"tables without an entry: {missing}")

    out.append(f"## {n}. Code lists\n")
    for title, file, cols in (("Counterparty types (`ref_counterparty_type`)", "ref_counterparty_type.csv",
                               ["counterparty_type", "description", "deposit_group", "facility_group", "inflow_group", "sft_group"]),
                              ("Instrument types (`ref_instrument_type`)", "ref_instrument_type.csv", ["instrument_type", "asset_group", "description"]),
                              ("Issuer types (`ref_issuer_type`)", "ref_issuer_type.csv", ["issuer_type", "issuer_group", "description"]),
                              ("Other-flow types (`ref_flow_type`)", "ref_flow_type.csv", ["flow_type", "direction", "description"]),
                              ("Driver lines (`ref_driver_line`)", "ref_driver_line.csv", ["driver_line", "component", "line_name"])):
        out.append(f"### {title}\n")
        out.append("| " + " | ".join(cols) + " |\n|" + "---|" * len(cols))
        out.extend("| " + " | ".join(r[c] for c in cols) + " |" for r in read_csv(file))
        out.append("")
    out.append("### Rating scale (`ref_rating_scale`)\n")
    out.append(", ".join(f"{r['credit_rating']} = {r['rating_rank']}" for r in read_csv("ref_rating_scale.csv")) + ".\n")

    out.append(f"## {n + 1}. Lineage: from source column to reported number\n")
    out.append("""| Reported number | Built from | Through |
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
""")
    return "\n".join(out)


# ----------------------------------------------------------------------------- 04 rule catalogue
def crit_hqla(r: dict) -> str:
    parts = []
    if r["asset_group"]:
        parts.append(f"asset group = {r['asset_group']}")
    if r["issuer_group"]:
        parts.append(f"issuer group = {r['issuer_group']}")
    if r["encumbered_flag"]:
        parts.append(f"encumbered = {r['encumbered_flag']}")
    if r["treasury_control_flag"]:
        parts.append(f"treasury control = {r['treasury_control_flag']}")
    if r["rw_min_excl"] != "":
        parts.append(f"risk weight > {float(r['rw_min_excl']):g}%")
    if r["rw_max_incl"] != "":
        parts.append(f"risk weight ≤ {float(r['rw_max_incl']):g}%")
    ranks = {x["rating_rank"]: x["credit_rating"] for x in read_csv("ref_rating_scale.csv")}
    if r["rating_rank_max"] and r["rating_rank_min"]:
        parts.append(f"rating {ranks[r['rating_rank_min']]} to {ranks[r['rating_rank_max']]}")
    if r["main_index_flag"]:
        parts.append(f"main index = {r['main_index_flag']}")
    return "; ".join(parts) or "any (catch-all)"


def crit_cf(r: dict) -> str:
    names = [("cpty_group", "counterparty group"), ("product_class", "class"), ("stable_flag", "stable"), ("operational_flag", "operational"),
             ("insured_flag", "insured"), ("horizon_flag", "horizon"), ("performing_flag", "performing")]
    parts = [f"{label} = {r[k]}" for k, label in names if r[k]]
    return "; ".join(parts) or "any (catch-all)"


BASIS = {"BASEL": "Basel", "NATIONAL_DISCRETION_ASSUMED": "**Assumed** (national discretion)", "INTERNAL_POLICY": "Internal policy",
         "CONSERVATIVE_DEFAULT": "Conservative default"}


def rule_catalogue() -> str:
    hq = sorted(read_csv("ref_hqla_rule.csv"), key=lambda r: int(r["priority"]))
    cf = read_csv("ref_cashflow_rule.csv")
    out = [f"""# Rule Catalogue — LCR Reporting Pack

| | |
|---|---|
| Document | 04 — Rule catalogue |
| Version | 1.0 |
| Regulatory basis | Basel Framework: LCR20 (calculation), LCR30 (HQLA), LCR40 (cash flows), DIS85 (disclosure) |
| Generated from | `data/reference/ref_hqla_rule.csv` ({len(hq)} rules) and `ref_cashflow_rule.csv` ({len(cf)} rules) |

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
|---|---|---|---|"""]
    for k, (v, desc) in eng.DEFAULT_PARAMETERS.items():
        out.append(f"| `{k}` | {v} | {desc} | {'Bank risk appetite (illustrative)' if k == 'INTERNAL_TRIGGER_PCT' else 'Basel'} |")
    out.append("""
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
|---|---|---|---|---|---|---|""")
    for r in hq:
        lvl = {"LEVEL_1": "Level 1", "LEVEL_2A": "Level 2A", "LEVEL_2B": "Level 2B", "NON_HQLA": "Not HQLA"}[r["hqla_level"]]
        hc = "—" if r["hqla_level"] == "NON_HQLA" else f"{float(r['haircut_pct']):g}%"
        out.append(f"| {r['rule_id']} | {r['priority']} | {r['rule_name']} | {crit_hqla(r)} | {lvl} | {hc} | {r['basel_ref']} |")
    out.append("""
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
""")
    sections = [("6. Cash outflow rules", "OUT", [("DEPOSIT", "Deposits"), ("SFT", "Secured funding (repos)"), ("FACILITY", "Credit and liquidity facilities"),
                                                ("OTHER", "Derivatives, own debt, other contractual and contingent items")]),
                ("7. Cash inflow rules", "IN", [("SFT", "Secured lending (reverse repos, margin loans)"), ("LOAN", "Loans, placements and nostro balances"),
                                               ("SECURITY", "Securities not in the HQLA stock"), ("OTHER", "Derivatives and other contractual inflows")])]
    for heading, direction, groups in sections:
        out.append(f"## {heading}\n")
        for src, label in groups:
            out.append(f"### {label}\n")
            out.append("| Rule | Priority | Treatment | Criteria | Rate | LIQ1 row | In unweighted | Basis | Basel ref |\n|---|---|---|---|---|---|---|---|---|")
            for r in sorted([x for x in cf if x["direction"] == direction and x["source"] == src], key=lambda x: int(x["priority"])):
                out.append(f"| {r['rule_id']} | {r['priority']} | {r['rule_name']} | {crit_cf(r)} | {float(r['rate_pct']):g}% | {r['liq1_row']} | "
                           f"{r['in_unweighted_flag']} | {BASIS[r['rate_basis']]} | {r['basel_ref']} |")
            out.append("")
    out.append("""## 8. Net cash outflows and the ratio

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
|---|---|---|---|""")
    says = {"O300": "Rate set at national discretion (LCR40.67 to LCR40.69)", "O406": "A low rate, 5% or less (LCR40.71)",
            "O407": "Rate set at national discretion (LCR40.67 to LCR40.69)", "I402": "Treatment set at national discretion (LCR40.93)"}
    for r in cf:
        if r["rate_basis"] == "NATIONAL_DISCRETION_ASSUMED":
            out.append(f"| {r['rule_id']} | {r['rule_name']} | {float(r['rate_pct']):g}% | {says[r['rule_id']]} |")
    out.append("""
Also assumed: the deposit insurance scheme does not meet the additional criteria for the 3% stable-deposit rate (LCR40.11), so stable deposits run off at 5%.

## 11. Changing a rule

| Change | What is edited | Code change | Evidence required |
|---|---|---|---|
| A rate or haircut changes | One value in a rule row | None | UAT case for the rule re-run; before / after LIQ1 comparison |
| A new treatment is added | New rule row with criteria and priority | None, if existing criteria are enough | New UAT case; DQ07 confirms nothing falls to default |
| A new attribute is needed to tell cases apart | New source column, derivation in `10_staging.sql`, new criterion column | Staging view and the generic match | Design update, regression run of all UAT cases |
| A cap or the horizon changes | `run_parameter` | None | UAT-C07 shows the cap is parameter-driven |
""")
    return "\n".join(out)


def main() -> int:
    DOCS.mkdir(exist_ok=True)
    (DOCS / "03_Data_Dictionary.md").write_text(data_dictionary(), encoding="utf-8")
    (DOCS / "04_Rule_Catalogue.md").write_text(rule_catalogue(), encoding="utf-8")
    print("written docs/03_Data_Dictionary.md, docs/04_Rule_Catalogue.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
