"""
Initial load: writes the synthetic trial balance (data/) and the baseline
metadata release v1.0 (metadata/v1.0/).

After this initial load the CSV files are the system of record. Later changes
are made as rows - see change_request/CR-001 - not by editing this script.

Everything is invented: Demo Bank, its three entities, the jurisdictions
Astoria, Borealia and Cascadia, their regulators and their forms.

Usage:  python src/seed_baseline.py
"""
from __future__ import annotations

import csv
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA, META = ROOT / "data", ROOT / "metadata" / "v1.0"
SEED = 20261231
BASE_FROM = "2026-01-01"
PERIODS = ["2026-09-30", "2026-12-31"]
rnd = random.Random(SEED)


def write(path: Path, cols: list[str], rows: list[list]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        w.writerows(rows)
    print(f"{str(path.relative_to(ROOT)):42s} {len(rows):5d} rows")


# ============================================================================= master data
ACCOUNTS = [
    # code, name, class, normal side
    ("100100", "Cash and coins", "ASSET", "DR"),
    ("101100", "Balances with central bank", "ASSET", "DR"),
    ("102100", "Placements with banks - nostro and call", "ASSET", "DR"),
    ("102200", "Placements with banks - term", "ASSET", "DR"),
    ("103100", "Government securities", "ASSET", "DR"),
    ("103200", "Other debt securities", "ASSET", "DR"),
    ("103300", "Equity investments", "ASSET", "DR"),
    ("104100", "Residential mortgage loans", "ASSET", "DR"),
    ("104200", "Other personal loans", "ASSET", "DR"),
    ("104300", "Corporate term loans", "ASSET", "DR"),
    ("104400", "Trade finance and bills", "ASSET", "DR"),
    ("104500", "Overdrafts", "ASSET", "DR"),
    ("104900", "Allowance for loan losses", "ASSET", "CR"),
    ("105100", "Derivative financial assets", "ASSET", "DR"),
    ("106100", "Property and equipment - cost", "ASSET", "DR"),
    ("106900", "Accumulated depreciation", "ASSET", "CR"),
    ("107100", "Accrued interest receivable", "ASSET", "DR"),
    ("107200", "Other assets", "ASSET", "DR"),
    ("200100", "Demand deposits", "LIABILITY", "CR"),
    ("200200", "Savings deposits", "LIABILITY", "CR"),
    ("200300", "Time deposits", "LIABILITY", "CR"),
    ("201100", "Deposits and balances of banks", "LIABILITY", "CR"),
    ("201200", "Amounts due to head office and group", "LIABILITY", "CR"),
    ("202100", "Debt securities issued", "LIABILITY", "CR"),
    ("203100", "Derivative financial liabilities", "LIABILITY", "CR"),
    ("204100", "Accrued interest payable", "LIABILITY", "CR"),
    ("204200", "Other liabilities", "LIABILITY", "CR"),
    ("204300", "Current tax payable", "LIABILITY", "CR"),
    ("300100", "Share capital / head office capital", "EQUITY", "CR"),
    ("300200", "Statutory and other reserves", "EQUITY", "CR"),
    ("300300", "Retained earnings brought forward", "EQUITY", "CR"),
    ("400100", "Interest income - loans", "INCOME", "CR"),
    ("400200", "Interest income - securities", "INCOME", "CR"),
    ("400300", "Interest income - banks", "INCOME", "CR"),
    ("410100", "Fee and commission income - lending", "INCOME", "CR"),
    ("410200", "Fee and commission income - other services", "INCOME", "CR"),
    ("420100", "Net trading income - foreign exchange", "INCOME", "CR"),
    ("420200", "Net trading income - securities and derivatives", "INCOME", "CR"),
    ("430100", "Other operating income", "INCOME", "CR"),
    ("500100", "Interest expense - deposits", "EXPENSE", "DR"),
    ("500200", "Interest expense - banks and group", "EXPENSE", "DR"),
    ("500300", "Interest expense - debt issued", "EXPENSE", "DR"),
    ("510100", "Fee and commission expense", "EXPENSE", "DR"),
    ("520100", "Staff costs", "EXPENSE", "DR"),
    ("520200", "Premises and equipment", "EXPENSE", "DR"),
    ("520300", "Other operating expenses", "EXPENSE", "DR"),
    ("530100", "Impairment charge on loans", "EXPENSE", "DR"),
    ("540100", "Income tax expense", "EXPENSE", "DR"),
]
JURISDICTIONS = [
    ("AST", "Astoria", "Astoria Supervisory Office",
     "Assets first; every line split between residents and non-residents (residency is a reporting dimension in returns such as MAS Notice 610)"),
    ("BOR", "Borealia", "Borealia Banking Commission",
     "Liabilities first; local-currency and foreign-currency columns (as in HKMA return MA(BS)1); year-to-date P&L (as in MA(BS)1C)"),
    ("CAS", "Cascadia", "Cascadia Prudential Board",
     "Single amount column; loans, securities and deposits broken down by counterparty sector (as in EU FINREP balance sheet templates)"),
]
ENTITIES = [
    ("DB-AST", "Demo Bank - Astoria Branch", "AST", "ASD", 24_000_000),
    ("DB-BOR", "Demo Bank - Borealia Branch", "BOR", "BOD", 38_000_000),
    ("DB-CAS", "Demo Bank (Cascadia) Ltd", "CAS", "CAC", 15_000_000),
]

# ============================================================================= trial balance
# account -> (% of total assets, {sector: share}, resident share, local-currency share)
S = lambda **kw: kw
BS = {
    "100100": (0.6, S(NA=1), 1.0, 0.9),
    "102100": (3.0, S(BANK=1), 0.25, 0.3),
    "102200": (5.0, S(BANK=1), 0.35, 0.3),
    "103100": (11.0, S(GOVERNMENT=1), 0.7, 0.6),
    "103200": (6.0, S(GOVERNMENT=0.1, BANK=0.35, NON_BANK_FI=0.15, CORPORATE=0.4), 0.55, 0.5),
    "103300": (0.8, S(CORPORATE=0.7, NON_BANK_FI=0.3), 0.8, 0.8),
    "104100": (22.0, S(INDIVIDUAL=1), 0.95, 0.95),
    "104200": (5.0, S(INDIVIDUAL=1), 0.95, 0.9),
    "104300": (24.0, S(CORPORATE=0.82, NON_BANK_FI=0.12, GOVERNMENT=0.06), 0.75, 0.6),
    "104400": (6.0, S(CORPORATE=1), 0.6, 0.35),
    "104500": (3.5, S(INDIVIDUAL=0.35, CORPORATE=0.65), 0.9, 0.85),
    "104900": (-1.1, S(NA=1), 1.0, 1.0),
    "105100": (1.2, S(BANK=0.7, CORPORATE=0.3), 0.5, 0.4),
    "106100": (1.6, S(NA=1), 1.0, 1.0),
    "106900": (-0.6, S(NA=1), 1.0, 1.0),
    "107100": (0.7, S(NA=1), 0.85, 0.7),
    "107200": (1.2, S(NA=1), 0.9, 0.8),
    "200100": (-21.0, S(INDIVIDUAL=0.45, CORPORATE=0.4, NON_BANK_FI=0.1, GOVERNMENT=0.05), 0.85, 0.7),
    "200200": (-17.0, S(INDIVIDUAL=0.9, CORPORATE=0.1), 0.92, 0.85),
    "200300": (-26.0, S(INDIVIDUAL=0.4, CORPORATE=0.4, NON_BANK_FI=0.15, GOVERNMENT=0.05), 0.8, 0.6),
    "201100": (-8.0, S(BANK=1), 0.3, 0.35),
    "201200": (-6.0, S(BANK=1), 0.0, 0.1),
    "202100": (-5.0, S(NA=1), 0.6, 0.5),
    "203100": (-1.1, S(BANK=0.7, CORPORATE=0.3), 0.5, 0.4),
    "204100": (-0.6, S(NA=1), 0.85, 0.7),
    "204200": (-1.5, S(NA=1), 0.9, 0.8),
    "204300": (-0.3, S(NA=1), 1.0, 1.0),
    "300100": (-7.0, S(NA=1), 1.0, 1.0),
    "300200": (-1.6, S(NA=1), 1.0, 1.0),
    "300300": (-3.9, S(NA=1), 1.0, 1.0),
}
# P&L: full-year amount as % of total assets (income negative = credit)
PL = {"400100": -2.60, "400200": -0.55, "400300": -0.25, "410100": -0.22, "410200": -0.38, "420100": -0.12,
      "420200": -0.08, "430100": -0.05, "500100": 1.25, "500200": 0.35, "500300": 0.20, "510100": 0.10,
      "520100": 0.62, "520200": 0.20, "520300": 0.28, "530100": 0.18, "540100": 0.19}
EQUITY = {"300100", "300200", "300300"}
DIVIDEND = {("DB-CAS", "2026-12-31"): 30_000}      # paid out of retained earnings in Q4: an equity movement to explain


def trial_balance() -> list[list]:
    rows: list[list] = []
    for code, _, _, _, total_assets in ENTITIES:
        tilt = {a: 1 + rnd.uniform(-0.15, 0.15) for a in list(BS) + list(PL)}
        prev: dict[str, float] = {}
        for i, period in enumerate(PERIODS):
            amounts: dict[str, float] = {}
            for acct, (pct, _, _, _) in BS.items():
                if i == 0 or acct in EQUITY:
                    base = pct / 100 * total_assets * (tilt[acct] if acct not in EQUITY else 1)
                    amounts[acct] = prev.get(acct, base) if acct in EQUITY else base
                else:
                    amounts[acct] = prev[acct] * (1.015 + rnd.uniform(-0.02, 0.02))
            if (code, period) in DIVIDEND:
                amounts["300300"] += DIVIDEND[(code, period)]          # debit to retained earnings
            ytd = 0.75 if i == 0 else 1.0
            for acct, pct in PL.items():
                amounts[acct] = pct / 100 * total_assets * tilt[acct] * ytd * (1 + (rnd.uniform(-0.02, 0.02) if i == 0 else 0))
            prev = dict(amounts)
            for acct, amt in amounts.items():
                if acct in PL:
                    rows.append([period, code, acct, "NA", "RES", "LCY", round(amt)])
                    continue
                _, sectors, res, lcy = BS[acct]
                for sector, s_share in sectors.items():
                    for r_code, r_share in (("RES", res), ("NONRES", 1 - res)):
                        for c_code, c_share in (("LCY", lcy), ("FCY", 1 - lcy)):
                            v = round(amt * s_share * r_share * c_share)
                            if v:
                                rows.append([period, code, acct, sector, r_code, c_code, v])
            # the central bank balance absorbs the difference so that debits equal credits
            plug = -sum(r[6] for r in rows if r[0] == period and r[1] == code)
            rows.append([period, code, "101100", "CENTRAL_BANK", "RES", "LCY", plug])
    return rows


# ============================================================================= report layouts
def H(code, label):
    return dict(code=code, label=label, type="HEADER", indent=0, sign=1, tag=None, maps=[], formula=[])


def D(code, label, sign, maps, indent=1):
    return dict(code=code, label=label, type="DATA", indent=indent, sign=sign, tag=None, maps=maps, formula=[])


def T(code, label, formula, indent=0, tag=None):
    return dict(code=code, label=label, type="TOTAL", indent=indent, sign=1, tag=tag, maps=[], formula=formula)


PNL_ALL = ["400000-599999"]

REPORTS = {
    # ------------------------------------------------------------------------- Astoria
    "AST-BS": dict(
        jur="AST", form="Form AS-B1", name="Statement of financial position", stmt="BS",
        note="Assets first. Columns split each line by residency of the counterparty.",
        cols=[("RES", "Residents", "RES", None, "N"), ("NONRES", "Non-residents", "NONRES", None, "N"), ("TOTAL", "Total", None, None, "Y")],
        lines=[
            H("1", "ASSETS"),
            D("1.1", "Cash and balances with central bank", 1, ["100100-101100"]),
            D("1.2", "Amounts due from banks", 1, ["102100-102200"]),
            T("1.3", "Debt securities", ["+1.3.1", "+1.3.2"], indent=1),
            D("1.3.1", "Government", 1, ["103100-103100"], indent=2),
            D("1.3.2", "Other issuers", 1, ["103200-103200"], indent=2),
            D("1.4", "Equity investments", 1, ["103300-103300"]),
            D("1.5", "Loans and advances to non-bank customers (gross)", 1, ["104100-104500"]),
            D("1.6", "Less: allowances for credit losses", 1, ["104900-104900"]),
            D("1.7", "Derivative financial assets", 1, ["105100-105100"]),
            D("1.8", "Property, plant and equipment (net)", 1, ["106100-106900"]),
            D("1.9", "Other assets", 1, ["107100-107200"]),
            T("1.T", "TOTAL ASSETS", ["+1.1", "+1.2", "+1.3", "+1.4", "+1.5", "+1.6", "+1.7", "+1.8", "+1.9"], tag="TOTAL_ASSETS"),
            H("2", "LIABILITIES"),
            T("2.1", "Deposits of non-bank customers", ["+2.1.1", "+2.1.2", "+2.1.3"], indent=1),
            D("2.1.1", "Demand deposits", -1, ["200100-200100"], indent=2),
            D("2.1.2", "Savings deposits", -1, ["200200-200200"], indent=2),
            D("2.1.3", "Fixed deposits", -1, ["200300-200300"], indent=2),
            D("2.2", "Amounts due to banks", -1, ["201100-201100"]),
            D("2.3", "Amounts due to head office and related corporations", -1, ["201200-201200"]),
            D("2.4", "Debt securities issued", -1, ["202100-202100"]),
            D("2.5", "Derivative financial liabilities", -1, ["203100-203100"]),
            D("2.6", "Other liabilities", -1, ["204100-204300"]),
            T("2.T", "TOTAL LIABILITIES", ["+2.1", "+2.2", "+2.3", "+2.4", "+2.5", "+2.6"]),
            H("3", "EQUITY"),
            D("3.1", "Head office funds / paid-up capital", -1, ["300100-300100"]),
            D("3.2", "Reserves", -1, ["300200-300200"]),
            D("3.3", "Retained earnings", -1, ["300300-300300"]),
            D("3.4", "Current year profit / (loss)", -1, PNL_ALL),
            T("3.T", "TOTAL EQUITY", ["+3.1", "+3.2", "+3.3", "+3.4"]),
            T("4.T", "TOTAL LIABILITIES AND EQUITY", ["+2.T", "+3.T"], tag="TOTAL_LIAB_EQUITY"),
        ]),
    "AST-PL": dict(
        jur="AST", form="Form AS-P1", name="Statement of profit or loss (year to date)", stmt="PL",
        note="Net presentation with sub-totals for net interest income and net fee income.",
        cols=[("TOTAL", "Year to date", None, None, "Y")],
        lines=[
            D("P1", "Interest income", -1, ["400100-400300"], indent=0),
            D("P2", "Interest expense", 1, ["500100-500300"], indent=0),
            T("P3", "Net interest income", ["+P1", "-P2"]),
            D("P4", "Fee and commission income", -1, ["410100-410200"], indent=0),
            D("P5", "Fee and commission expense", 1, ["510100-510100"], indent=0),
            T("P6", "Net fee and commission income", ["+P4", "-P5"]),
            D("P7", "Net trading income", -1, ["420100-420200"], indent=0),
            D("P8", "Other operating income", -1, ["430100-430100"], indent=0),
            T("P9", "Total operating income", ["+P3", "+P6", "+P7", "+P8"]),
            D("P10", "Staff costs", 1, ["520100-520100"], indent=0),
            D("P11", "Other operating expenses", 1, ["520200-520300"], indent=0),
            T("P12", "Total operating expenses", ["+P10", "+P11"]),
            T("P13", "Operating profit before allowances", ["+P9", "-P12"]),
            D("P14", "Allowances for credit losses", 1, ["530100-530100"], indent=0),
            T("P15", "Profit before tax", ["+P13", "-P14"]),
            D("P16", "Income tax expense", 1, ["540100-540100"], indent=0),
            T("P17", "Profit after tax", ["+P15", "-P16"], tag="NET_PROFIT"),
        ]),
    # ------------------------------------------------------------------------- Borealia
    "BOR-BS": dict(
        jur="BOR", form="Return BO-AL1", name="Return of assets and liabilities", stmt="BS",
        note="Liabilities first; capital and reserves are part of total liabilities. Columns split each line by currency.",
        cols=[("LCY", "Local currency", None, "LCY", "N"), ("FCY", "Foreign currencies", None, "FCY", "N"), ("TOTAL", "Total", None, None, "Y")],
        lines=[
            H("I", "I. LIABILITIES"),
            T("L.1", "Capital and reserves", ["+L.1.1", "+L.1.2", "+L.1.3"], indent=1),
            D("L.1.1", "Paid-up capital", -1, ["300100-300100"], indent=2),
            D("L.1.2", "Reserves and retained profits", -1, ["300200-300300"], indent=2),
            D("L.1.3", "Current profit / (loss)", -1, PNL_ALL, indent=2),
            D("L.2", "Due to banks", -1, ["201100-201100"]),
            D("L.3", "Due to group companies", -1, ["201200-201200"]),
            T("L.4", "Deposits from customers", ["+L.4.1", "+L.4.2", "+L.4.3"], indent=1),
            D("L.4.1", "Demand deposits and current accounts", -1, ["200100-200100"], indent=2),
            D("L.4.2", "Savings deposits", -1, ["200200-200200"], indent=2),
            D("L.4.3", "Time, call and notice deposits", -1, ["200300-200300"], indent=2),
            D("L.5", "Negotiable debt instruments issued", -1, ["202100-202100"]),
            D("L.6", "Other liabilities", -1, ["203100-204300"]),
            T("L.T", "TOTAL LIABILITIES", ["+L.1", "+L.2", "+L.3", "+L.4", "+L.5", "+L.6"], tag="TOTAL_LIAB_EQUITY"),
            H("II", "II. ASSETS"),
            D("A.1", "Cash", 1, ["100100-100100"]),
            D("A.2", "Due from central bank", 1, ["101100-101100"]),
            D("A.3", "Due from banks", 1, ["102100-102200"]),
            D("A.4", "Government bills and bonds", 1, ["103100-103100"]),
            D("A.5", "Other securities", 1, ["103200-103300"]),
            D("A.6", "Loans and advances to customers", 1, ["104100-104500"]),
            D("A.7", "Less: provisions", 1, ["104900-104900"]),
            D("A.8", "Fixed assets (net)", 1, ["106100-106900"]),
            D("A.9", "Other assets", 1, ["105100-105100", "107100-107200"]),
            T("A.T", "TOTAL ASSETS", ["+A.1", "+A.2", "+A.3", "+A.4", "+A.5", "+A.6", "+A.7", "+A.8", "+A.9"], tag="TOTAL_ASSETS"),
        ]),
    "BOR-PL": dict(
        jur="BOR", form="Return BO-PL1", name="Return of current year's profit and loss account", stmt="PL",
        note="Year to date from the first day of the financial year.",
        cols=[("TOTAL", "Year to date", None, None, "Y")],
        lines=[
            D("1.1", "Interest income", -1, ["400100-400300"]),
            D("1.2", "Interest expenses", 1, ["500100-500300"]),
            T("1", "Net interest income", ["+1.1", "-1.2"]),
            D("2", "Gains less losses from trading", -1, ["420100-420200"], indent=0),
            D("3.1", "Fees and commissions receivable", -1, ["410100-410200"]),
            D("3.2", "Fees and commissions payable", 1, ["510100-510100"]),
            T("3", "Net fees and commissions", ["+3.1", "-3.2"]),
            D("4", "Other income", -1, ["430100-430100"], indent=0),
            T("5", "Total income", ["+1", "+2", "+3", "+4"]),
            D("6", "Staff expenses", 1, ["520100-520100"], indent=0),
            D("7", "Premises and equipment expenses", 1, ["520200-520200"], indent=0),
            D("8", "Other expenses", 1, ["520300-520300"], indent=0),
            D("9", "Net charge for provisions", 1, ["530100-530100"], indent=0),
            T("10", "Total expenses and other charges", ["+6", "+7", "+8", "+9"]),
            T("11", "Profit / (loss) before tax", ["+5", "-10"]),
            D("12", "Net charge for tax", 1, ["540100-540100"], indent=0),
            T("13", "Profit / (loss) after tax", ["+11", "-12"], tag="NET_PROFIT"),
        ]),
    # ------------------------------------------------------------------------- Cascadia
    "CAS-BS": dict(
        jur="CAS", form="Template CA-F01", name="Balance sheet statement", stmt="BS",
        note="Single carrying-amount column. Securities, loans and deposits are broken down by counterparty sector.",
        cols=[("TOTAL", "Carrying amount", None, None, "Y")],
        lines=[
            H("A", "ASSETS"),
            D("010", "Cash, cash balances at central banks and other demand deposits", 1, ["100100-101100", "102100-102100"]),
            T("020", "Debt securities", ["+021", "+022", "+023", "+024"], indent=1),
            D("021", "General governments", 1, ["103100-103100", "103200-103200@GOVERNMENT"], indent=2),
            D("022", "Credit institutions", 1, ["103200-103200@BANK"], indent=2),
            D("023", "Other financial corporations", 1, ["103200-103200@NON_BANK_FI"], indent=2),
            D("024", "Non-financial corporations", 1, ["103200-103200@CORPORATE"], indent=2),
            D("030", "Equity instruments", 1, ["103300-103300"]),
            T("040", "Loans and advances", ["+041", "+042", "+043", "+044", "+045", "+046"], indent=1),
            D("041", "Credit institutions", 1, ["102200-102200"], indent=2),
            D("042", "Other financial corporations", 1, ["104100-104500@NON_BANK_FI"], indent=2),
            D("043", "Non-financial corporations", 1, ["104100-104500@CORPORATE"], indent=2),
            D("044", "Households", 1, ["104100-104500@INDIVIDUAL"], indent=2),
            D("045", "General governments", 1, ["104100-104500@GOVERNMENT"], indent=2),
            D("046", "(-) Accumulated impairment", 1, ["104900-104900"], indent=2),
            D("050", "Derivatives", 1, ["105100-105100"]),
            D("060", "Tangible assets", 1, ["106100-106900"]),
            D("070", "Other assets", 1, ["107100-107200"]),
            T("100", "TOTAL ASSETS", ["+010", "+020", "+030", "+040", "+050", "+060", "+070"], tag="TOTAL_ASSETS"),
            H("L", "LIABILITIES"),
            T("110", "Deposits", ["+111", "+112", "+113", "+114", "+115", "+116"], indent=1),
            D("111", "Credit institutions", -1, ["201100-201100"], indent=2),
            D("112", "Group entities", -1, ["201200-201200"], indent=2),
            D("113", "General governments", -1, ["200100-200300@GOVERNMENT"], indent=2),
            D("114", "Other financial corporations", -1, ["200100-200300@NON_BANK_FI"], indent=2),
            D("115", "Non-financial corporations", -1, ["200100-200300@CORPORATE"], indent=2),
            D("116", "Households", -1, ["200100-200300@INDIVIDUAL"], indent=2),
            D("120", "Debt securities issued", -1, ["202100-202100"]),
            D("130", "Derivatives", -1, ["203100-203100"]),
            D("140", "Other liabilities", -1, ["204100-204300"]),
            T("200", "TOTAL LIABILITIES", ["+110", "+120", "+130", "+140"]),
            H("E", "EQUITY"),
            D("210", "Capital", -1, ["300100-300100"]),
            D("220", "Other reserves", -1, ["300200-300200"]),
            D("230", "Retained earnings", -1, ["300300-300300"]),
            D("240", "Profit or loss for the year", -1, PNL_ALL),
            T("300", "TOTAL EQUITY", ["+210", "+220", "+230", "+240"]),
            T("310", "TOTAL EQUITY AND TOTAL LIABILITIES", ["+200", "+300"], tag="TOTAL_LIAB_EQUITY"),
        ]),
    "CAS-PL": dict(
        jur="CAS", form="Template CA-F02", name="Statement of profit or loss", stmt="PL",
        note="Expense rows are shown in brackets in the label and reported as positive amounts.",
        cols=[("TOTAL", "Current period", None, None, "Y")],
        lines=[
            D("010", "Interest income", -1, ["400100-400300"], indent=0),
            D("020", "(Interest expenses)", 1, ["500100-500300"], indent=0),
            D("030", "Fee and commission income", -1, ["410100-410200"], indent=0),
            D("040", "(Fee and commission expenses)", 1, ["510100-510100"], indent=0),
            D("050", "Gains or (-) losses on financial assets and liabilities held for trading, net", -1, ["420100-420200"], indent=0),
            D("060", "Other operating income", -1, ["430100-430100"], indent=0),
            T("070", "TOTAL OPERATING INCOME, NET", ["+010", "-020", "+030", "-040", "+050", "+060"]),
            T("080", "(Administrative expenses)", ["+081", "+082"]),
            D("081", "(Staff expenses)", 1, ["520100-520100"]),
            D("082", "(Other administrative expenses)", 1, ["520200-520300"]),
            D("090", "(Impairment on financial assets)", 1, ["530100-530100"], indent=0),
            T("100", "PROFIT OR (-) LOSS BEFORE TAX", ["+070", "-080", "-090"]),
            D("110", "(Tax expense)", 1, ["540100-540100"], indent=0),
            T("120", "PROFIT OR (-) LOSS FOR THE YEAR", ["+100", "-110"], tag="NET_PROFIT"),
        ]),
}

# rule_id, name, type, severity, source, [(side, report, line, column, period_offset, multiplier)]
VALIDATIONS = [
    ("V-AST-01", "Total assets equal total liabilities and equity", "INTRA_REPORT", "ERROR", "Form AS-B1 completion note 4",
     [("L", "AST-BS", "1.T", "TOTAL", 0, 1), ("R", "AST-BS", "4.T", "TOTAL", 0, 1)]),
    ("V-AST-02", "Total assets: residents plus non-residents equal total", "INTRA_REPORT", "ERROR", "Form AS-B1 completion note 5",
     [("L", "AST-BS", "1.T", "RES", 0, 1), ("L", "AST-BS", "1.T", "NONRES", 0, 1), ("R", "AST-BS", "1.T", "TOTAL", 0, 1)]),
    ("V-AST-03", "Total liabilities and equity: residents plus non-residents equal total", "INTRA_REPORT", "ERROR", "Form AS-B1 completion note 5",
     [("L", "AST-BS", "4.T", "RES", 0, 1), ("L", "AST-BS", "4.T", "NONRES", 0, 1), ("R", "AST-BS", "4.T", "TOTAL", 0, 1)]),
    ("V-AST-04", "Current year profit in the balance sheet equals profit after tax in the P&L", "CROSS_REPORT", "ERROR", "Cross-form check AS-B1 / AS-P1",
     [("L", "AST-BS", "3.4", "TOTAL", 0, 1), ("R", "AST-PL", "P17", "TOTAL", 0, 1)]),
    ("V-AST-05", "Movement in total equity equals profit for the period", "CROSS_PERIOD", "WARNING", "Internal analytical check",
     [("L", "AST-BS", "3.T", "TOTAL", 0, 1), ("L", "AST-BS", "3.T", "TOTAL", -1, -1),
      ("R", "AST-PL", "P17", "TOTAL", 0, 1), ("R", "AST-PL", "P17", "TOTAL", -1, -1)]),
    ("V-BOR-01", "Total liabilities equal total assets", "INTRA_REPORT", "ERROR", "Return BO-AL1 instruction A.3",
     [("L", "BOR-BS", "L.T", "TOTAL", 0, 1), ("R", "BOR-BS", "A.T", "TOTAL", 0, 1)]),
    ("V-BOR-02", "Total assets: local plus foreign currency equal total", "INTRA_REPORT", "ERROR", "Return BO-AL1 instruction A.4",
     [("L", "BOR-BS", "A.T", "LCY", 0, 1), ("L", "BOR-BS", "A.T", "FCY", 0, 1), ("R", "BOR-BS", "A.T", "TOTAL", 0, 1)]),
    ("V-BOR-03", "Current profit in the balance sheet equals profit after tax in the P&L return", "CROSS_REPORT", "ERROR", "Cross-return check BO-AL1 / BO-PL1",
     [("L", "BOR-BS", "L.1.3", "TOTAL", 0, 1), ("R", "BOR-PL", "13", "TOTAL", 0, 1)]),
    ("V-BOR-04", "Movement in capital and reserves equals profit for the period", "CROSS_PERIOD", "WARNING", "Internal analytical check",
     [("L", "BOR-BS", "L.1", "TOTAL", 0, 1), ("L", "BOR-BS", "L.1", "TOTAL", -1, -1),
      ("R", "BOR-PL", "13", "TOTAL", 0, 1), ("R", "BOR-PL", "13", "TOTAL", -1, -1)]),
    ("V-CAS-01", "Total assets equal total equity and total liabilities", "INTRA_REPORT", "ERROR", "CA-F01 validation v0101",
     [("L", "CAS-BS", "100", "TOTAL", 0, 1), ("R", "CAS-BS", "310", "TOTAL", 0, 1)]),
    ("V-CAS-02", "Profit for the year in the balance sheet equals the P&L statement", "CROSS_REPORT", "ERROR", "Cross-template validation v0207",
     [("L", "CAS-BS", "240", "TOTAL", 0, 1), ("R", "CAS-PL", "120", "TOTAL", 0, 1)]),
    ("V-CAS-03", "Movement in total equity equals profit for the period", "CROSS_PERIOD", "WARNING", "Internal analytical check",
     [("L", "CAS-BS", "300", "TOTAL", 0, 1), ("L", "CAS-BS", "300", "TOTAL", -1, -1),
      ("R", "CAS-PL", "120", "TOTAL", 0, 1), ("R", "CAS-PL", "120", "TOTAL", -1, -1)]),
]


def metadata() -> None:
    rep, col, line, mapping, formula = [], [], [], [], []
    for code, r in REPORTS.items():
        rep.append([code, r["jur"], r["form"], r["name"], r["stmt"], r["note"]])
        for i, (c, label, res, ccy, tot) in enumerate(r["cols"], start=1):
            col.append([code, c, i, label, res or "", ccy or "", tot])
        n = 0
        for order, ln in enumerate(r["lines"], start=1):
            line.append([code, ln["code"], order * 10, ln["label"], ln["type"], ln["indent"], ln["sign"], ln["tag"] or "", BASE_FROM, ""])
            for m in ln["maps"]:
                rng, _, sector = m.partition("@")
                a, b = rng.split("-")
                n += 1
                mapping.append([f"M-{code}-{n:03d}", code, ln["code"], a, b, sector, "", "", BASE_FROM, "", "BASELINE"])
            for comp in ln["formula"]:
                formula.append([code, ln["code"], comp[1:], 1 if comp[0] == "+" else -1, BASE_FROM, ""])
    write(META / "report.csv", ["report_code", "jurisdiction_code", "form_reference", "report_name", "statement_type", "layout_note"], rep)
    write(META / "report_column.csv", ["report_code", "column_code", "column_order", "column_label", "residency_filter", "currency_filter", "is_total"], col)
    write(META / "report_line.csv", ["report_code", "line_code", "line_order", "line_label", "line_type", "indent", "display_sign", "semantic_tag", "valid_from", "valid_to"], line)
    write(META / "line_mapping.csv", ["mapping_id", "report_code", "line_code", "account_from", "account_to", "counterparty_sector", "residency", "currency_type", "valid_from", "valid_to", "change_ref"], mapping)
    write(META / "line_formula.csv", ["report_code", "line_code", "component_line_code", "operator", "valid_from", "valid_to"], formula)
    write(META / "validation_rule.csv", ["rule_id", "rule_name", "rule_type", "severity", "tolerance", "valid_from", "valid_to", "source"],
          [[v[0], v[1], v[2], v[3], 0.5, BASE_FROM, "", v[4]] for v in VALIDATIONS])
    write(META / "validation_term.csv", ["rule_id", "side", "report_code", "line_code", "column_code", "period_offset", "multiplier"],
          [[v[0], *t] for v in VALIDATIONS for t in v[5]])


def main() -> None:
    write(DATA / "gl_account.csv", ["account_code", "account_name", "account_class", "normal_side"], [list(a) for a in ACCOUNTS])
    write(DATA / "jurisdiction.csv", ["jurisdiction_code", "jurisdiction_name", "regulator_name", "layout_model"], [list(j) for j in JURISDICTIONS])
    write(DATA / "entity.csv", ["entity_code", "entity_name", "jurisdiction_code", "reporting_currency"], [list(e[:4]) for e in ENTITIES])
    write(DATA / "trial_balance.csv", ["period_end", "entity_code", "account_code", "counterparty_sector", "residency", "currency_type", "balance"],
          trial_balance())
    metadata()


if __name__ == "__main__":
    main()
