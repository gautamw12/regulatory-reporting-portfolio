"""
Synthetic position data for the LCR reporting pack.

Produces one snapshot per business day for Q3 2026 (1 Jul - 30 Sep) for a
fictional bank ("Demo Bank Ltd"). Everything here is invented: counterparty
names, identifiers and balances. Identifiers use the "ZZ" prefix, which ISO 6166
reserves for private use, so nothing can be mistaken for a real security.

The generator is deterministic (fixed seed) so the pack is reproducible.

Scripted events are layered on top of day-to-day noise so that the movement
explainer has something real to explain. They are listed in EVENTS below and
written to data/reference/scripted_events.csv, which is used ONLY to check the
explainer's output in UAT - the engine never reads it.

Usage:  python src/generate_data.py
"""
from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from pathlib import Path

SEED = 20260930
START, END = date(2026, 7, 1), date(2026, 9, 30)
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "positions"
REF = ROOT / "data" / "reference"
CCY = "USD"
M = 1_000_000.0

rnd = random.Random(SEED)


# --------------------------------------------------------------------------- helpers
def business_days(start: date, end: date) -> list[date]:
    d, out = start, []
    while d <= end:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


DATES = business_days(START, END)


def next_bday(d: date) -> date:
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def split(total: float, n: int, spread: float = 0.6) -> list[float]:
    """Split a total into n uneven parts."""
    w = [1 + rnd.uniform(-spread, spread) for _ in range(n)]
    s = sum(w)
    return [total * x / s for x in w]


STEMS = ["Alder", "Birch", "Cedar", "Dunmore", "Elmhurst", "Fenwick", "Garnet", "Harrow", "Ibis",
         "Juniper", "Kestrel", "Larkspur", "Marlow", "Northgate", "Orchard", "Pembroke", "Quarry",
         "Rowan", "Sable", "Thornbury", "Umber", "Valewood", "Wren", "Yarrow", "Zephyr", "Ashby",
         "Brindle", "Calder", "Dovecote", "Everly", "Foxhall", "Glenmore", "Hawksworth", "Inglewood"]
CORP = ["Industries", "Logistics", "Foods", "Energy", "Pharma", "Retail Group", "Telecom", "Mining",
        "Motors", "Chemicals", "Holdings", "Shipping", "Utilities", "Construction", "Airlines"]
FIN = ["Insurance", "Asset Management", "Securities", "Pension Fund", "Capital Partners", "Life Assurance"]
BANKS = ["Bank", "Commercial Bank", "Savings Bank", "Trust Bank", "Merchant Bank"]
_used: set[str] = set()


def name(kind: str) -> str:
    pool = {"CORP": CORP, "FIN": FIN, "BANK": BANKS}[kind]
    for _ in range(500):
        n = f"{rnd.choice(STEMS)} {rnd.choice(pool)}"
        if n not in _used:
            _used.add(n)
            return n
    raise RuntimeError("name pool exhausted")


class Bank:
    """Mutable state of the fictional bank; snapshot() is called once per business day."""

    def __init__(self) -> None:
        self.reserve_target = 0.0
        self.cash: list[dict] = []
        self.securities: list[dict] = []
        self.deposits: list[dict] = []
        self.loans: list[dict] = []
        self.lines: list[dict] = []
        self.secured: list[dict] = []
        self.other: list[dict] = []
        self._seq: dict[str, int] = {}

    def seq(self, key: str) -> int:
        self._seq[key] = self._seq.get(key, 0) + 1
        return self._seq[key]

    @property
    def reserves(self) -> dict:
        return next(c for c in self.cash if c["balance_type"] == "CB_RESERVES")

    def cash_move(self, amount: float) -> None:
        """Settle a cash movement through the central bank account (and move treasury's target with it)."""
        self.reserves["amount"] += amount
        self.reserve_target += amount


bank = Bank()
D0 = DATES[0]


def days(n: int) -> date:
    return D0 + timedelta(days=n)


# --------------------------------------------------------------------------- cash and reserves
RESERVES_START = 2900 * M
for i, amt in enumerate([140, 110, 70], 1):
    bank.cash.append(dict(account_id=f"CASH-VAULT-{i:02d}", balance_type="COINS_BANKNOTES",
                          description=f"Vault cash - region {i}", amount=amt * M))
bank.cash.append(dict(account_id="CB-RES-01", balance_type="CB_RESERVES",
                      description="Central bank settlement account (withdrawable)", amount=RESERVES_START))
bank.reserve_target = RESERVES_START
bank.cash.append(dict(account_id="CB-RRR-01", balance_type="CB_REQUIRED_RESERVES",
                      description="Minimum reserve requirement (not withdrawable in stress)", amount=450 * M))

# --------------------------------------------------------------------------- securities
SOV = ["Kingdom of Norland", "Republic of Estmark", "Federal Republic of Westria", "Commonwealth of Suderia"]
RW_BY_RATING = {"AAA": 20, "AA+": 20, "AA": 20, "AA-": 20, "A+": 50, "A": 50, "A-": 50,
                "BBB+": 100, "BBB": 100, "BBB-": 100, "BB+": 100, "BB": 100}


def add_sec(instrument, issuer_type, issuer, rw, rating, mv, mat, enc="N", ctrl="Y", idx="N", vol=0.0012):
    n = bank.seq("SEC")
    bank.securities.append(dict(
        security_id=f"SEC-{n:04d}", isin=f"ZZ{n:010d}", security_name=issuer, issuer_type=issuer_type,
        instrument_type=instrument, issuer_risk_weight_pct=rw, credit_rating=rating, market_value=mv,
        maturity_date=mat, encumbered_flag=enc, treasury_control_flag=ctrl, main_index_flag=idx, _vol=vol))
    return bank.securities[-1]


def sec_bucket(n, instrument, issuer_type, issuer_fn, rw_fn, ratings, total, yrs, **kw):
    out = []
    for mv in split(total * M, n, 0.4):
        rating = rnd.choice(ratings) if ratings else None
        issuer = issuer_fn()
        rw = rw_fn(rating) if callable(rw_fn) else rw_fn
        mat = None if instrument == "EQUITY" else days(int(rnd.uniform(*yrs) * 365))
        label = issuer if instrument == "EQUITY" else f"{issuer} {mat.year if mat else ''}".strip()
        out.append(add_sec(instrument, issuer_type, label, rw, rating, mv, mat, **kw))
    return out


corp_rw = lambda r: RW_BY_RATING[r]
# Level 1 candidates
govt = sec_bucket(14, "GOVT_BOND", "SOVEREIGN", lambda: rnd.choice(SOV[:2]) + " Govt Bond", 0, ["AAA", "AA+"], 3300, (0.6, 9))
for s in govt[:2]:
    s["encumbered_flag"] = "Y"                      # pledged under repo - not HQLA
sec_bucket(2, "CB_BILL", "CENTRAL_BANK", lambda: "Central Bank of Norland Bill", 0, ["AAA"], 220, (0.5, 0.9))
cb_bill_short = add_sec("CB_BILL", "CENTRAL_BANK", "Central Bank of Norland Bill 2026", 0, "AAA", 80 * M, date(2026, 8, 6))
sec_bucket(2, "MDB_BOND", "MDB", lambda: "Intercontinental Development Bank", 0, ["AAA"], 250, (1, 6))
sec_bucket(2, "PSE_BOND", "PSE", lambda: "Norland Infrastructure Agency", 0, ["AA+"], 150, (1, 6))
add_sec("GOVT_BOND", "SOVEREIGN", "Republic of Estmark Govt Bond 2030 (held in ring-fenced subsidiary)", 0, "AA+",
        120 * M, date(2030, 3, 15), ctrl="N")
# Level 2A candidates
sec_bucket(2, "GOVT_BOND", "SOVEREIGN", lambda: SOV[2] + " Govt Bond", 20, ["A+", "A"], 400, (1, 8))
sec_bucket(2, "PSE_BOND", "PSE", lambda: "Westria Regional Authority", 20, ["AA"], 300, (1, 7))
sec_bucket(8, "CORPORATE_BOND", "NON_FIN_CORPORATE", lambda: name("CORP"), corp_rw, ["AA+", "AA", "AA-"], 800, (1, 7))
sec_bucket(5, "COVERED_BOND", "BANK", lambda: name("BANK") + " Covered Bond", 20, ["AAA", "AA+"], 600, (1, 6))
# Level 2B candidates
l2b_corp = sec_bucket(6, "CORPORATE_BOND", "NON_FIN_CORPORATE", lambda: name("CORP"), corp_rw,
                      ["A+", "A", "A-", "BBB+", "BBB", "BBB-"], 900, (1, 7))
sec_bucket(3, "RMBS", "SPV", lambda: f"Norland Mortgage Trust {rnd.randint(2019, 2024)}-{rnd.randint(1, 4)}", 20,
           ["AAA", "AA+", "AA"], 400, (3, 12))
equities = sec_bucket(6, "EQUITY", "NON_FIN_CORPORATE", lambda: name("CORP") + " ord. shares", None, None, 400, (0, 0),
                      idx="Y", vol=0.009)
add_sec("GOVT_BOND", "SOVEREIGN", SOV[3] + " Govt Bond 2029", 50, "BBB", 100 * M, date(2029, 6, 30))
# Not HQLA
sec_bucket(4, "CORPORATE_BOND", "BANK", lambda: name("BANK") + " Senior", corp_rw, ["AA-", "A+", "A"], 350, (1, 5))
sec_bucket(1, "CORPORATE_BOND", "OTHER_FINANCIAL", lambda: name("FIN") + " Senior", corp_rw, ["AA"], 100, (1, 5))
fi_short = add_sec("CORPORATE_BOND", "BANK", name("BANK") + " Senior 2026", 50, "A+", 150 * M, date(2026, 8, 20), vol=0.0002)
sec_bucket(1, "CORPORATE_BOND", "NON_FIN_CORPORATE", lambda: name("CORP"), corp_rw, ["BB+"], 90, (1, 5))
hy_short = add_sec("CORPORATE_BOND", "NON_FIN_CORPORATE", name("CORP") + " 2026", 100, "BB", 60 * M, date(2026, 9, 25), vol=0.0003)
sec_bucket(2, "EQUITY", "NON_FIN_CORPORATE", lambda: name("CORP") + " ord. shares (small cap)", None, None, 80, (0, 0), vol=0.012)
sec_bucket(1, "EQUITY", "BANK", lambda: name("BANK") + " ord. shares", None, None, 60, (0, 0), idx="Y", vol=0.01)
sec_bucket(1, "RMBS", "SPV", lambda: "Estmark Home Loans Trust 2021-2", 50, ["A+"], 100, (3, 10))


# --------------------------------------------------------------------------- deposits
_cust: dict[str, str] = {}


def cust_id(nm: str) -> str:
    """Deterministic customer number (Python's hash() is salted per process, so it is not used)."""
    if nm not in _cust:
        _cust[nm] = f"CUST-{10000 + len(_cust) * 37:05d}"
    return _cust[nm]


def add_dep(prefix, cust_type, cust_name, product, bal, insured="N", trans="N", rel="N", oper="N",
            mat=None, early="N", tenor=None, vol=0.0, pay_cycle=False):
    n = bank.seq(prefix)
    is_pool = prefix.endswith("-P")
    acc = f"{prefix}{n:03d}" if is_pool else f"{prefix}-{n:04d}"
    bank.deposits.append(dict(
        account_id=acc, customer_id="POOLED" if is_pool else cust_id(cust_name or acc),
        customer_name=cust_name, customer_type=cust_type, product_type=product, balance=bal,
        insured_flag=insured, transactional_flag=trans, relationship_flag=rel, operational_flag=oper,
        maturity_date=mat, early_withdrawal_flag=early, _tenor=tenor, _vol=vol, _pay=pay_cycle))
    return bank.deposits[-1]


REGIONS = ["North", "South", "East", "West", "Central", "Online"]
# Retail - stable: insured AND (transactional account OR established relationship)
for bal in split(12000 * M, 60, 0.5):
    trans = rnd.random() < 0.7
    add_dep("DEP-RET-P", "RETAIL", f"Retail {'current' if trans else 'savings'} accounts - {rnd.choice(REGIONS)}",
            "CURRENT" if trans else "SAVINGS", bal, insured="Y", trans="Y" if trans else "N",
            rel="Y" if (not trans or rnd.random() < 0.6) else "N", vol=0.0025, pay_cycle=trans)
# Retail - less stable: uninsured balances, or insured but neither transactional nor relationship
for bal in split(6000 * M, 40, 0.5):
    ins = rnd.random() < 0.35
    add_dep("DEP-RET-P", "RETAIL",
            f"Retail {'rate-chaser online savings' if ins else 'high-value balances above insurance limit'} - {rnd.choice(REGIONS)}",
            "SAVINGS", bal, insured="Y" if ins else "N", vol=0.004)
# Retail term deposits: laddered maturities, most without early-withdrawal right
for bal in split(3600 * M, 24, 0.4):
    tenor = rnd.choice([90, 180, 180, 365])
    ins = rnd.random() < 0.7
    add_dep("DEP-RET-P", "RETAIL", f"Retail fixed-term deposits {tenor}d - {rnd.choice(REGIONS)}", "TERM", bal,
            insured="Y" if ins else "N", rel="Y" if ins and rnd.random() < 0.8 else "N",
            mat=days(rnd.randint(3, tenor)), early="Y" if rnd.random() < 0.15 else "N", tenor=tenor)
# SME
for bal in split(2000 * M, 20, 0.5):
    add_dep("DEP-SME-P", "SME", f"Small business operating accounts - {rnd.choice(REGIONS)}", "CURRENT", bal,
            insured="Y", trans="Y", rel="Y", vol=0.004)
for bal in split(1500 * M, 15, 0.5):
    add_dep("DEP-SME-P", "SME", f"Small business reserve accounts (uninsured) - {rnd.choice(REGIONS)}", "SAVINGS", bal, vol=0.005)
for bal in split(600 * M, 8, 0.4):
    tenor = rnd.choice([90, 180])
    add_dep("DEP-SME-P", "SME", f"Small business term deposits {tenor}d", "TERM", bal,
            mat=days(rnd.randint(3, tenor)), tenor=tenor)


def wholesale(prefix, ctype, kind, n, total, product, oper="N", term_share=0.0, insured_n=0, vol=0.012):
    out = []
    for i, bal in enumerate(split(total * M, n, 0.6)):
        nm = name(kind) if kind else None
        is_term = rnd.random() < term_share
        tenor = rnd.choice([30, 60, 90, 180]) if is_term else None
        d = add_dep(prefix, ctype, nm, "TERM" if is_term else product, bal, oper=oper,
                    insured="Y" if i < insured_n else "N",
                    mat=days(rnd.randint(1, tenor)) if is_term else None, tenor=tenor,
                    vol=0.0 if is_term else vol)
        d["customer_id"] = cust_id(nm or d["account_id"])
        out.append(d)
    return out


corp_oper = wholesale("DEP-CORP", "NON_FIN_CORPORATE", "CORP", 25, 2600, "CURRENT", oper="Y", vol=0.008)
corp_nonop = wholesale("DEP-CORP", "NON_FIN_CORPORATE", "CORP", 32, 4700, "CURRENT", term_share=0.4)
# three small corporate accounts fully covered by deposit insurance (20% rule)
for bal in (0.24 * M, 0.21 * M, 0.18 * M):
    nm = name("CORP")
    d = add_dep("DEP-CORP", "NON_FIN_CORPORATE", nm, "CURRENT", bal, insured="Y", vol=0.004)
    d["customer_id"] = cust_id(nm)
for nm, ctype, bal in [("Norland Treasury Office", "SOVEREIGN", 310), ("Norland Social Security Fund", "PSE", 240),
                       ("Port of Estmark Authority", "PSE", 130), ("Westria Regional Authority", "PSE", 90),
                       ("Intercontinental Development Bank", "MDB", 120), ("Central Bank of Suderia", "CENTRAL_BANK", 150)]:
    d = add_dep("DEP-SOV", ctype, nm, "CURRENT", bal * M, vol=0.006)
    d["customer_id"] = cust_id(nm)
wholesale("DEP-BNK", "BANK", "BANK", 5, 900, "VOSTRO", oper="Y", vol=0.01)
bank_nonop = wholesale("DEP-BNK", "BANK", "BANK", 7, 1050, "CURRENT", term_share=0.6)
wholesale("DEP-OFI", "OTHER_FINANCIAL", "FIN", 4, 500, "CUSTODY_CASH", oper="Y", vol=0.01)
ofi_nonop = wholesale("DEP-OFI", "OTHER_FINANCIAL", "FIN", 10, 1150, "CURRENT", term_share=0.6)
for nm, bal in [("Larkspur Receivables Funding SPV", 70), ("Calder Trade Finance Conduit", 50), ("Ashby Lease Funding Ltd", 30)]:
    d = add_dep("DEP-OLE", "OTHER_LEGAL_ENTITY", nm, "CURRENT", bal * M, vol=0.01)
    d["customer_id"] = cust_id(nm)

# Named accounts used by the scripted events
ev_corp = add_dep("DEP-CORP", "NON_FIN_CORPORATE", "Hawksworth Energy", "CURRENT", 760 * M, vol=0.004)
ev_corp["customer_id"] = cust_id("Hawksworth Energy")
ev_ofi = add_dep("DEP-OFI", "OTHER_FINANCIAL", "Glenmore Life Assurance", "TERM", 800 * M,
                 mat=date(2026, 9, 10), tenor=181)
ev_ofi["customer_id"] = cust_id("Glenmore Life Assurance")
ev_bank = add_dep("DEP-BNK", "BANK", "Foxhall Merchant Bank", "CURRENT", 40 * M, vol=0.01)
ev_bank["customer_id"] = cust_id("Foxhall Merchant Bank")


# --------------------------------------------------------------------------- loans
def add_loan(prefix, ctype, cname, product, bal, mat=None, pay_day=None, pay_rate=0.0, performing="Y", tenor=None):
    n = bank.seq(prefix)
    is_pool = prefix.endswith("-P")
    bank.loans.append(dict(
        loan_id=f"{prefix}{n:03d}" if is_pool else f"{prefix}-{n:04d}", counterparty_type=ctype,
        counterparty_name=cname, product_type=product, outstanding_balance=bal, performing_flag=performing,
        maturity_date=mat, _pay_day=pay_day, _pay_rate=pay_rate, _tenor=tenor))
    return bank.loans[-1]


for bal in split(14000 * M, 20, 0.4):
    add_loan("LN-RET-P", "RETAIL", f"Residential mortgages - {rnd.choice(REGIONS)}", "MORTGAGE", bal,
             mat=days(rnd.randint(8, 28) * 365), pay_day=rnd.randint(1, 28), pay_rate=0.0062)
for bal in split(2000 * M, 10, 0.4):
    add_loan("LN-RET-P", "RETAIL", f"Personal instalment loans - {rnd.choice(REGIONS)}", "PERSONAL", bal,
             mat=days(rnd.randint(2, 5) * 365), pay_day=rnd.randint(1, 28), pay_rate=0.034)
for bal in split(1200 * M, 5, 0.3):   # revolving: no maturity, only the contractual minimum payment counts
    add_loan("LN-RET-P", "RETAIL", f"Credit cards - {rnd.choice(REGIONS)}", "CREDIT_CARD", bal,
             pay_day=rnd.randint(1, 28), pay_rate=0.03)
for bal in split(2500 * M, 30, 0.5):
    add_loan("LN-SME", "SME", name("CORP"), "TERM_LOAN", bal, mat=days(rnd.randint(120, 1500)),
             pay_day=rnd.randint(1, 28), pay_rate=0.03)
for bal in split(7600 * M, 60, 0.6):
    add_loan("LN-CORP", "NON_FIN_CORPORATE", name("CORP"), "TERM_LOAN", bal, mat=days(rnd.randint(100, 1800)),
             pay_day=rnd.randint(1, 28), pay_rate=0.012)
for bal in split(1500 * M, 30, 0.5):  # short-dated trade loans, bullet, rolling
    tenor = rnd.choice([30, 45, 60, 90])
    add_loan("LN-TRD", "NON_FIN_CORPORATE", name("CORP"), "TRADE_LOAN", bal, mat=days(rnd.randint(2, tenor)), tenor=tenor)
for bal in split(1200 * M, 15, 0.5):  # interbank placements, bullet, rolling
    tenor = rnd.choice([7, 14, 30, 30, 60])
    add_loan("LN-IBP", "BANK", name("BANK"), "INTERBANK_PLACEMENT", bal, mat=days(rnd.randint(1, tenor)), tenor=tenor)
for bal in split(500 * M, 8, 0.4):
    tenor = rnd.choice([30, 60, 90, 180])
    add_loan("LN-OFI", "OTHER_FINANCIAL", name("FIN"), "TERM_LOAN", bal, mat=days(rnd.randint(2, tenor)), tenor=tenor)
for nm, bal in [("Norland Treasury Office", 160), ("Port of Estmark Authority", 90), ("Westria Regional Authority", 50)]:
    add_loan("LN-SOV", "SOVEREIGN" if "Treasury" in nm else "PSE", nm, "TERM_LOAN", bal * M,
             mat=days(rnd.randint(400, 1500)), pay_day=15, pay_rate=0.01)
for bal in split(180 * M, 4, 0.3):    # non-performing: contractually due soon but excluded from inflows
    add_loan("LN-CORP", "NON_FIN_CORPORATE", name("CORP"), "TERM_LOAN", bal, mat=days(rnd.randint(5, 25)),
             performing="N")
for nm, bal in [("Kestrel Bank", 95), ("Pembroke Trust Bank", 70), ("Rowan Commercial Bank", 55), ("Sable Bank", 40)]:
    add_loan("NOSTRO", "BANK", nm, "NOSTRO_OPERATIONAL", bal * M)


# --------------------------------------------------------------------------- credit and liquidity facilities
def add_line(prefix, ctype, cname, ftype, limit, drawn_share, committed="Y"):
    n = bank.seq(prefix)
    is_pool = prefix.endswith("-P")
    bank.lines.append(dict(
        facility_id=f"{prefix}{n:02d}" if is_pool else f"{prefix}-{n:04d}", counterparty_type=ctype,
        counterparty_name=cname, facility_type=ftype, committed_flag=committed, limit_amount=limit,
        drawn_amount=limit * drawn_share))
    return bank.lines[-1]


for lim in split(6000 * M, 10, 0.3):
    add_line("FAC-RET-P", "RETAIL", f"Card and overdraft limits - {rnd.choice(REGIONS)}", "CREDIT", lim, rnd.uniform(0.28, 0.38))
for lim in split(1300 * M, 12, 0.4):
    add_line("FAC-SME", "SME", name("CORP"), "CREDIT", lim, rnd.uniform(0.3, 0.5))
corp_lines = [add_line("FAC-CORP", "NON_FIN_CORPORATE", name("CORP"), "CREDIT", lim, rnd.uniform(0.2, 0.5))
              for lim in split(10000 * M, 40, 0.6)]
for lim in split(900 * M, 6, 0.3):
    add_line("FAC-CORP", "NON_FIN_CORPORATE", name("CORP") + " (CP backstop)", "LIQUIDITY", lim, 0.0)
for nm, lim in [("Norland Treasury Office", 150), ("Port of Estmark Authority", 100), ("Westria Regional Authority", 50)]:
    add_line("FAC-SOV", "SOVEREIGN" if "Treasury" in nm else "PSE", nm, "CREDIT", lim * M, 0.0)
for i, lim in enumerate(split(500 * M, 5, 0.3)):
    add_line("FAC-BNK", "BANK", name("BANK"), "CREDIT" if i < 3 else "LIQUIDITY", lim, 0.0)
for lim in split(750 * M, 6, 0.3):
    add_line("FAC-OFI", "OTHER_FINANCIAL", name("FIN"), "CREDIT", lim, 0.2)
for lim in split(150 * M, 3, 0.3):
    add_line("FAC-OFI", "OTHER_FINANCIAL", name("FIN") + " (liquidity line)", "LIQUIDITY", lim, 0.0)
for nm, lim in [("Larkspur Receivables Funding SPV", 35), ("Calder Trade Finance Conduit", 25)]:
    add_line("FAC-OLE", "OTHER_LEGAL_ENTITY", nm, "LIQUIDITY", lim * M, 0.0)
for lim in split(6200 * M, 20, 0.5):  # uncommitted, unconditionally cancellable
    add_line("FAC-UNC", "NON_FIN_CORPORATE", name("CORP"), "CREDIT", lim, rnd.uniform(0.1, 0.3), committed="N")


# --------------------------------------------------------------------------- secured funding / lending
def add_sft(ttype, ctype, cname, coll, cash, mat, tenor):
    prefix = {"REPO": "REPO", "REVERSE_REPO": "RREPO", "MARGIN_LOAN": "MARGIN"}[ttype]
    n = bank.seq(prefix)
    hc = {"LEVEL_1": 1.02, "LEVEL_2A": 1.06, "LEVEL_2B_RMBS": 1.12, "LEVEL_2B_OTHER": 1.18, "NON_HQLA": 1.25}[coll]
    bank.secured.append(dict(trade_id=f"{prefix}-{n:04d}", trade_type=ttype, counterparty_type=ctype,
                             counterparty_name=cname, collateral_class=coll, cash_amount=cash,
                             collateral_market_value=cash * hc, maturity_date=mat, _tenor=tenor))


def sft_bucket(ttype, ctype, kind, coll, n, total):
    for cash in split(total * M, n, 0.3):
        tenor = rnd.choice([7, 14, 30, 60, 90])
        add_sft(ttype, ctype, name(kind), coll, cash, days(rnd.randint(1, tenor)), tenor)


sft_bucket("REPO", "BANK", "BANK", "LEVEL_1", 7, 1200)
sft_bucket("REPO", "OTHER_FINANCIAL", "FIN", "LEVEL_2A", 2, 300)
sft_bucket("REPO", "BANK", "BANK", "LEVEL_2B_OTHER", 2, 200)
sft_bucket("REPO", "BANK", "BANK", "NON_HQLA", 2, 150)
add_sft("REPO", "CENTRAL_BANK", "Central Bank of Norland", "NON_HQLA", 150 * M, days(21), 30)
add_sft("REPO", "PSE", "Norland Social Security Fund", "NON_HQLA", 100 * M, days(12), 30)
sft_bucket("REVERSE_REPO", "BANK", "BANK", "LEVEL_1", 5, 1100)
sft_bucket("REVERSE_REPO", "OTHER_FINANCIAL", "FIN", "LEVEL_2A", 2, 200)
sft_bucket("REVERSE_REPO", "OTHER_FINANCIAL", "FIN", "LEVEL_2B_OTHER", 1, 100)
sft_bucket("REVERSE_REPO", "OTHER_FINANCIAL", "FIN", "LEVEL_2B_RMBS", 1, 60)
sft_bucket("REVERSE_REPO", "OTHER_FINANCIAL", "FIN", "NON_HQLA", 2, 250)
sft_bucket("MARGIN_LOAN", "OTHER_FINANCIAL", "FIN", "NON_HQLA", 2, 150)


# --------------------------------------------------------------------------- other contractual / contingent items
def add_other(flow_type, desc, amount, due=None, vol=0.0, recur=None):
    n = bank.seq("OTH")
    bank.other.append(dict(item_id=f"OTH-{n:04d}", flow_type=flow_type, description=desc, amount=amount,
                           due_date=due, _vol=vol, _recur=recur))
    return bank.other[-1]


for desc, amt in [("Net derivative payables - interest rate netting sets", 120), ("Net derivative payables - FX netting sets", 75),
                  ("Net derivative payables - other", 25)]:
    add_other("DERIV_NET_OUTFLOW", desc, amt * M, vol=0.03)
add_other("DERIV_COLLATERAL_OUTFLOW", "Additional collateral on 3-notch downgrade (CSA triggers)", 110 * M)
add_other("DERIV_COLLATERAL_OUTFLOW", "Market valuation change - largest 30-day net collateral flow in 24 months", 70 * M)
for desc, amt in [("Net derivative receivables - interest rate netting sets", 95), ("Net derivative receivables - FX netting sets", 55)]:
    add_other("DERIV_NET_INFLOW", desc, amt * M, vol=0.03)
for desc, amt, due in [("Senior unsecured note 2026 (ZZ-MTN-014)", 250, date(2026, 9, 1)),
                       ("Senior unsecured note 2026 (ZZ-MTN-017)", 180, date(2026, 10, 15)),
                       ("Senior unsecured note 2027 (ZZ-MTN-019)", 400, date(2027, 3, 22)),
                       ("Senior unsecured note 2028 (ZZ-MTN-021)", 500, date(2028, 6, 12)),
                       ("Subordinated note 2031 (ZZ-T2-003)", 350, date(2031, 11, 30)),
                       ("Commercial paper programme - tranche A", 90, date(2026, 7, 24)),
                       ("Commercial paper programme - tranche B", 110, date(2026, 8, 19))]:
    add_other("UNSECURED_DEBT_ISSUED", desc, amt * M, due)
for desc, amt, due in [("Covered bond series 7", 300, date(2026, 10, 20)), ("Auto-loan ABS 2023-1 class A", 220, date(2027, 5, 15)),
                       ("Covered bond series 9", 500, date(2029, 2, 1))]:
    add_other("STRUCTURED_FUNDING_ISSUED", desc, amt * M, due)
add_other("OTHER_CONTRACTUAL_OUTFLOW", "Interim dividend declared, payable 14 Aug 2026", 200 * M, date(2026, 8, 14))
add_other("OTHER_CONTRACTUAL_OUTFLOW", "Operating expenses and tax payable (next 30 days)", 60 * M, None, vol=0.02)
add_other("OTHER_CONTRACTUAL_OUTFLOW", "Committed loan disbursements signed, not yet drawn", 85 * M, None, vol=0.015)
for amt in split(2400 * M, 6, 0.4):
    add_other("TRADE_FINANCE_CONTINGENT", f"Documentary letters of credit and trade guarantees - {rnd.choice(REGIONS)}", amt, vol=0.006)
for amt in split(800 * M, 4, 0.4):
    add_other("GUARANTEE_NON_TRADE", f"Financial guarantees and standby letters of credit - {rnd.choice(REGIONS)}", amt, vol=0.004)
add_other("OTHER_CONTRACTUAL_INFLOW", "Fee and commission receivables due within 30 days", 100 * M, None, vol=0.03)

# --------------------------------------------------------------------------- scripted events
EVENTS: list[dict] = []


def event(d: date, code: str, text: str, expected: str):
    EVENTS.append(dict(event_date=d.isoformat(), event_code=code, description=text, expected_explainer_signal=expected))


event(date(2026, 7, 15), "E1", "Hawksworth Energy withdraws USD 600m of non-operational deposits to fund an acquisition.",
      "HQLA down (central bank reserves); non-operational non-financial outflows down; LCR falls.")
event(date(2026, 7, 21), "E8", "A USD 150m non-HQLA bank bond held as an investment enters the 30-day window (matures 20 Aug).",
      "Inflows up (maturing securities not in HQLA).")
event(date(2026, 7, 28), "E2", "Demo Bank issues a USD 500m three-year senior note; proceeds held at the central bank.",
      "HQLA up (central bank reserves); no outflow change (maturity beyond 30 days); LCR rises.")
event(date(2026, 8, 3), "E7", "USD 250m senior note maturing 1 Sep enters the 30-day window.",
      "Unsecured debt outflows up by 250m; LCR falls.")
event(date(2026, 8, 11), "E3", "USD 800m term deposit from Glenmore Life Assurance (matures 10 Sep) enters the 30-day window.",
      "Non-operational financial outflows up by 800m at 100%; LCR falls sharply.")
event(date(2026, 8, 14), "E9", "Interim dividend of USD 200m paid.",
      "HQLA down (reserves) and other contractual outflows down by the same amount; small LCR fall.")
event(date(2026, 8, 24), "E4", "Treasury switches USD 1,000m of government bonds into corporate bonds (800m) and index equities (200m).",
      "Level 1 down, Level 2B up; 15% Level 2B cap becomes binding; cap adjustment line turns negative.")
event(date(2026, 9, 1), "E7b", "USD 250m senior note repaid at maturity.",
      "Reserves down 250m; unsecured debt outflows down 250m.")
event(date(2026, 9, 8), "E5", "Treasury sells the USD 800m of corporate bonds bought on 24 Aug; proceeds held at the central bank.",
      "Level 2B down, Level 1 up; Level 2B cap no longer binding.")
event(date(2026, 9, 10), "E3b", "Glenmore Life Assurance term deposit rolled for six months at maturity.",
      "Non-operational financial outflows down by about 800m; LCR recovers.")
event(date(2026, 9, 15), "E10", "Quarterly corporate tax date: USD 350m leaves corporate operating accounts.",
      "Reserves down; operational deposit outflows down (25%).")
event(date(2026, 9, 28), "E6", "Quarter-end: corporates draw USD 400m on committed credit facilities over two days; "
                               "USD 300m of short-term bank deposits placed with Demo Bank.",
      "Reserves net -100m; facility outflows down (10% of 400m); financial deposits up 300m at 100%; LCR falls.")


def apply_events(d: date) -> None:
    r = bank.reserves
    if d == date(2026, 7, 15):
        ev_corp["balance"] -= 600 * M
        bank.cash_move(-600 * M)
    if d == date(2026, 7, 28):
        bank.cash_move(500 * M)
        add_other("UNSECURED_DEBT_ISSUED", "Senior unsecured note 2029 (ZZ-MTN-024)", 500 * M, date(2029, 7, 28))
    if d == date(2026, 8, 14):
        bank.cash_move(-200 * M)
    if d == date(2026, 8, 24):
        sold = sorted(govt[2:], key=lambda x: x["market_value"], reverse=True)[:5]   # five largest unencumbered
        tot = sum(x["market_value"] for x in sold)
        for x in sold:
            x["market_value"] -= 1000 * M * x["market_value"] / tot
        bank._e4 = []
        for rating, mv in (("BBB+", 250), ("A-", 250), ("BBB", 150), ("A", 150)):
            nm = name("CORP")
            bank._e4.append(add_sec("CORPORATE_BOND", "NON_FIN_CORPORATE", f"{nm} 2031", RW_BY_RATING[rating], rating,
                                    mv * M, date(2031, 8, 24)))
        for s in equities[:2]:
            s["market_value"] += 100 * M
    if d == date(2026, 9, 1):
        bank.cash_move(-250 * M)
    if d == date(2026, 9, 8):
        for s in bank._e4:
            bank.cash_move(s["market_value"])
            bank.securities.remove(s)
    if d == date(2026, 9, 15):
        tot = sum(x["balance"] for x in corp_oper)
        for x in corp_oper:
            x["balance"] -= 350 * M * x["balance"] / tot
        bank.cash_move(-350 * M)
    if d in (date(2026, 9, 28), date(2026, 9, 29)):
        picks = sorted(corp_lines, key=lambda x: x["limit_amount"] - x["drawn_amount"], reverse=True)[:4]
        for x in picks:
            x["drawn_amount"] += 50 * M
        bank.cash_move(-200 * M)
    if d == date(2026, 9, 28):
        ev_bank["balance"] += 300 * M
        bank.cash_move(300 * M)


# --------------------------------------------------------------------------- daily evolution
def evolve(d: date, first: bool) -> None:
    r = bank.reserves
    if not first:
        # day-to-day noise; treasury steers the settlement balance back towards its target
        r["amount"] += rnd.gauss(0, 25) * M + 0.2 * (bank.reserve_target - r["amount"])
        for c in bank.cash:
            if c["balance_type"] == "COINS_BANKNOTES":
                c["amount"] *= 1 + rnd.gauss(0, 0.01)
        for s in bank.securities:
            s["market_value"] *= 1 + rnd.gauss(0, s["_vol"])
        salary_week = 24 <= d.day <= 28
        for x in bank.deposits:
            if x["_vol"]:
                drift = 0.0015 if (x["_pay"] and salary_week) else (-0.0004 if x["_pay"] else 0.0)
                x["balance"] *= 1 + drift + rnd.gauss(0, x["_vol"])
        for x in bank.lines:
            if x["drawn_amount"] > 0:
                x["drawn_amount"] = min(max(x["drawn_amount"] + rnd.gauss(0, 0.004) * x["limit_amount"], 0),
                                        x["limit_amount"] * 0.95)
        for x in bank.other:
            if x["_vol"]:
                x["amount"] *= 1 + rnd.gauss(0, x["_vol"])
        # occasional large wholesale flow, settled through the central bank account
        if rnd.random() < 0.25:
            acct = rnd.choice([a for a in corp_nonop + bank_nonop + ofi_nonop if a["product_type"] != "TERM"])
            base = acct.setdefault("_base", acct["balance"])
            toward_base = 1 if acct["balance"] < base else -1
            move = (toward_base if rnd.random() < 0.7 else -toward_base) * rnd.uniform(20, 90) * M
            move = max(move, -0.6 * acct["balance"])
            acct["balance"] += move
            bank.cash_move(move)

    # contractual maturities: term deposits roll in the same account
    for x in bank.deposits:
        if x["maturity_date"] and x["maturity_date"] <= d:
            if x is ev_ofi:
                x["maturity_date"], x["_tenor"] = date(2027, 3, 10), 181
            else:
                x["maturity_date"] = next_bday(d + timedelta(days=x["_tenor"]))
                x["balance"] *= rnd.uniform(0.93, 1.07)
    # bullet loans, placements and SFTs are repaid and replaced by a new trade
    for x in list(bank.loans):
        if x["_tenor"] and x["maturity_date"] <= d:
            bank.loans.remove(x)
            prefix = x["loan_id"].rsplit("-", 1)[0]
            tenor = x["_tenor"]                     # same tenor again keeps the maturity profile stable
            add_loan(prefix, x["counterparty_type"], x["counterparty_name"], x["product_type"],
                     x["outstanding_balance"] * rnd.uniform(0.9, 1.1), mat=next_bday(d + timedelta(days=tenor)), tenor=tenor)
    for x in list(bank.loans):                      # non-performing loans past due stay on the book
        if x["performing_flag"] == "N" and x["maturity_date"] <= d:
            x["maturity_date"] = d + timedelta(days=rnd.randint(5, 25))
    for x in list(bank.secured):
        if x["maturity_date"] <= d:
            bank.secured.remove(x)
            tenor = x["_tenor"]
            add_sft(x["trade_type"], x["counterparty_type"], x["counterparty_name"], x["collateral_class"],
                    x["cash_amount"] * rnd.uniform(0.92, 1.08), next_bday(d + timedelta(days=tenor)), tenor)
    for s in list(bank.securities):
        if s["maturity_date"] and s["maturity_date"] <= d:
            bank.securities.remove(s)
            if s["instrument_type"] == "CB_BILL":   # bills are rolled into a new bill
                add_sec("CB_BILL", "CENTRAL_BANK", "Central Bank of Norland Bill 2027", 0, "AAA", s["market_value"],
                        next_bday(d + timedelta(days=182)))
            else:                                   # redemption proceeds land at the central bank
                bank.cash_move(s["market_value"])
    for x in list(bank.other):
        if x["due_date"] and x["due_date"] <= d:
            bank.other.remove(x)
            if x["flow_type"] == "UNSECURED_DEBT_ISSUED" and "Commercial paper" in x["description"]:
                add_other("UNSECURED_DEBT_ISSUED", x["description"], x["amount"], next_bday(d + timedelta(days=90)))

    apply_events(d)


# --------------------------------------------------------------------------- snapshots
def next_pay(d: date, pay_day: int) -> date:
    cand = date(d.year, d.month, pay_day)
    if cand <= d:
        y, m = (d.year + 1, 1) if d.month == 12 else (d.year, d.month + 1)
        cand = date(y, m, pay_day)
    return cand


def iso(x):
    return x.isoformat() if isinstance(x, date) else ("" if x is None else x)


SCHEMAS = {
    "pos_cash_reserves": ["as_of_date", "account_id", "balance_type", "description", "currency", "amount"],
    "pos_securities": ["as_of_date", "security_id", "isin", "security_name", "issuer_type", "instrument_type",
                       "issuer_risk_weight_pct", "credit_rating", "currency", "market_value", "maturity_date",
                       "encumbered_flag", "treasury_control_flag", "main_index_flag"],
    "pos_deposits": ["as_of_date", "account_id", "customer_id", "customer_name", "customer_type", "product_type",
                     "currency", "balance", "insured_flag", "transactional_flag", "relationship_flag",
                     "operational_flag", "maturity_date", "early_withdrawal_flag"],
    "pos_loans": ["as_of_date", "loan_id", "counterparty_type", "counterparty_name", "product_type", "currency",
                  "outstanding_balance", "performing_flag", "maturity_date", "next_payment_date", "next_payment_amount"],
    "pos_credit_lines": ["as_of_date", "facility_id", "counterparty_type", "counterparty_name", "facility_type",
                         "committed_flag", "currency", "limit_amount", "drawn_amount"],
    "pos_secured_funding": ["as_of_date", "trade_id", "trade_type", "counterparty_type", "counterparty_name",
                            "collateral_class", "currency", "cash_amount", "collateral_market_value", "maturity_date"],
    "pos_other_flows": ["as_of_date", "item_id", "flow_type", "description", "currency", "amount", "due_date"],
}
rows: dict[str, list[list]] = {k: [] for k in SCHEMAS}


def snapshot(d: date) -> None:
    a = d.isoformat()
    for c in bank.cash:
        rows["pos_cash_reserves"].append([a, c["account_id"], c["balance_type"], c["description"], CCY, round(c["amount"], 2)])
    for s in bank.securities:
        rows["pos_securities"].append([a, s["security_id"], s["isin"], s["security_name"], s["issuer_type"],
                                       s["instrument_type"], iso(s["issuer_risk_weight_pct"]), iso(s["credit_rating"]), CCY,
                                       round(s["market_value"], 2), iso(s["maturity_date"]), s["encumbered_flag"],
                                       s["treasury_control_flag"], s["main_index_flag"]])
    for x in bank.deposits:
        rows["pos_deposits"].append([a, x["account_id"], x["customer_id"], x["customer_name"], x["customer_type"],
                                     x["product_type"], CCY, round(x["balance"], 2), x["insured_flag"],
                                     x["transactional_flag"], x["relationship_flag"], x["operational_flag"],
                                     iso(x["maturity_date"]), x["early_withdrawal_flag"]])
    for x in bank.loans:
        npd = next_pay(d, x["_pay_day"]) if x["_pay_day"] else None
        npa = round(x["outstanding_balance"] * x["_pay_rate"], 2) if x["_pay_day"] else ""
        rows["pos_loans"].append([a, x["loan_id"], x["counterparty_type"], x["counterparty_name"], x["product_type"], CCY,
                                  round(x["outstanding_balance"], 2), x["performing_flag"], iso(x["maturity_date"]),
                                  iso(npd), npa])
    for x in bank.lines:
        rows["pos_credit_lines"].append([a, x["facility_id"], x["counterparty_type"], x["counterparty_name"],
                                         x["facility_type"], x["committed_flag"], CCY, round(x["limit_amount"], 2),
                                         round(x["drawn_amount"], 2)])
    for x in bank.secured:
        rows["pos_secured_funding"].append([a, x["trade_id"], x["trade_type"], x["counterparty_type"], x["counterparty_name"],
                                            x["collateral_class"], CCY, round(x["cash_amount"], 2),
                                            round(x["collateral_market_value"], 2), iso(x["maturity_date"])])
    for x in bank.other:
        rows["pos_other_flows"].append([a, x["item_id"], x["flow_type"], x["description"], CCY, round(x["amount"], 2),
                                        iso(x["due_date"])])


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for i, d in enumerate(DATES):
        evolve(d, first=(i == 0))
        snapshot(d)
    for table, cols in SCHEMAS.items():
        with open(OUT / f"{table}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(cols)
            w.writerows(rows[table])
        print(f"{table:22s} {len(rows[table]):7,d} rows")
    with open(REF / "scripted_events.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(EVENTS[0].keys()))
        w.writeheader()
        w.writerows(sorted(EVENTS, key=lambda e: e["event_date"]))
    print(f"business days: {len(DATES)}  ({DATES[0]} to {DATES[-1]})")


if __name__ == "__main__":
    main()
