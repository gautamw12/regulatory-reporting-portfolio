"""
UAT cases for the LCR engine.

Each case is a tiny hand-built bank: a few positions, a hand calculation, and the
values the engine must return. Amounts are small round numbers so the expected
result can be checked with a calculator. Cases run through exactly the same SQL
as the reporting pack (see src/run_uat.py).

A check is (description, SQL returning one value, expected value). Numbers are
compared to 3 decimal places; text is compared exactly; None means SQL NULL.
"""
from __future__ import annotations

from datetime import date, timedelta

T = date(2026, 3, 31)          # as-of date used by single-day cases
T1 = date(2026, 4, 1)          # next business day, used by movement cases


def d(n: int, base: date = T) -> str:
    """ISO date n calendar days after the as-of date."""
    return (base + timedelta(days=n)).isoformat()


# ----------------------------------------------------------------------------- fixture builders
def cash(id_, balance_type, amount, as_of=T):
    return ("pos_cash_reserves", dict(as_of_date=as_of.isoformat(), account_id=id_, balance_type=balance_type,
                                      description=id_, currency="USD", amount=amount))


def sec(id_, instrument, issuer, rw, rating, mv, maturity=None, enc="N", ctrl="Y", idx="N", as_of=T):
    return ("pos_securities", dict(as_of_date=as_of.isoformat(), security_id=id_, isin=None, security_name=id_,
                                   issuer_type=issuer, instrument_type=instrument, issuer_risk_weight_pct=rw,
                                   credit_rating=rating, currency="USD", market_value=mv, maturity_date=maturity,
                                   encumbered_flag=enc, treasury_control_flag=ctrl, main_index_flag=idx))


def dep(id_, ctype, balance, product="CURRENT", insured="N", trans="N", rel="N", oper="N", maturity=None,
        early="N", as_of=T):
    return ("pos_deposits", dict(as_of_date=as_of.isoformat(), account_id=id_, customer_id=id_, customer_name=id_,
                                 customer_type=ctype, product_type=product, currency="USD", balance=balance,
                                 insured_flag=insured, transactional_flag=trans, relationship_flag=rel,
                                 operational_flag=oper, maturity_date=maturity, early_withdrawal_flag=early))


def loan(id_, ctype, product, balance, performing="Y", maturity=None, next_date=None, next_amt=None, as_of=T):
    return ("pos_loans", dict(as_of_date=as_of.isoformat(), loan_id=id_, counterparty_type=ctype,
                              counterparty_name=id_, product_type=product, currency="USD",
                              outstanding_balance=balance, performing_flag=performing, maturity_date=maturity,
                              next_payment_date=next_date, next_payment_amount=next_amt))


def line(id_, ctype, ftype, limit, drawn=0, committed="Y", as_of=T):
    return ("pos_credit_lines", dict(as_of_date=as_of.isoformat(), facility_id=id_, counterparty_type=ctype,
                                     counterparty_name=id_, facility_type=ftype, committed_flag=committed,
                                     currency="USD", limit_amount=limit, drawn_amount=drawn))


def sft(id_, ttype, ctype, collateral, amount, maturity, as_of=T):
    return ("pos_secured_funding", dict(as_of_date=as_of.isoformat(), trade_id=id_, trade_type=ttype,
                                        counterparty_type=ctype, counterparty_name=id_, collateral_class=collateral,
                                        currency="USD", cash_amount=amount, collateral_market_value=amount,
                                        maturity_date=maturity))


def oth(id_, flow_type, amount, due=None, as_of=T):
    return ("pos_other_flows", dict(as_of_date=as_of.isoformat(), item_id=id_, flow_type=flow_type,
                                    description=id_, currency="USD", amount=amount, due_date=due))


# ----------------------------------------------------------------------------- check helpers
def rule(component, item):
    return f"SELECT rule_id FROM lcr_item WHERE component='{component}' AND item_id='{item}'"


def weighted(component, item):
    return f"SELECT weighted_amount FROM lcr_item WHERE component='{component}' AND item_id='{item}'"


def in_unw(component, item):
    return f"SELECT in_unweighted_flag FROM lcr_item WHERE component='{component}' AND item_id='{item}'"


def summ(col, as_of=T):
    return f"SELECT {col} FROM lcr_daily_summary WHERE as_of_date='{as_of.isoformat()}'"


def liq1(row, col, as_of=T):
    return f"SELECT {col} FROM lcr_liq1_daily WHERE as_of_date='{as_of.isoformat()}' AND row_no={row}"


def control(check_id):
    return f"SELECT status FROM lcr_dq_result WHERE check_id='{check_id}'"


def hqla_level(item):
    return f"SELECT hqla_level FROM lcr_hqla_item WHERE item_id='{item}'"


OUT, INF, HQ = "OUTFLOW", "INFLOW", "HQLA"
FUNDING = dep("FUND-1", "BANK", 100)     # a 100 outflow at 100% so the ratio is defined where the case needs it

CASES: list[dict] = []


def case(id_, area, title, reqs, positions, checks, working, params=None):
    CASES.append(dict(id=id_, area=area, title=title, reqs=reqs, positions=positions, checks=checks,
                      working=working, params=params or {}))


# ============================================================================= A. HQLA classification
case("UAT-H01", "HQLA classification", "Level 1 assets take no haircut", "BR-01, BR-03",
     [cash("COINS", "COINS_BANKNOTES", 10), cash("RES", "CB_RESERVES", 50),
      sec("SOV-0", "GOVT_BOND", "SOVEREIGN", 0, "AAA", 100), sec("MDB-0", "MDB_BOND", "MDB", 0, "AAA", 40), FUNDING],
     [("Coins rule", rule(HQ, "COINS"), "H110"), ("Reserves rule", rule(HQ, "RES"), "H120"),
      ("0% RW sovereign rule", rule(HQ, "SOV-0"), "H130"), ("0% RW MDB rule", rule(HQ, "MDB-0"), "H130"),
      ("Level 1 total", summ("level_1"), 200), ("HQLA", summ("hqla"), 200)],
     "10 + 50 + 100 + 40 = 200, all at 100%.")

case("UAT-H02", "HQLA classification", "Level 2A assets take a 15% haircut", "BR-01, BR-03",
     [cash("RES", "CB_RESERVES", 1000), sec("SOV-20", "GOVT_BOND", "SOVEREIGN", 20, "A", 100),
      sec("PSE-20", "PSE_BOND", "PSE", 20, "AA", 100), sec("CORP-AA-", "CORPORATE_BOND", "NON_FIN_CORPORATE", 20, "AA-", 100),
      sec("CB-AA+", "COVERED_BOND", "BANK", 20, "AA+", 100), FUNDING],
     [("20% RW sovereign rule", rule(HQ, "SOV-20"), "H210"), ("20% RW PSE rule", rule(HQ, "PSE-20"), "H210"),
      ("AA- corporate rule", rule(HQ, "CORP-AA-"), "H220"), ("AA+ covered bond rule", rule(HQ, "CB-AA+"), "H230"),
      ("Weighted value of one bond", weighted(HQ, "SOV-20"), 85), ("Level 2A total", summ("level_2a"), 340)],
     "4 bonds x 100 x (1 - 15%) = 340.")

case("UAT-H03", "HQLA classification", "Corporate bond rating boundary between Level 2A and Level 2B", "BR-01, BR-03",
     [cash("RES", "CB_RESERVES", 1000), sec("CORP-AA-", "CORPORATE_BOND", "NON_FIN_CORPORATE", 20, "AA-", 100),
      sec("CORP-A+", "CORPORATE_BOND", "NON_FIN_CORPORATE", 50, "A+", 100), FUNDING],
     [("AA- is Level 2A", hqla_level("CORP-AA-"), "LEVEL_2A"), ("AA- weighted", weighted(HQ, "CORP-AA-"), 85),
      ("A+ is Level 2B", hqla_level("CORP-A+"), "LEVEL_2B"), ("A+ rule", rule(HQ, "CORP-A+"), "H320"),
      ("A+ weighted", weighted(HQ, "CORP-A+"), 50)],
     "AA- is the lowest rating for Level 2A (15% haircut). One notch lower, A+, is Level 2B (50% haircut).")

case("UAT-H04", "HQLA classification", "Corporate bond rating boundary between Level 2B and not HQLA", "BR-01",
     [cash("RES", "CB_RESERVES", 1000), sec("CORP-BBB-", "CORPORATE_BOND", "NON_FIN_CORPORATE", 100, "BBB-", 100),
      sec("CORP-BB+", "CORPORATE_BOND", "NON_FIN_CORPORATE", 100, "BB+", 100), FUNDING],
     [("BBB- is Level 2B", hqla_level("CORP-BBB-"), "LEVEL_2B"), ("BBB- weighted", weighted(HQ, "CORP-BBB-"), 50),
      ("BB+ is not HQLA", hqla_level("CORP-BB+"), "NON_HQLA"), ("BB+ rule", rule(HQ, "CORP-BB+"), "H990"),
      ("BB+ weighted", weighted(HQ, "CORP-BB+"), 0)],
     "BBB- is the lowest eligible rating. BB+ falls to the default rule and contributes nothing.")

case("UAT-H05", "HQLA classification", "Securities issued by financial institutions are excluded, except covered bonds", "BR-01",
     [cash("RES", "CB_RESERVES", 1000), sec("BANK-SNR", "CORPORATE_BOND", "BANK", 20, "AA", 100),
      sec("INS-SNR", "CORPORATE_BOND", "OTHER_FINANCIAL", 20, "AA", 100),
      sec("BANK-EQ", "EQUITY", "BANK", None, None, 100, idx="Y"),
      sec("BANK-CB", "COVERED_BOND", "BANK", 20, "AA+", 100), FUNDING],
     [("Bank senior bond rule", rule(HQ, "BANK-SNR"), "H910"), ("Insurer senior bond rule", rule(HQ, "INS-SNR"), "H910"),
      ("Bank equity rule", rule(HQ, "BANK-EQ"), "H920"), ("Bank covered bond is Level 2A", hqla_level("BANK-CB"), "LEVEL_2A"),
      ("Level 2A total", summ("level_2a"), 85), ("Level 2B total", summ("level_2b"), 0)],
     "Only the covered bond counts: 100 x 85% = 85.")

case("UAT-H06", "HQLA classification", "An encumbered Level 1 bond is excluded from the stock", "BR-02",
     [sec("SOV-FREE", "GOVT_BOND", "SOVEREIGN", 0, "AAA", 100), sec("SOV-PLEDGED", "GOVT_BOND", "SOVEREIGN", 0, "AAA", 100, enc="Y"),
      FUNDING],
     [("Pledged bond rule", rule(HQ, "SOV-PLEDGED"), "H010"),
      ("Exclusion reason", "SELECT exclusion_reason FROM lcr_hqla_item WHERE item_id='SOV-PLEDGED'", "ENCUMBERED"),
      ("HQLA", summ("hqla"), 100)],
     "Two identical bonds; only the unencumbered one counts.")

case("UAT-H07", "HQLA classification", "An asset outside treasury control is excluded", "BR-02",
     [sec("SOV-OK", "GOVT_BOND", "SOVEREIGN", 0, "AAA", 100), sec("SOV-SUB", "GOVT_BOND", "SOVEREIGN", 0, "AAA", 100, ctrl="N"),
      FUNDING],
     [("Rule", rule(HQ, "SOV-SUB"), "H020"), ("HQLA", summ("hqla"), 100)],
     "The bond held where the liquidity function cannot monetise it does not count.")

case("UAT-H08", "HQLA classification", "RMBS needs AA or better and takes a 25% haircut", "BR-01, BR-03",
     [cash("RES", "CB_RESERVES", 1000), sec("RMBS-AA", "RMBS", "SPV", 20, "AA", 100), sec("RMBS-AA-", "RMBS", "SPV", 20, "AA-", 100),
      FUNDING],
     [("AA RMBS rule", rule(HQ, "RMBS-AA"), "H310"), ("AA RMBS weighted", weighted(HQ, "RMBS-AA"), 75),
      ("AA- RMBS is not HQLA", hqla_level("RMBS-AA-"), "NON_HQLA")],
     "100 x (1 - 25%) = 75. AA- is one notch too low.")

case("UAT-H09", "HQLA classification", "Equity must be in a major index", "BR-01, BR-03",
     [cash("RES", "CB_RESERVES", 1000), sec("EQ-INDEX", "EQUITY", "NON_FIN_CORPORATE", None, None, 100, idx="Y"),
      sec("EQ-SMALL", "EQUITY", "NON_FIN_CORPORATE", None, None, 100, idx="N"), FUNDING],
     [("Index equity rule", rule(HQ, "EQ-INDEX"), "H330"), ("Index equity weighted", weighted(HQ, "EQ-INDEX"), 50),
      ("Non-index equity is not HQLA", hqla_level("EQ-SMALL"), "NON_HQLA")],
     "100 x (1 - 50%) = 50 for the index constituent only.")

case("UAT-H10", "HQLA classification", "Required reserves that cannot be withdrawn are excluded", "BR-02",
     [cash("RES-FREE", "CB_RESERVES", 70), cash("RES-MIN", "CB_REQUIRED_RESERVES", 30), FUNDING],
     [("Required reserves rule", rule(HQ, "RES-MIN"), "H030"), ("HQLA", summ("hqla"), 70)],
     "Only the 70 that can be drawn down in stress counts.")

case("UAT-H11", "HQLA classification", "Missing or unrecognised rating never qualifies", "BR-01, BR-17",
     [cash("RES", "CB_RESERVES", 1000), sec("CORP-NR", "CORPORATE_BOND", "NON_FIN_CORPORATE", 100, None, 100),
      sec("CORP-XX", "CORPORATE_BOND", "NON_FIN_CORPORATE", 100, "XX", 100), FUNDING],
     [("Unrated bond is not HQLA", hqla_level("CORP-NR"), "NON_HQLA"), ("Unknown rating is not HQLA", hqla_level("CORP-XX"), "NON_HQLA"),
      ("Control DQ06 flags the unknown rating", control("DQ06"), "FAIL")],
     "A NULL or unmapped rating cannot pass a rating test, so the bond falls to the default rule.")

case("UAT-H12", "HQLA classification", "Sovereign rated BBB with a 50% risk weight is Level 2B", "BR-01, BR-03",
     [cash("RES", "CB_RESERVES", 1000), sec("SOV-BBB", "GOVT_BOND", "SOVEREIGN", 50, "BBB", 100), FUNDING],
     [("Rule", rule(HQ, "SOV-BBB"), "H340"), ("Weighted", weighted(HQ, "SOV-BBB"), 50)],
     "Not 0% or 20% risk-weighted, so not Level 1 or 2A; rated BBB+ to BBB-, so Level 2B at 50%.")

# ============================================================================= B. Caps
L2A_100 = sec("L2A", "GOVT_BOND", "SOVEREIGN", 20, "A", 100)        # 85 after haircut

case("UAT-C01", "HQLA caps", "No cap binding", "BR-04",
     [cash("L1", "CB_RESERVES", 100), sec("L2A", "GOVT_BOND", "SOVEREIGN", 20, "A", 40),
      sec("L2B", "CORPORATE_BOND", "NON_FIN_CORPORATE", 50, "A", 20), FUNDING],
     [("Level 2B cap adjustment", summ("adj_l2b_cap"), 0), ("Level 2 cap adjustment", summ("adj_l2_cap"), 0),
      ("HQLA", summ("hqla"), 144), ("15% cap flag", summ("l2b_cap_binding_flag"), "N"), ("40% cap flag", summ("l2_cap_binding_flag"), "N")],
     "L1 100, L2A 40 x 85% = 34, L2B 20 x 50% = 10. L2B limit = 15/85 x 134 = 23.6 > 10. L2 limit = 2/3 x 100 = 66.7 > 44. HQLA = 144.")

case("UAT-C02", "HQLA caps", "15% Level 2B cap binding on its own", "BR-04",
     [cash("L1", "CB_RESERVES", 100), sec("L2B", "CORPORATE_BOND", "NON_FIN_CORPORATE", 50, "A", 60), FUNDING],
     [("Level 2B before cap", summ("level_2b"), 30), ("Level 2B cap adjustment", summ("adj_l2b_cap"), 12.353),
      ("Level 2 cap adjustment", summ("adj_l2_cap"), 0), ("HQLA", summ("hqla"), 117.647),
      ("15% cap flag", summ("l2b_cap_binding_flag"), "Y"),
      ("Level 2B share of HQLA after cap (%)", "SELECT 100.0*(level_2b-adj_l2b_cap)/hqla FROM lcr_daily_summary", 15.0)],
     "L2B = 60 x 50% = 30. Limit = 15/85 x 100 = 17.647. Adjustment = 30 - 17.647 = 12.353. HQLA = 100 + 17.647 = 117.647, of which L2B is exactly 15%.")

case("UAT-C03", "HQLA caps", "40% Level 2 cap binding on its own", "BR-04",
     [cash("L1", "CB_RESERVES", 60), L2A_100, FUNDING],
     [("Level 2B cap adjustment", summ("adj_l2b_cap"), 0), ("Level 2 cap adjustment", summ("adj_l2_cap"), 45),
      ("HQLA", summ("hqla"), 100), ("40% cap flag", summ("l2_cap_binding_flag"), "Y"),
      ("Level 2 share of HQLA after cap (%)", "SELECT 100.0*(hqla-level_1)/hqla FROM lcr_daily_summary", 40.0)],
     "L2A = 85. Limit = 2/3 x 60 = 40. Adjustment = 45. HQLA = 60 + 40 = 100, of which Level 2 is exactly 40%.")

case("UAT-C04", "HQLA caps", "Both caps binding at once", "BR-04",
     [cash("L1", "CB_RESERVES", 60), L2A_100, sec("L2B", "CORPORATE_BOND", "NON_FIN_CORPORATE", 50, "A", 60), FUNDING],
     [("Level 2B cap adjustment", summ("adj_l2b_cap"), 15), ("Level 2 cap adjustment", summ("adj_l2_cap"), 60),
      ("HQLA", summ("hqla"), 100), ("15% cap flag", summ("l2b_cap_binding_flag"), "Y"), ("40% cap flag", summ("l2_cap_binding_flag"), "Y")],
     "L1 60, L2A 85, L2B 30. L2B adj = MAX(30 - 15/85 x 145 = 4.41, 30 - 15/60 x 60 = 15, 0) = 15. "
     "L2 adj = MAX(85 + 30 - 15 - 2/3 x 60, 0) = 60. HQLA = 175 - 15 - 60 = 100: L1 60, L2A 25, L2B 15.")

case("UAT-C05", "HQLA caps", "No Level 1 assets: Level 2 cannot count at all", "BR-04, BR-12",
     [L2A_100, sec("L2B", "CORPORATE_BOND", "NON_FIN_CORPORATE", 50, "A", 60), FUNDING],
     [("Level 2B cap adjustment", summ("adj_l2b_cap"), 30), ("Level 2 cap adjustment", summ("adj_l2_cap"), 85),
      ("HQLA", summ("hqla"), 0), ("LCR (%)", summ("lcr_pct"), 0), ("Breach flag", summ("breach_flag"), "Y")],
     "Level 2 may be at most 40% of the stock; with no Level 1 the stock is zero.")

case("UAT-C06", "HQLA caps", "Level 2B exactly at the 15% limit: cap not binding", "BR-04",
     [cash("L1", "CB_RESERVES", 85), sec("L2B", "CORPORATE_BOND", "NON_FIN_CORPORATE", 50, "A", 30), FUNDING],
     [("Level 2B cap adjustment", summ("adj_l2b_cap"), 0), ("HQLA", summ("hqla"), 100), ("15% cap flag", summ("l2b_cap_binding_flag"), "N")],
     "L2B = 15. Limit = 15/85 x 85 = 15. Equal to the limit means nothing is removed.")

case("UAT-C07", "HQLA caps", "Cap percentages are parameters, not code", "BR-04, BR-15",
     [cash("L1", "CB_RESERVES", 90), sec("L2B", "CORPORATE_BOND", "NON_FIN_CORPORATE", 50, "A", 60), FUNDING],
     [("Level 2B cap adjustment", summ("adj_l2b_cap"), 20), ("HQLA", summ("hqla"), 100)],
     "Run with L2B_CAP_PCT = 10. L2B = 30. Limit = 10/90 x 90 = 10. Adjustment = 20. HQLA = 100, of which L2B is 10%.",
     params={"L2B_CAP_PCT": "10"})

# ============================================================================= C. Outflows
case("UAT-O01", "Outflows - retail", "Stable versus less stable retail deposits", "BR-05",
     [dep("R-INS-TRANS", "RETAIL", 1000, insured="Y", trans="Y"), dep("R-INS-REL", "RETAIL", 1000, insured="Y", rel="Y"),
      dep("R-INS-ONLY", "RETAIL", 1000, insured="Y"), dep("R-UNINS-TRANS", "RETAIL", 1000, trans="Y")],
     [("Insured + transactional", rule(OUT, "R-INS-TRANS"), "O101"), ("Insured + relationship", rule(OUT, "R-INS-REL"), "O101"),
      ("Insured only", rule(OUT, "R-INS-ONLY"), "O102"), ("Uninsured transactional", rule(OUT, "R-UNINS-TRANS"), "O102"),
      ("Stable weighted", weighted(OUT, "R-INS-TRANS"), 50), ("Less stable weighted", weighted(OUT, "R-INS-ONLY"), 100),
      ("Total outflows", summ("total_outflows"), 300)],
     "Stable needs insurance AND (transactional OR relationship). 2 x 1,000 x 5% + 2 x 1,000 x 10% = 300.")

case("UAT-O02", "Outflows - retail", "Retail term deposit at the 30-day boundary", "BR-05, BR-10",
     [dep("T-30", "RETAIL", 1000, product="TERM", maturity=d(30)), dep("T-31", "RETAIL", 1000, product="TERM", maturity=d(31)),
      dep("T-31-EARLY", "RETAIL", 1000, product="TERM", maturity=d(31), early="Y")],
     [("Day 30 is inside", rule(OUT, "T-30"), "O102"), ("Day 31 is outside", rule(OUT, "T-31"), "O100"),
      ("Day 31 weighted", weighted(OUT, "T-31"), 0), ("Day 31 not in unweighted", in_unw(OUT, "T-31"), "N"),
      ("Day 31 with early withdrawal is inside", rule(OUT, "T-31-EARLY"), "O102"), ("Total outflows", summ("total_outflows"), 200)],
     "Maturity on day 30 runs off (uninsured: 10%). Day 31 is excluded unless the depositor can withdraw early. 2 x 100 = 200.")

case("UAT-O03", "Outflows - retail", "Small business deposits follow the retail treatment", "BR-05",
     [dep("S-STABLE", "SME", 1000, insured="Y", trans="Y"), dep("S-LESS", "SME", 1000), dep("S-TERM", "SME", 1000, product="TERM", maturity=d(90))],
     [("Stable", rule(OUT, "S-STABLE"), "O111"), ("Less stable", rule(OUT, "S-LESS"), "O112"), ("Term beyond 30 days", rule(OUT, "S-TERM"), "O110"),
      ("Total outflows", summ("total_outflows"), 150)],
     "1,000 x 5% + 1,000 x 10% + 0 = 150.")

case("UAT-O04", "Outflows - wholesale", "Operational and non-operational deposits of non-financial counterparties", "BR-06",
     [dep("C-OPER", "NON_FIN_CORPORATE", 1000, oper="Y"), dep("C-OPER-INS", "NON_FIN_CORPORATE", 1000, oper="Y", insured="Y"),
      dep("C-NONOP", "NON_FIN_CORPORATE", 1000), dep("C-NONOP-INS", "NON_FIN_CORPORATE", 1000, insured="Y"),
      dep("SOV-NONOP", "SOVEREIGN", 1000), dep("CB-NONOP", "CENTRAL_BANK", 1000)],
     [("Operational 25%", weighted(OUT, "C-OPER"), 250), ("Operational insured 5%", weighted(OUT, "C-OPER-INS"), 50),
      ("Non-operational 40%", weighted(OUT, "C-NONOP"), 400), ("Non-operational insured 20%", weighted(OUT, "C-NONOP-INS"), 200),
      ("Sovereign 40%", weighted(OUT, "SOV-NONOP"), 400), ("Central bank 40%", weighted(OUT, "CB-NONOP"), 400),
      ("Rule for insured non-operational", rule(OUT, "C-NONOP-INS"), "O131"), ("Total outflows", summ("total_outflows"), 1700)],
     "250 + 50 + 400 + 200 + 400 + 400 = 1,700.")

case("UAT-O05", "Outflows - wholesale", "Deposits from financial institutions and other legal entities", "BR-06, BR-10",
     [dep("BANK-DEMAND", "BANK", 1000), dep("INS-TERM-45", "OTHER_FINANCIAL", 1000, product="TERM", maturity=d(45)),
      dep("INS-TERM-30", "OTHER_FINANCIAL", 1000, product="TERM", maturity=d(30)),
      dep("BANK-VOSTRO", "BANK", 1000, product="VOSTRO", oper="Y"), dep("SPV", "OTHER_LEGAL_ENTITY", 1000)],
     [("Bank demand 100%", weighted(OUT, "BANK-DEMAND"), 1000), ("Insurer term day 45 excluded", rule(OUT, "INS-TERM-45"), "O120"),
      ("Insurer term day 30 at 100%", weighted(OUT, "INS-TERM-30"), 1000), ("Bank operational 25%", weighted(OUT, "BANK-VOSTRO"), 250),
      ("Other legal entity 100%", weighted(OUT, "SPV"), 1000), ("Total outflows", summ("total_outflows"), 3250)],
     "1,000 + 0 + 1,000 + 250 + 1,000 = 3,250.")

case("UAT-O06", "Outflows - facilities", "Drawdown rates on undrawn committed facilities", "BR-08",
     [line("F-RETAIL", "RETAIL", "CREDIT", 100), line("F-SME", "SME", "CREDIT", 100),
      line("F-CORP-CR", "NON_FIN_CORPORATE", "CREDIT", 160, drawn=60), line("F-CORP-LIQ", "NON_FIN_CORPORATE", "LIQUIDITY", 100),
      line("F-BANK", "BANK", "CREDIT", 100), line("F-OFI-CR", "OTHER_FINANCIAL", "CREDIT", 100),
      line("F-OFI-LIQ", "OTHER_FINANCIAL", "LIQUIDITY", 100), line("F-SPV", "OTHER_LEGAL_ENTITY", "LIQUIDITY", 100),
      line("F-UNCOMMITTED", "NON_FIN_CORPORATE", "CREDIT", 100, committed="N")],
     [("Retail 5%", weighted(OUT, "F-RETAIL"), 5), ("Small business 5%", weighted(OUT, "F-SME"), 5),
      ("Corporate credit 10% of undrawn 100", weighted(OUT, "F-CORP-CR"), 10), ("Corporate liquidity 30%", weighted(OUT, "F-CORP-LIQ"), 30),
      ("Bank 40%", weighted(OUT, "F-BANK"), 40), ("Other financial credit 40%", weighted(OUT, "F-OFI-CR"), 40),
      ("Other financial liquidity 100%", weighted(OUT, "F-OFI-LIQ"), 100), ("Other legal entity 100%", weighted(OUT, "F-SPV"), 100),
      ("Uncommitted goes to contingent row 15", "SELECT liq1_row FROM lcr_item WHERE item_id='F-UNCOMMITTED'", 15),
      ("Uncommitted 2%", weighted(OUT, "F-UNCOMMITTED"), 2), ("Total outflows", summ("total_outflows"), 332)],
     "Undrawn 100 each (the corporate credit line is 160 limit less 60 drawn). 5 + 5 + 10 + 30 + 40 + 40 + 100 + 100 + 2 = 332.")

case("UAT-O07", "Outflows - secured", "Repo run-off by collateral and counterparty", "BR-07, BR-10",
     [sft("REPO-L1", "REPO", "BANK", "LEVEL_1", 100, d(7)), sft("REPO-L2A", "REPO", "BANK", "LEVEL_2A", 100, d(7)),
      sft("REPO-RMBS", "REPO", "BANK", "LEVEL_2B_RMBS", 100, d(7)), sft("REPO-L2B", "REPO", "BANK", "LEVEL_2B_OTHER", 100, d(7)),
      sft("REPO-NON", "REPO", "BANK", "NON_HQLA", 100, d(7)), sft("REPO-NON-CB", "REPO", "CENTRAL_BANK", "NON_HQLA", 100, d(7)),
      sft("REPO-NON-PSE", "REPO", "PSE", "NON_HQLA", 100, d(7)), sft("REPO-NON-31", "REPO", "BANK", "NON_HQLA", 100, d(31))],
     [("Level 1 collateral 0%", weighted(OUT, "REPO-L1"), 0), ("Level 2A 15%", weighted(OUT, "REPO-L2A"), 15),
      ("Level 2B RMBS 25%", weighted(OUT, "REPO-RMBS"), 25), ("Other Level 2B 50%", weighted(OUT, "REPO-L2B"), 50),
      ("Non-HQLA with a bank 100%", weighted(OUT, "REPO-NON"), 100), ("Non-HQLA with the central bank 0%", weighted(OUT, "REPO-NON-CB"), 0),
      ("Non-HQLA with a domestic PSE 25%", weighted(OUT, "REPO-NON-PSE"), 25), ("Maturing day 31 excluded", rule(OUT, "REPO-NON-31"), "O200"),
      ("Total outflows", summ("total_outflows"), 215)],
     "0 + 15 + 25 + 50 + 100 + 0 + 25 + 0 = 215.")

case("UAT-O08", "Outflows - other", "Derivatives, own debt, contractual and contingent items", "BR-06, BR-08, BR-10",
     [oth("DERIV", "DERIV_NET_OUTFLOW", 100), oth("COLLATERAL", "DERIV_COLLATERAL_OUTFLOW", 100),
      oth("DEBT-10", "UNSECURED_DEBT_ISSUED", 100, d(10)), oth("DEBT-40", "UNSECURED_DEBT_ISSUED", 100, d(40)),
      oth("COVERED-20", "STRUCTURED_FUNDING_ISSUED", 100, d(20)), oth("DIVIDEND", "OTHER_CONTRACTUAL_OUTFLOW", 100, d(5)),
      oth("TRADE", "TRADE_FINANCE_CONTINGENT", 100), oth("GUARANTEE", "GUARANTEE_NON_TRADE", 100)],
     [("Derivative outflow row 11", "SELECT liq1_row FROM lcr_item WHERE item_id='DERIV'", 11),
      ("Debt maturing day 10 at 100%", weighted(OUT, "DEBT-10"), 100), ("Debt row 8", "SELECT liq1_row FROM lcr_item WHERE item_id='DEBT-10'", 8),
      ("Debt maturing day 40 excluded", rule(OUT, "DEBT-40"), "O400"), ("Covered bond row 12", "SELECT liq1_row FROM lcr_item WHERE item_id='COVERED-20'", 12),
      ("Trade finance 5%", weighted(OUT, "TRADE"), 5), ("Guarantee 10%", weighted(OUT, "GUARANTEE"), 10),
      ("Total outflows", summ("total_outflows"), 515)],
     "100 + 100 + 100 + 0 + 100 + 100 + 5 + 10 = 515.")

case("UAT-O09", "Outflows - retail", "An operational flag on a retail deposit is ignored", "BR-05, BR-06",
     [dep("R-OPER", "RETAIL", 1000, oper="Y")],
     [("Treated as less stable retail", rule(OUT, "R-OPER"), "O102"), ("Weighted", weighted(OUT, "R-OPER"), 100)],
     "Only wholesale counterparties can hold operational deposits. 1,000 x 10% = 100.")

# ============================================================================= D. Inflows
case("UAT-I01", "Inflows", "Loan inflows by counterparty", "BR-09, BR-10",
     [FUNDING, dep("FUND-2", "BANK", 900),
      loan("MORTGAGE", "RETAIL", "MORTGAGE", 1000, maturity=d(3650), next_date=d(10), next_amt=10),
      loan("CORP-BULLET", "NON_FIN_CORPORATE", "TRADE_LOAN", 200, maturity=d(20)),
      loan("INTERBANK", "BANK", "INTERBANK_PLACEMENT", 300, maturity=d(5)),
      loan("CORP-LONG", "NON_FIN_CORPORATE", "TERM_LOAN", 500, maturity=d(60), next_date=d(45), next_amt=20)],
     [("Retail instalment 50%", weighted(INF, "MORTGAGE"), 5), ("Corporate maturity 50%", weighted(INF, "CORP-BULLET"), 100),
      ("Interbank maturity 100%", weighted(INF, "INTERBANK"), 300), ("Nothing due within 30 days", rule(INF, "CORP-LONG"), "I202"),
      ("Total inflows", summ("total_inflows"), 405), ("LIQ1 row 18 unweighted", liq1(18, "unweighted_amount"), 510)],
     "Instalment 10 x 50% = 5. Bullet 200 x 50% = 100. Placement 300 x 100% = 300. Total 405. Unweighted = 10 + 200 + 300 = 510.")

case("UAT-I02", "Inflows", "Non-performing, revolving and operational balances", "BR-09",
     [FUNDING, loan("NPL", "NON_FIN_CORPORATE", "TERM_LOAN", 100, performing="N", maturity=d(10)),
      loan("CARDS", "RETAIL", "CREDIT_CARD", 1000, next_date=d(12), next_amt=30),
      loan("NOSTRO", "BANK", "NOSTRO_OPERATIONAL", 80)],
     [("Non-performing rule", rule(INF, "NPL"), "I200"), ("Non-performing weighted", weighted(INF, "NPL"), 0),
      ("Non-performing not in unweighted", in_unw(INF, "NPL"), "N"), ("Card minimum payment 50%", weighted(INF, "CARDS"), 15),
      ("Operational nostro rule", rule(INF, "NOSTRO"), "I201"), ("Total inflows", summ("total_inflows"), 15)],
     "The past-due loan and the operational nostro contribute nothing. The revolving balance counts only its minimum payment: 30 x 50% = 15.")

case("UAT-I03", "Inflows", "Reverse repo and margin loan inflows by collateral", "BR-09, BR-10",
     [dep("FUND", "BANK", 1000), sft("RR-L1", "REVERSE_REPO", "BANK", "LEVEL_1", 100, d(7)),
      sft("RR-L2A", "REVERSE_REPO", "BANK", "LEVEL_2A", 100, d(7)), sft("RR-RMBS", "REVERSE_REPO", "BANK", "LEVEL_2B_RMBS", 100, d(7)),
      sft("RR-L2B", "REVERSE_REPO", "BANK", "LEVEL_2B_OTHER", 100, d(7)), sft("MARGIN", "MARGIN_LOAN", "OTHER_FINANCIAL", "NON_HQLA", 100, d(7)),
      sft("RR-NON", "REVERSE_REPO", "BANK", "NON_HQLA", 100, d(7)), sft("RR-NON-31", "REVERSE_REPO", "BANK", "NON_HQLA", 100, d(31))],
     [("Level 1 0%", weighted(INF, "RR-L1"), 0), ("Level 2A 15%", weighted(INF, "RR-L2A"), 15), ("RMBS 25%", weighted(INF, "RR-RMBS"), 25),
      ("Other Level 2B 50%", weighted(INF, "RR-L2B"), 50), ("Margin loan 50%", weighted(INF, "MARGIN"), 50),
      ("Other collateral 100%", weighted(INF, "RR-NON"), 100), ("Day 31 excluded", rule(INF, "RR-NON-31"), "I100"),
      ("Total inflows", summ("total_inflows"), 240)],
     "0 + 15 + 25 + 50 + 50 + 100 + 0 = 240.")

case("UAT-I04", "Inflows", "A maturing security is an inflow only if it is not in the HQLA stock", "BR-09, BR-02",
     [dep("FUND", "BANK", 1000), sec("BANK-BOND-15", "CORPORATE_BOND", "BANK", 50, "A", 100, maturity=d(15)),
      sec("SOV-15", "GOVT_BOND", "SOVEREIGN", 0, "AAA", 100, maturity=d(15)),
      sec("SOV-PLEDGED-15", "GOVT_BOND", "SOVEREIGN", 0, "AAA", 100, maturity=d(15), enc="Y"),
      sec("BANK-BOND-45", "CORPORATE_BOND", "BANK", 50, "A", 100, maturity=d(45))],
     [("Non-HQLA bond maturing day 15", weighted(INF, "BANK-BOND-15"), 100),
      ("Level 1 bond creates no inflow row", "SELECT COUNT(*) FROM lcr_item WHERE component='INFLOW' AND item_id='SOV-15'", 0),
      ("Level 1 bond stays in HQLA", summ("hqla"), 100), ("Encumbered bond: no inflow", rule(INF, "SOV-PLEDGED-15"), "I300"),
      ("Non-HQLA bond maturing day 45 excluded", rule(INF, "BANK-BOND-45"), "I301"), ("Total inflows", summ("total_inflows"), 100)],
     "The government bond is counted once, in the stock. Only the bank bond maturing inside 30 days is an inflow: 100.")

case("UAT-I05", "Inflow cap", "Inflow cap binding", "BR-11, BR-12",
     [cash("L1", "CB_RESERVES", 50), FUNDING, loan("INTERBANK", "BANK", "INTERBANK_PLACEMENT", 90, maturity=d(5))],
     [("Total inflows", summ("total_inflows"), 90), ("Capped inflows", summ("capped_inflows"), 75), ("Net outflows", summ("net_outflows"), 25),
      ("Inflow cap flag", summ("inflow_cap_binding_flag"), "Y"), ("LCR (%)", summ("lcr_pct"), 200),
      ("LIQ1 row 20 shows uncapped inflows", liq1(20, "weighted_amount"), 90), ("LIQ1 row 22 shows capped net outflows", liq1(22, "weighted_amount"), 25)],
     "Outflows 100, inflows 90. Cap = 75% x 100 = 75. Net = 25. LCR = 50 / 25 = 200%. Row 22 is not row 16 less row 20.")

case("UAT-I06", "Inflow cap", "Inflows exactly at 75% of outflows: cap not binding", "BR-11",
     [cash("L1", "CB_RESERVES", 50), FUNDING, loan("INTERBANK", "BANK", "INTERBANK_PLACEMENT", 75, maturity=d(5))],
     [("Capped inflows", summ("capped_inflows"), 75), ("Net outflows", summ("net_outflows"), 25), ("Inflow cap flag", summ("inflow_cap_binding_flag"), "N")],
     "Inflows equal the limit, so nothing is cut and the flag stays N.")

case("UAT-I07", "Inflow cap", "Inflows just below the cap", "BR-11",
     [cash("L1", "CB_RESERVES", 50), FUNDING, loan("INTERBANK", "BANK", "INTERBANK_PLACEMENT", 74, maturity=d(5))],
     [("Net outflows", summ("net_outflows"), 26), ("Inflow cap flag", summ("inflow_cap_binding_flag"), "N"), ("LCR (%)", summ("lcr_pct"), 192.308)],
     "Net = 100 - 74 = 26. LCR = 50 / 26 = 192.308%.")

# ============================================================================= E. Ratio and LIQ1
MINI_BANK = [
    cash("VAULT", "COINS_BANKNOTES", 20), cash("RES", "CB_RESERVES", 180), sec("SOV", "GOVT_BOND", "SOVEREIGN", 0, "AAA", 300),
    sec("CORP-AA", "CORPORATE_BOND", "NON_FIN_CORPORATE", 20, "AA", 100), sec("CORP-BBB", "CORPORATE_BOND", "NON_FIN_CORPORATE", 100, "BBB", 60),
    dep("RET-STABLE", "RETAIL", 2000, insured="Y", trans="Y"), dep("RET-LESS", "RETAIL", 500),
    dep("RET-TERM-90", "RETAIL", 700, product="TERM", maturity=d(90)),
    dep("CORP-OPER", "NON_FIN_CORPORATE", 400, oper="Y"), dep("CORP-NONOP", "NON_FIN_CORPORATE", 300), dep("BANK-NONOP", "BANK", 80),
    line("CORP-FACILITY", "NON_FIN_CORPORATE", "CREDIT", 500),
    loan("CORP-LOAN", "NON_FIN_CORPORATE", "TRADE_LOAN", 100, maturity=d(20)), loan("INTERBANK", "BANK", "INTERBANK_PLACEMENT", 70, maturity=d(5)),
]

case("UAT-R01", "Ratio", "End-to-end hand calculation on a mini bank", "BR-01 to BR-12",
     MINI_BANK,
     [("Level 1", summ("level_1"), 500), ("Level 2A", summ("level_2a"), 85), ("Level 2B", summ("level_2b"), 30),
      ("HQLA", summ("hqla"), 615), ("Total outflows", summ("total_outflows"), 500), ("Total inflows", summ("total_inflows"), 120),
      ("Net outflows", summ("net_outflows"), 380), ("LCR (%)", summ("lcr_pct"), 161.842), ("Surplus", summ("surplus"), 235)],
     "HQLA: 20 + 180 + 300 = 500 L1; 100 x 85% = 85 L2A; 60 x 50% = 30 L2B; no cap binds; 615. "
     "Outflows: 2,000 x 5% + 500 x 10% + 0 + 400 x 25% + 300 x 40% + 80 x 100% + 500 x 10% = 500. "
     "Inflows: 100 x 50% + 70 x 100% = 120 (cap 375). Net 380. LCR = 615 / 380 = 161.842%.")

case("UAT-R02", "Ratio", "No outflows: ratio is not computed and nothing fails", "BR-12",
     [cash("L1", "CB_RESERVES", 100), dep("RET-TERM-90", "RETAIL", 700, product="TERM", maturity=d(90))],
     [("HQLA", summ("hqla"), 100), ("Net outflows", summ("net_outflows"), 0), ("LCR is NULL", summ("lcr_pct"), None),
      ("Breach flag", summ("breach_flag"), "N")],
     "A ratio with a zero denominator is undefined; the engine returns NULL instead of an error or an infinite value.")

case("UAT-R03", "Ratio", "Ratio below 100% raises the regulatory alert", "BR-12, BR-17",
     [cash("L1", "CB_RESERVES", 90), FUNDING],
     [("LCR (%)", summ("lcr_pct"), 90), ("Breach flag", summ("breach_flag"), "Y"), ("Control RG01", control("RG01"), "ALERT"),
      ("Control RG02 (internal trigger 110%)", control("RG02"), "ALERT")],
     "90 / 100 = 90%: below both the 100% minimum and the 110% internal trigger.")

case("UAT-L01", "LIQ1 template", "Template rows for the mini bank", "BR-13",
     MINI_BANK,
     [("Row 1 weighted (before caps)", liq1(1, "weighted_amount"), 615),
      ("Row 2 unweighted", liq1(2, "unweighted_amount"), 2500), ("Row 2 weighted", liq1(2, "weighted_amount"), 150),
      ("Row 3 unweighted", liq1(3, "unweighted_amount"), 2000), ("Row 4 weighted", liq1(4, "weighted_amount"), 50),
      ("Row 5 unweighted", liq1(5, "unweighted_amount"), 780), ("Row 5 weighted", liq1(5, "weighted_amount"), 300),
      ("Row 6 weighted", liq1(6, "weighted_amount"), 100), ("Row 7 weighted", liq1(7, "weighted_amount"), 200),
      ("Row 13 unweighted", liq1(13, "unweighted_amount"), 500), ("Row 13 weighted", liq1(13, "weighted_amount"), 50),
      ("Row 16 weighted", liq1(16, "weighted_amount"), 500), ("Row 18 unweighted", liq1(18, "unweighted_amount"), 170),
      ("Row 20 weighted", liq1(20, "weighted_amount"), 120), ("Row 21", liq1(21, "weighted_amount"), 615),
      ("Row 22", liq1(22, "weighted_amount"), 380), ("Row 23", liq1(23, "weighted_amount"), 161.842)],
     "Same fixture as UAT-R01. The 700 term deposit beyond 30 days is absent from row 2 and row 3 unweighted (2,000 + 500 = 2,500).")

case("UAT-L02", "LIQ1 template", "Row 23 is the average of the daily ratios, not row 21 divided by row 22", "BR-13",
     [cash("L1", "CB_RESERVES", 100), dep("FUND", "BANK", 50),
      cash("L1", "CB_RESERVES", 100, as_of=T1), dep("FUND", "BANK", 200, as_of=T1)],
     [("Day 1 LCR", summ("lcr_pct"), 200), ("Day 2 LCR", summ("lcr_pct", T1), 50),
      ("Row 21 average", "SELECT weighted_avg FROM lcr_liq1_report WHERE row_no=21", 100),
      ("Row 22 average", "SELECT weighted_avg FROM lcr_liq1_report WHERE row_no=22", 125),
      ("Row 23 average of ratios", "SELECT weighted_avg FROM lcr_liq1_report WHERE row_no=23", 125),
      ("Observations", "SELECT n_observations FROM lcr_liq1_report WHERE row_no=23", 2)],
     "Day 1: 100 / 50 = 200%. Day 2: 100 / 200 = 50%. Average of ratios = 125%. Row 21 / row 22 would give 100 / 125 = 80%, which is wrong.")

# ============================================================================= F. Movement explainer
case("UAT-M01", "Movement explainer", "Attribution is exact: numerator and denominator effects", "BR-14",
     [cash("L1", "CB_RESERVES", 200), dep("FUND", "BANK", 100),
      cash("L1", "CB_RESERVES", 180, as_of=T1), dep("FUND", "BANK", 120, as_of=T1)],
     [("LCR change (pp)", "SELECT lcr_change_pp FROM lcr_movement_summary", -50),
      ("Numerator effect (pp)", "SELECT numerator_effect_pp FROM lcr_movement_summary", -20),
      ("Denominator effect (pp)", "SELECT denominator_effect_pp FROM lcr_movement_summary", -30),
      ("Reserves line impact", "SELECT lcr_impact_pp FROM lcr_movement_line WHERE driver_line='H-L1-CB'", -20),
      ("Financial deposits line impact", "SELECT lcr_impact_pp FROM lcr_movement_line WHERE driver_line='O-NONOP-FIN'", -30),
      ("Sum of all line impacts", "SELECT SUM(lcr_impact_pp) FROM lcr_movement_line", -50), ("Control CA03", control("CA03"), "PASS")],
     "200 / 100 = 200% to 180 / 120 = 150%. Numerator: (180 - 200) / 100 = -20 pp. Denominator: 180/120 - 180/100 = -30 pp. Total -50 pp.")

case("UAT-M02", "Movement explainer", "A term deposit crossing into the 30-day window is named as the driver", "BR-14, BR-10",
     [cash("L1", "CB_RESERVES", 300), dep("FUND", "BANK", 100), dep("INSURER-TERM", "OTHER_FINANCIAL", 100, product="TERM", maturity=d(31)),
      cash("L1", "CB_RESERVES", 300, as_of=T1), dep("FUND", "BANK", 100, as_of=T1),
      dep("INSURER-TERM", "OTHER_FINANCIAL", 100, product="TERM", maturity=d(31), as_of=T1)],
     [("Day 1 LCR", summ("lcr_pct"), 300), ("Day 2 LCR", summ("lcr_pct", T1), 150),
      ("Top position", "SELECT item_id FROM lcr_movement_item WHERE impact_rank=1", "INSURER-TERM"),
      ("Reason", "SELECT reason_code FROM lcr_movement_item WHERE impact_rank=1", "ENTERED_30D_WINDOW"),
      ("Rule before", "SELECT rule_prev FROM lcr_movement_item WHERE impact_rank=1", "O120"),
      ("Rule after", "SELECT rule_curr FROM lcr_movement_item WHERE impact_rank=1", "O141"),
      ("Position impact (pp)", "SELECT lcr_impact_pp FROM lcr_movement_item WHERE impact_rank=1", -150)],
     "Nothing changed except the calendar: the deposit matures in 31 days on day 1 and 30 days on day 2, so 100 enters outflows. 300% to 150%.")

case("UAT-M03", "Movement explainer", "A cap that starts to bind appears as its own driver", "BR-14, BR-04",
     [cash("L1", "CB_RESERVES", 100), sec("L2B", "CORPORATE_BOND", "NON_FIN_CORPORATE", 50, "A", 30), dep("FUND", "BANK", 100),
      cash("L1", "CB_RESERVES", 100, as_of=T1), sec("L2B", "CORPORATE_BOND", "NON_FIN_CORPORATE", 50, "A", 60, as_of=T1),
      dep("FUND", "BANK", 100, as_of=T1)],
     [("Level 2B line change", "SELECT delta_weighted FROM lcr_movement_line WHERE driver_line='H-L2B'", 15),
      ("Cap line change", "SELECT delta_weighted FROM lcr_movement_line WHERE driver_line='H-CAP'", -12.353),
      ("HQLA change", "SELECT hqla_change FROM lcr_movement_summary", 2.647),
      ("Commentary mentions the cap", "SELECT INSTR(commentary, 'Level 2B cap (15%) became binding') > 0 FROM lcr_movement_commentary", 1)],
     "Level 2B rises from 15 to 30 after haircut, but the cap removes 12.353 of it. HQLA rises by only 2.647.")

case("UAT-M04", "Movement explainer", "Matured and new positions are labelled", "BR-14",
     [cash("L1", "CB_RESERVES", 100), dep("FUND", "BANK", 100), loan("PLACEMENT-A", "BANK", "INTERBANK_PLACEMENT", 20, maturity=d(1)),
      cash("L1", "CB_RESERVES", 100, as_of=T1), dep("FUND", "BANK", 100, as_of=T1),
      loan("PLACEMENT-B", "BANK", "INTERBANK_PLACEMENT", 30, maturity=d(15), as_of=T1)],
     [("Old placement reason", "SELECT reason_code FROM lcr_movement_item WHERE item_id='PLACEMENT-A'", "MATURED_OR_CLOSED"),
      ("New placement reason", "SELECT reason_code FROM lcr_movement_item WHERE item_id='PLACEMENT-B'", "NEW"),
      ("Net inflow line change", "SELECT delta_weighted FROM lcr_movement_line WHERE driver_line='I-LOANS-FIN'", 10)],
     "Placement A (20) repaid, placement B (30) started: inflows +10.")

case("UAT-M05", "Movement explainer", "A roll-over is shown once, at its net effect", "BR-14",
     [cash("L1", "CB_RESERVES", 100), dep("FUND", "BANK", 100), loan("PLACEMENT-1", "BANK", "INTERBANK_PLACEMENT", 20, maturity=d(1)),
      cash("L1", "CB_RESERVES", 100, as_of=T1), dep("FUND", "BANK", 100, as_of=T1),
      ("pos_loans", dict(loan("PLACEMENT-2", "BANK", "INTERBANK_PLACEMENT", 26, maturity=d(15), as_of=T1)[1], counterparty_name="PLACEMENT-1"))],
     [("Rows for this counterparty", "SELECT COUNT(*) FROM lcr_movement_item WHERE description LIKE 'PLACEMENT-1%'", 1),
      ("Reason", "SELECT reason_code FROM lcr_movement_item WHERE description LIKE 'PLACEMENT-1%'", "ROLLED_OVER"),
      ("New trade id is reported", "SELECT item_id FROM lcr_movement_item WHERE description LIKE 'PLACEMENT-1%'", "PLACEMENT-2"),
      ("Net weighted change", "SELECT delta_weighted FROM lcr_movement_item WHERE description LIKE 'PLACEMENT-1%'", 6),
      ("Line change agrees", "SELECT delta_weighted FROM lcr_movement_line WHERE driver_line='I-LOANS-FIN'", 6)],
     "A 20 placement matures and the same bank takes a new 26 placement. Without netting the analyst would see -20 and +26; "
     "the explainer shows one line: rolled over, +6.")

# ============================================================================= G. Controls
case("UAT-D01", "Controls", "Unrecognised customer type gets the conservative treatment and is reported", "BR-17",
     [cash("L1", "CB_RESERVES", 500), dep("MYSTERY", "HEDGE_FUND_X", 100, insured="Y", trans="Y")],
     [("Rule", rule(OUT, "MYSTERY"), "O190"), ("Weighted at 100%", weighted(OUT, "MYSTERY"), 100),
      ("Control DQ05 (unknown code)", control("DQ05"), "FAIL"), ("Control DQ07 (default rule used)", control("DQ07"), "FAIL")],
     "The engine never drops a position it does not understand: it assumes the worst case and tells the analyst.")

case("UAT-D02", "Controls", "Drawn amount above the limit", "BR-17",
     [cash("L1", "CB_RESERVES", 500), FUNDING, line("OVERDRAWN", "NON_FIN_CORPORATE", "CREDIT", 100, drawn=130)],
     [("Undrawn floored at zero", "SELECT unweighted_amount FROM lcr_item WHERE item_id='OVERDRAWN'", 0), ("Control DQ03", control("DQ03"), "FAIL")],
     "A negative undrawn amount would reduce outflows, so it is floored at zero and reported.")

case("UAT-D03", "Controls", "Duplicate position", "BR-17",
     [cash("L1", "CB_RESERVES", 500), dep("DUP", "BANK", 100), dep("DUP", "BANK", 100)],
     [("Control DQ01", control("DQ01"), "FAIL")],
     "The same account loaded twice would double the outflow; the control catches it.")

case("UAT-D04", "Controls", "Contractual date already passed", "BR-17, BR-10",
     [cash("L1", "CB_RESERVES", 500), dep("STALE", "OTHER_FINANCIAL", 100, product="TERM", maturity=d(-3))],
     [("Kept inside the horizon", rule(OUT, "STALE"), "O141"), ("Weighted", weighted(OUT, "STALE"), 100), ("Control DQ04", control("DQ04"), "FAIL")],
     "A deposit that should have matured three days ago is still treated as due, and the stale date is reported.")

case("UAT-D05", "Controls", "Clean data passes every data-quality and reconciliation control", "BR-16, BR-17",
     MINI_BANK + [sft("REPO-L1", "REPO", "BANK", "LEVEL_1", 50, d(7)), oth("TRADE", "TRADE_FINANCE_CONTINGENT", 100)],
     [("Controls not passed", "SELECT COUNT(*) FROM lcr_dq_result WHERE check_type IN ('DATA_QUALITY','RECONCILIATION','CALCULATION') AND status <> 'PASS'", 0),
      ("Every position has a rule", "SELECT COUNT(*) FROM lcr_item WHERE rule_id IS NULL", 0),
      ("Positions in audit trail", "SELECT COUNT(*) FROM lcr_item WHERE component <> 'INFLOW' OR source <> 'SECURITY'", 16),
      ("Control RC01 (row counts)", control("RC01"), "PASS"), ("Control RC02 (amounts)", control("RC02"), "PASS"),
      ("Control RC03 (all seven sources present)", control("RC03"), "PASS")],
     "The mini bank plus one repo and one trade-finance item, so all seven source tables are populated. "
     "16 source rows in, 16 rows in the audit trail, each with the rule applied.")

case("UAT-D06", "Controls", "A missing source snapshot is reported", "BR-17",
     MINI_BANK,
     [("Control RC03", control("RC03"), "FAIL"), ("Ratio is still produced for review", summ("lcr_pct"), 161.842)],
     "The mini bank has no secured-funding or other-flow rows. In production an empty source table for a reporting "
     "date means a feed did not arrive, so the completeness control must fail.")
