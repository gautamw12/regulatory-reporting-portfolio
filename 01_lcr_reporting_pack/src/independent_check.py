"""
Independent re-performance of the LCR.

A second, deliberately different implementation: plain Python if/else written
straight from the Basel text, reading the raw position CSVs. It shares no code
and no rule table with the SQL engine. If both arrive at the same HQLA, net
outflows and ratio for every day, a mistake would have to be made twice, in two
different ways, to go unnoticed.

Usage:  python src/independent_check.py      (run src/run_lcr.py first)
Exit code 1 if any day differs by more than one currency unit.
"""
from __future__ import annotations

import csv
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POS = ROOT / "data" / "positions"
RANK = {r: i for i, r in enumerate(
    ["AAA", "AA+", "AA", "AA-", "A+", "A", "A-", "BBB+", "BBB", "BBB-", "BB+", "BB", "BB-", "B+", "B", "B-", "CCC"], start=1)}
PUBLIC = {"SOVEREIGN", "CENTRAL_BANK", "PSE", "MDB"}
FINANCIAL = {"BANK", "OTHER_FINANCIAL"}
NON_FIN_WHOLESALE = {"NON_FIN_CORPORATE", "SOVEREIGN", "CENTRAL_BANK", "PSE", "MDB"}


def rows(name: str):
    with open(POS / f"{name}.csv", newline="", encoding="utf-8") as f:
        yield from csv.DictReader(f)


def days(as_of: str, other: str) -> int | None:
    return (date.fromisoformat(other) - date.fromisoformat(as_of)).days if other else None


def within(as_of: str, other: str) -> bool:
    n = days(as_of, other)
    return n is not None and n <= 30


def security_weight(s: dict) -> tuple[str, float]:
    """Return (level, weight after haircut) for one security."""
    if s["encumbered_flag"] == "Y" or s["treasury_control_flag"] == "N":
        return "NONE", 0.0
    kind, issuer = s["instrument_type"], s["issuer_type"]
    rank = RANK.get(s["credit_rating"])
    rw = float(s["issuer_risk_weight_pct"]) if s["issuer_risk_weight_pct"] != "" else None
    if kind in ("GOVT_BOND", "CB_BILL", "PSE_BOND", "MDB_BOND") and issuer in PUBLIC:
        if rw == 0:
            return "L1", 1.0
        if rw is not None and rw <= 20:
            return "L2A", 0.85
        if rank is not None and 8 <= rank <= 10:
            return "L2B", 0.50
        return "NONE", 0.0
    if kind == "CORPORATE_BOND" and issuer == "NON_FIN_CORPORATE" and rank is not None:
        if rank <= 4:
            return "L2A", 0.85
        if rank <= 10:
            return "L2B", 0.50
    if kind == "COVERED_BOND" and rank is not None and rank <= 4:
        return "L2A", 0.85
    if kind == "RMBS" and rank is not None and rank <= 3:
        return "L2B", 0.75
    if kind == "EQUITY" and issuer == "NON_FIN_CORPORATE" and s["main_index_flag"] == "Y":
        return "L2B", 0.50
    return "NONE", 0.0


def deposit_rate(d: dict) -> float:
    a, ctype = d["as_of_date"], d["customer_type"]
    callable_now = d["maturity_date"] == "" or within(a, d["maturity_date"]) or d["early_withdrawal_flag"] == "Y"
    if not callable_now:
        return 0.0
    if ctype in ("RETAIL", "SME"):
        stable = d["insured_flag"] == "Y" and (d["transactional_flag"] == "Y" or d["relationship_flag"] == "Y")
        return 0.05 if stable else 0.10
    if d["operational_flag"] == "Y":
        return 0.05 if d["insured_flag"] == "Y" else 0.25
    if ctype in NON_FIN_WHOLESALE:
        return 0.20 if d["insured_flag"] == "Y" else 0.40
    return 1.0


def facility_rate(f: dict) -> float:
    if f["committed_flag"] == "N":
        return 0.02
    ctype, liquidity = f["counterparty_type"], f["facility_type"] == "LIQUIDITY"
    if ctype in ("RETAIL", "SME"):
        return 0.05
    if ctype in NON_FIN_WHOLESALE:
        return 0.30 if liquidity else 0.10
    if ctype == "BANK":
        return 0.40
    if ctype == "OTHER_FINANCIAL":
        return 1.0 if liquidity else 0.40
    return 1.0


def repo_rate(s: dict) -> float:
    coll, cpty = s["collateral_class"], s["counterparty_type"]
    if coll == "LEVEL_1" or cpty == "CENTRAL_BANK":
        return 0.0
    if coll == "LEVEL_2A":
        return 0.15
    if cpty in ("SOVEREIGN", "PSE", "MDB") or coll == "LEVEL_2B_RMBS":
        return 0.25
    if coll == "LEVEL_2B_OTHER":
        return 0.50
    return 1.0


def reverse_repo_rate(s: dict) -> float:
    coll = s["collateral_class"]
    if coll == "NON_HQLA":
        return 0.50 if s["trade_type"] == "MARGIN_LOAN" else 1.0
    return {"LEVEL_1": 0.0, "LEVEL_2A": 0.15, "LEVEL_2B_RMBS": 0.25, "LEVEL_2B_OTHER": 0.50}[coll]


OTHER_OUT = {"DERIV_NET_OUTFLOW": 1.0, "DERIV_COLLATERAL_OUTFLOW": 1.0, "UNSECURED_DEBT_ISSUED": 1.0,
             "STRUCTURED_FUNDING_ISSUED": 1.0, "OTHER_CONTRACTUAL_OUTFLOW": 1.0, "TRADE_FINANCE_CONTINGENT": 0.05,
             "GUARANTEE_NON_TRADE": 0.10}
OTHER_IN = {"DERIV_NET_INFLOW": 1.0, "OTHER_CONTRACTUAL_INFLOW": 0.50}


def compute() -> dict[str, dict]:
    res: dict[str, dict] = defaultdict(lambda: dict(l1=0.0, l2a=0.0, l2b=0.0, out=0.0, inf=0.0))
    for c in rows("pos_cash_reserves"):
        if c["balance_type"] in ("COINS_BANKNOTES", "CB_RESERVES"):
            res[c["as_of_date"]]["l1"] += float(c["amount"])
    for s in rows("pos_securities"):
        a, mv = s["as_of_date"], float(s["market_value"])
        level, w = security_weight(s)
        if level == "L1":
            res[a]["l1"] += mv * w
        elif level == "L2A":
            res[a]["l2a"] += mv * w
        elif level == "L2B":
            res[a]["l2b"] += mv * w
        elif s["encumbered_flag"] == "N" and within(a, s["maturity_date"]):
            res[a]["inf"] += mv                       # non-HQLA security redeeming inside 30 days
    for d in rows("pos_deposits"):
        res[d["as_of_date"]]["out"] += float(d["balance"]) * deposit_rate(d)
    for f in rows("pos_credit_lines"):
        res[f["as_of_date"]]["out"] += max(float(f["limit_amount"]) - float(f["drawn_amount"]), 0) * facility_rate(f)
    for s in rows("pos_secured_funding"):
        if not within(s["as_of_date"], s["maturity_date"]):
            continue
        if s["trade_type"] == "REPO":
            res[s["as_of_date"]]["out"] += float(s["cash_amount"]) * repo_rate(s)
        else:
            res[s["as_of_date"]]["inf"] += float(s["cash_amount"]) * reverse_repo_rate(s)
    for o in rows("pos_other_flows"):
        if o["due_date"] and not within(o["as_of_date"], o["due_date"]):
            continue
        amt = float(o["amount"])
        if o["flow_type"] in OTHER_OUT:
            res[o["as_of_date"]]["out"] += amt * OTHER_OUT[o["flow_type"]]
        else:
            res[o["as_of_date"]]["inf"] += amt * OTHER_IN[o["flow_type"]]
    for l in rows("pos_loans"):
        a = l["as_of_date"]
        if l["performing_flag"] != "Y" or l["product_type"] == "NOSTRO_OPERATIONAL":
            continue
        if l["maturity_date"] and within(a, l["maturity_date"]):
            due = float(l["outstanding_balance"])
        elif l["next_payment_date"] and within(a, l["next_payment_date"]):
            due = float(l["next_payment_amount"] or 0)
        else:
            continue
        ctype = l["counterparty_type"]
        res[a]["inf"] += due * (1.0 if ctype in FINANCIAL or ctype == "CENTRAL_BANK" else 0.5)

    for a, r in res.items():
        l1, l2a, l2b = r["l1"], r["l2a"], r["l2b"]
        adj15 = max(l2b - 15 / 85 * (l1 + l2a), l2b - 15 / 60 * l1, 0)
        adj40 = max(l2a + l2b - adj15 - 2 / 3 * l1, 0)
        r["hqla"] = l1 + l2a + l2b - adj15 - adj40
        r["net"] = r["out"] - min(r["inf"], 0.75 * r["out"])
        r["lcr"] = 100 * r["hqla"] / r["net"]
    return res


def main() -> int:
    mine = compute()
    with open(ROOT / "output" / "lcr_daily_summary.csv", newline="", encoding="utf-8") as f:
        engine = {r["as_of_date"]: r for r in csv.DictReader(f)}
    worst = 0.0
    bad = 0
    for a in sorted(engine):
        e, m = engine[a], mine[a]
        diffs = [abs(float(e["hqla"]) - m["hqla"]), abs(float(e["total_outflows"]) - m["out"]),
                 abs(float(e["total_inflows"]) - m["inf"]), abs(float(e["net_outflows"]) - m["net"])]
        worst = max(worst, *diffs)
        if max(diffs) > 1.0:
            bad += 1
            print(f"{a}  DIFFERENCE  hqla {diffs[0]:,.2f}  outflows {diffs[1]:,.2f}  inflows {diffs[2]:,.2f}  net {diffs[3]:,.2f}")
    print(f"{len(engine)} days compared: HQLA, outflows, inflows and net outflows.")
    print(f"days differing by more than 1 currency unit: {bad}; largest difference {worst:.4f}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
