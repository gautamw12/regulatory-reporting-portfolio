"""
Build the Excel reporting pack from the engine database.

  output/lcr.db  ->  output/LCR_Reporting_Pack.xlsx

Design:
  * d_* sheets hold engine extracts (values).
  * Report sheets are formulas over those extracts, so the pack recalculates:
    pick another date on the Movement sheet and the explainer, the HQLA cap
    workings and the cash-flow breakdown all follow.
  * Totals that the template defines arithmetically (LIQ1 sub-totals, the cap
    formulas, net outflows, the ratio) are recomputed in Excel and compared with
    the engine, so the workbook is also an independent check of the SQL.

Colour convention: blue = engine extract or input, black = formula on the same
sheet, green = formula pulling from another sheet, yellow fill = cell to change.

Usage:  python src/build_excel.py      (run src/run_lcr.py and src/run_uat.py first)
"""
from __future__ import annotations

import csv
import sqlite3
from datetime import date, datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "output" / "lcr.db"
OUT = ROOT / "output" / "LCR_Reporting_Pack.xlsx"
BANK = "Demo Bank Ltd (fictional entity - all data synthetic)"
DEFAULT_DATE = date(2026, 8, 24)        # the day the Level 2B cap starts to bind
MLN = 1_000_000.0

# ----------------------------------------------------------------------------- styling
FONT = "Arial"
NAVY, LIGHT, NA_GREY, RULE = "1F2A44", "F3F4F6", "D9D9D9", "BFBFBF"
BLUE, GREEN, BLACK, MUTED = "0000FF", "008000", "000000", "595959"
AMT = '#,##0;(#,##0);"-"'
AMT1 = '#,##0.0;(#,##0.0);"-"'
PCT = "0.0%"
PP = '+0.0;-0.0;0.0'
DATE_FMT = "dd mmm yyyy"
thin = Side(style="thin", color=RULE)
BOX = Border(left=thin, right=thin, top=thin, bottom=thin)


def f(color=BLACK, bold=False, size=10, italic=False):
    return Font(name=FONT, size=size, bold=bold, italic=italic, color=color)


def fill(hex_):
    return PatternFill("solid", start_color=hex_, end_color=hex_)


def put(ws, ref, value, color=BLACK, bold=False, fmt=None, align=None, bg=None, border=False, size=10,
        italic=False, wrap=False):
    c = ws[ref]
    c.value = value
    c.font = f(color, bold, size, italic)
    if fmt:
        c.number_format = fmt
    if align or wrap:
        c.alignment = Alignment(horizontal=align, vertical="top" if wrap else "center", wrap_text=wrap)
    if bg:
        c.fill = fill(bg)
    if border:
        c.border = BOX
    return c


def header(ws, row, labels, col=1, height=30):
    for i, text in enumerate(labels):
        c = ws.cell(row=row, column=col + i, value=text)
        c.font = Font(name=FONT, size=10, bold=True, color="FFFFFF")
        c.fill = fill(NAVY)
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = BOX
    ws.row_dimensions[row].height = height


def title(ws, text, sub=None, col="A"):
    put(ws, f"{col}1", text, bold=True, size=14, color=NAVY)
    if sub:
        put(ws, f"{col}2", sub, color=MUTED)
    ws.sheet_view.showGridLines = False


def widths(ws, spec: dict):
    for col, w in spec.items():
        ws.column_dimensions[col].width = w


def q(conn, sql, params=()):
    return conn.execute(sql, params).fetchall()


def to_date(s: str) -> date:
    return datetime.strptime(s, "%Y-%m-%d").date()


# ----------------------------------------------------------------------------- data sheets
def sheet_data(wb, name, cols, rows, formats=None):
    ws = wb.create_sheet(name)
    ws.sheet_properties.tabColor = "A6A6A6"
    header(ws, 1, cols, height=18)
    for r, row in enumerate(rows, start=2):
        for c, v in enumerate(row, start=1):
            cell = ws.cell(row=r, column=c, value=v)
            cell.font = f(BLUE)
            if formats and formats.get(c):
                cell.number_format = formats[c]
    ws.freeze_panes = "A2"
    for i in range(1, len(cols) + 1):
        ws.column_dimensions[get_column_letter(i)].width = 16
    return ws, len(rows) + 1


def build() -> None:
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    wb = Workbook()
    cover = wb.active
    cover.title = "Cover"
    for name in ["LIQ1", "Daily LCR", "Movement", "Movement log", "HQLA", "Cash flows", "Rules", "Controls"]:
        wb.create_sheet(name).sheet_properties.tabColor = NAVY
    cover.sheet_properties.tabColor = NAVY

    par = {r["param_name"]: r["param_value"] for r in q(conn, "SELECT * FROM run_parameter")}
    p_start, p_end = to_date(par["PERIOD_START"]), to_date(par["PERIOD_END"])
    daily = q(conn, "SELECT * FROM lcr_daily_summary ORDER BY as_of_date")
    n_days = len(daily)

    # ---- d_liq1
    liq = q(conn, "SELECT * FROM lcr_liq1_report ORDER BY row_no")
    _, liq_last = sheet_data(
        wb, "d_liq1", ["row_no", "unweighted_avg_usd_m", "weighted_avg_usd_m", "n_observations"],
        [[r["row_no"],
          None if r["unweighted_avg"] is None else r["unweighted_avg"] / MLN,
          r["weighted_avg"] / 100 if r["row_no"] == 23 else r["weighted_avg"] / MLN,
          r["n_observations"]] for r in liq],
        {2: AMT1, 3: AMT1})

    # ---- d_mov_line
    ml = q(conn, "SELECT * FROM lcr_movement_line ORDER BY as_of_date, driver_line")
    _, ml_last = sheet_data(
        wb, "d_mov_line", ["as_of_date", "prev_date", "driver_line", "weighted_prev_usd_m", "weighted_curr_usd_m",
                           "delta_usd_m", "lcr_impact_pp"],
        [[to_date(r["as_of_date"]), to_date(r["prev_date"]), r["driver_line"], r["weighted_prev"] / MLN,
          r["weighted_curr"] / MLN, r["delta_weighted"] / MLN, r["lcr_impact_pp"]] for r in ml],
        {1: DATE_FMT, 2: DATE_FMT, 4: AMT1, 5: AMT1, 6: AMT1, 7: PP})

    # ---- d_mov_item (top 10 positions per day)
    mi = q(conn, "SELECT * FROM lcr_movement_item WHERE impact_rank <= 10 ORDER BY as_of_date, impact_rank")
    _, mi_last = sheet_data(
        wb, "d_mov_item", ["key", "as_of_date", "rank", "component", "item_id", "description", "reason_code",
                           "rule_prev", "rule_curr", "delta_weighted_usd_m", "lcr_impact_pp"],
        [[f"{r['as_of_date']}|{r['impact_rank']}", to_date(r["as_of_date"]), r["impact_rank"], r["component"],
          r["item_id"], r["description"], r["reason_code"], r["rule_prev"] or "-", r["rule_curr"] or "-",
          r["delta_weighted"] / MLN, r["lcr_impact_pp"]] for r in mi],
        {2: DATE_FMT, 10: AMT1, 11: PP})

    # ---- d_rule_day
    rd = q(conn, """SELECT as_of_date, rule_id,
                           SUM(CASE WHEN in_unweighted_flag = 'Y' THEN unweighted_amount ELSE 0 END) AS in_scope,
                           SUM(CASE WHEN in_unweighted_flag = 'N' THEN unweighted_amount ELSE 0 END) AS excluded,
                           SUM(weighted_amount) AS weighted
                    FROM lcr_item GROUP BY as_of_date, rule_id ORDER BY as_of_date, rule_id""")
    _, rd_last = sheet_data(
        wb, "d_rule_day", ["as_of_date", "rule_id", "balance_in_scope_usd_m", "balance_excluded_usd_m", "weighted_usd_m"],
        [[to_date(r["as_of_date"]), r["rule_id"], r["in_scope"] / MLN, r["excluded"] / MLN, r["weighted"] / MLN] for r in rd],
        {1: DATE_FMT, 3: AMT1, 4: AMT1, 5: AMT1})

    # ============================================================================= Daily LCR
    ws = wb["Daily LCR"]
    title(ws, "Daily Liquidity Coverage Ratio", f"{BANK}  |  USD millions  |  {p_start:%d %b %Y} to {p_end:%d %b %Y}")
    put(ws, "B4", "Parameters", bold=True)
    put(ws, "B5", "Inflow cap (% of outflows)"); put(ws, "C5", float(par["INFLOW_CAP_PCT"]) / 100, BLUE, fmt="0%")
    put(ws, "D5", "Basel LCR40.1 and LCR40.77", MUTED, italic=True)
    put(ws, "B6", "Regulatory minimum LCR"); put(ws, "C6", float(par["MIN_LCR_PCT"]) / 100, BLUE, fmt="0%")
    put(ws, "D6", "Basel LCR20", MUTED, italic=True)
    put(ws, "B7", "Internal early-warning trigger"); put(ws, "C7", float(par["INTERNAL_TRIGGER_PCT"]) / 100, BLUE, fmt="0%")
    put(ws, "D7", "Illustrative risk-appetite level, not a Basel number", MUTED, italic=True)

    H0, R0 = 13, 14                      # header row, first data row
    R1 = R0 + n_days - 1
    cols = ["Date", "Level 1", "Level 2A\n(after haircut)", "Level 2B\n(after haircut)", "Level 2B cap\nadjustment",
            "Level 2 cap\nadjustment", "HQLA\n(after caps)", "Total\noutflows", "Total\ninflows", "Inflow cap\nlimit",
            "Inflows\nafter cap", "Net cash\noutflows", "LCR", "Surplus over\nnet outflows", "Level 2B cap\nbinding",
            "Level 2 cap\nbinding", "Inflow cap\nbinding", "Below internal\ntrigger", "LCR per\nengine", "Excel less\nengine",
            "Regulatory\nminimum", "Internal\ntrigger"]
    header(ws, H0, cols, height=42)
    for i, d in enumerate(daily):
        r = R0 + i
        put(ws, f"A{r}", to_date(d["as_of_date"]), BLUE, fmt=DATE_FMT)
        for col, key in zip("BCDEF", ["level_1", "level_2a", "level_2b", "adj_l2b_cap", "adj_l2_cap"]):
            put(ws, f"{col}{r}", d[key] / MLN, BLUE, fmt=AMT)
        put(ws, f"G{r}", f"=B{r}+C{r}+D{r}-E{r}-F{r}", fmt=AMT, bold=True)
        put(ws, f"H{r}", d["total_outflows"] / MLN, BLUE, fmt=AMT)
        put(ws, f"I{r}", d["total_inflows"] / MLN, BLUE, fmt=AMT)
        put(ws, f"J{r}", f"=$C$5*H{r}", fmt=AMT)
        put(ws, f"K{r}", f"=MIN(I{r},J{r})", fmt=AMT)
        put(ws, f"L{r}", f"=H{r}-K{r}", fmt=AMT, bold=True)
        put(ws, f"M{r}", f"=IF(L{r}>0,G{r}/L{r},\"\")", fmt=PCT, bold=True)
        put(ws, f"N{r}", f"=G{r}-L{r}", fmt=AMT)
        put(ws, f"O{r}", f"=IF(E{r}>0.00001,\"Y\",\"N\")", align="center")
        put(ws, f"P{r}", f"=IF(F{r}>0.00001,\"Y\",\"N\")", align="center")
        put(ws, f"Q{r}", f"=IF(I{r}>J{r}+0.00001,\"Y\",\"N\")", align="center")
        put(ws, f"R{r}", f"=IF(M{r}<$C$7,\"Y\",\"N\")", align="center")
        put(ws, f"S{r}", d["lcr_pct"] / 100, BLUE, fmt="0.000%")
        put(ws, f"T{r}", f"=M{r}-S{r}", fmt="0.000%")
        put(ws, f"U{r}", "=$C$6", fmt="0%", color=MUTED)
        put(ws, f"V{r}", "=$C$7", fmt="0%", color=MUTED)
    rng = lambda col: f"{col}{R0}:{col}{R1}"
    put(ws, "F4", "Quarter statistics", bold=True)
    stats = [("Average of daily LCR", f"=AVERAGE({rng('M')})", PCT), ("Lowest daily LCR", f"=MIN({rng('M')})", PCT),
             ("Highest daily LCR", f"=MAX({rng('M')})", PCT), ("Quarter-end LCR", f"=M{R1}", PCT),
             ("Daily observations", f"=COUNT({rng('M')})", "0")]
    for i, (lab, fx, fm) in enumerate(stats):
        put(ws, f"F{5 + i}", lab); put(ws, f"I{5 + i}", fx, fmt=fm, bold=True)
    put(ws, "J6", f"=INDEX({rng('A')},MATCH(I6,{rng('M')},0))", fmt=DATE_FMT, color=MUTED)
    put(ws, "J7", f"=INDEX({rng('A')},MATCH(I7,{rng('M')},0))", fmt=DATE_FMT, color=MUTED)
    put(ws, "L4", "Alerts", bold=True)
    alerts = [("Days below regulatory minimum", f"=COUNTIF({rng('M')},\"<\"&C6)"),
              ("Days below internal trigger", f"=COUNTIF({rng('R')},\"Y\")"),
              ("Days Level 2B cap binding", f"=COUNTIF({rng('O')},\"Y\")"),
              ("Days Level 2 cap binding", f"=COUNTIF({rng('P')},\"Y\")"),
              ("Days inflow cap binding", f"=COUNTIF({rng('Q')},\"Y\")"),
              ("Days any cap binding", f"=SUMPRODUCT(--((({rng('O')}=\"Y\")+({rng('P')}=\"Y\")+({rng('Q')}=\"Y\"))>0))"),
              ("Largest Excel-versus-engine difference", f"=MAX(ABS(MAX({rng('T')})),ABS(MIN({rng('T')})))")]
    for i, (lab, fx) in enumerate(alerts):
        put(ws, f"L{4 + i + 1}", lab); put(ws, f"P{4 + i + 1}", fx, fmt="0" if i < 6 else "0.000%", bold=True)
    ws.conditional_formatting.add(f"M{R0}:M{R1}", CellIsRule(operator="lessThan", formula=["$C$7"], fill=fill("FCE4B8")))
    ws.conditional_formatting.add(f"O{R0}:R{R1}", CellIsRule(operator="equal", formula=['"Y"'], fill=fill("FCE4B8"),
                                                             font=Font(name=FONT, bold=True)))
    ws.freeze_panes = f"B{R0}"
    widths(ws, {"A": 13, **{get_column_letter(i): 12.5 for i in range(2, 23)}})
    DL = "'Daily LCR'!"
    d_dates, d_lcr = f"{DL}$A${R0}:$A${R1}", f"{DL}$M${R0}:$M${R1}"

    # ============================================================================= Movement log
    ws = wb["Movement log"]
    title(ws, "Day-on-day movement log", "One line per business day: the change in the ratio, split into its HQLA and net-outflow "
                                         "effects, with the commentary drafted by the engine. USD millions; effects in percentage points.")
    header(ws, 4, ["Date", "LCR previous day", "LCR", "Change (pp)", "HQLA effect (pp)", "Net outflow effect (pp)",
                   "HQLA change", "Net outflow change", "Commentary drafted by the engine"], height=32)
    log = q(conn, """SELECT m.*, c.commentary FROM lcr_movement_summary m
                     JOIN lcr_movement_commentary c ON c.as_of_date = m.as_of_date ORDER BY m.as_of_date""")
    L0 = 5
    for i, m in enumerate(log):
        r = L0 + i
        put(ws, f"A{r}", to_date(m["as_of_date"]), BLUE, fmt=DATE_FMT)
        put(ws, f"B{r}", m["lcr_prev"] / 100, BLUE, fmt=PCT)
        put(ws, f"C{r}", m["lcr_curr"] / 100, BLUE, fmt=PCT)
        put(ws, f"D{r}", m["lcr_change_pp"], BLUE, fmt=PP, bold=True)
        put(ws, f"E{r}", m["numerator_effect_pp"], BLUE, fmt=PP)
        put(ws, f"F{r}", m["denominator_effect_pp"], BLUE, fmt=PP)
        put(ws, f"G{r}", m["hqla_change"] / MLN, BLUE, fmt=AMT)
        put(ws, f"H{r}", m["net_change"] / MLN, BLUE, fmt=AMT)
        put(ws, f"I{r}", m["commentary"].strip(), BLUE, wrap=True)
        ws.row_dimensions[r].height = 54
    L1 = L0 + len(log) - 1
    ws.conditional_formatting.add(f"D{L0}:D{L1}", CellIsRule(operator="lessThan", formula=["-5"], fill=fill("FCE4B8")))
    ws.conditional_formatting.add(f"D{L0}:D{L1}", CellIsRule(operator="greaterThan", formula=["5"], fill=fill("DCEBFA")))
    ws.freeze_panes = "B5"
    widths(ws, {"A": 13, "B": 11, "C": 9, "D": 10, "E": 11, "F": 12, "G": 11, "H": 12, "I": 120})
    LOG = "'Movement log'!"

    # ============================================================================= Movement (interactive)
    ws = wb["Movement"]
    title(ws, "Day-on-day movement explainer",
          "Why did the ratio move? Pick a date in the yellow cell. USD millions; impacts in percentage points of LCR.", col="B")
    ws.column_dimensions["A"].hidden = True      # driver-line codes used by the lookups
    put(ws, "B4", "Reporting date", bold=True)
    c = put(ws, "C4", DEFAULT_DATE, BLUE, bold=True, fmt=DATE_FMT, bg="FFFF00", border=True, align="center")
    dv = DataValidation(type="list", formula1=f"={DL}$A${R0 + 1}:$A${R1}", allow_blank=False,
                        errorTitle="Not a reporting date", error="Choose a business day from the list.")
    ws.add_data_validation(dv); dv.add("C4")
    put(ws, "D4", "choose any business day after the first", MUTED, italic=True)
    put(ws, "B5", "Previous business day"); put(ws, "C5", f"=INDEX({d_dates},MATCH($C$4,{d_dates},0)-1)", GREEN, fmt=DATE_FMT, align="center")
    lk = lambda col, d: f"=INDEX({DL}${col}${R0}:${col}${R1},MATCH({d},{d_dates},0))"
    put(ws, "B7", "LCR previous day"); put(ws, "C7", lk("M", "$C$5"), GREEN, fmt=PCT)
    put(ws, "B8", "LCR on reporting date"); put(ws, "C8", lk("M", "$C$4"), GREEN, fmt=PCT, bold=True)
    put(ws, "B9", "Change (pp)", bold=True); put(ws, "C9", "=(C8-C7)*100", fmt=PP, bold=True)
    put(ws, "B10", "  of which HQLA (numerator)"); put(ws, "C10", "=100*(F8-F7)/F9", fmt=PP)
    put(ws, "B11", "  of which net outflows (denominator)"); put(ws, "C11", "=100*(F8/F10-F8/F9)", fmt=PP)
    put(ws, "E7", "HQLA previous day"); put(ws, "F7", lk("G", "$C$5"), GREEN, fmt=AMT)
    put(ws, "E8", "HQLA on reporting date"); put(ws, "F8", lk("G", "$C$4"), GREEN, fmt=AMT)
    put(ws, "E9", "Net outflows previous day"); put(ws, "F9", lk("L", "$C$5"), GREEN, fmt=AMT)
    put(ws, "E10", "Net outflows on reporting date"); put(ws, "F10", lk("L", "$C$4"), GREEN, fmt=AMT)
    put(ws, "E11", "Level 2B cap binding / inflow cap binding")
    put(ws, "F11", f"=INDEX({DL}$O${R0}:$O${R1},MATCH($C$4,{d_dates},0))&\" / \"&INDEX({DL}$Q${R0}:$Q${R1},MATCH($C$4,{d_dates},0))",
        GREEN, align="right")

    put(ws, "B13", "Commentary drafted by the engine", bold=True)
    ws.merge_cells("B14:I16")
    put(ws, "B14", f"=INDEX({LOG}$I${L0}:$I${L1},MATCH($C$4,{LOG}$A${L0}:$A${L1},0))", GREEN, wrap=True)
    for r in (14, 15, 16):
        ws.row_dimensions[r].height = 24

    header(ws, 18, ["code", "Driver line", "Previous day", "Reporting date", "Change", "LCR impact (pp)"], height=30)
    lines = q(conn, "SELECT * FROM ref_driver_line WHERE driver_line <> 'H-NON' ORDER BY sort_order")
    r = 19
    sect_rows: dict[str, list[int]] = {"HQLA": [], "OUTFLOW": [], "INFLOW": []}
    sect_title = {"HQLA": "High-quality liquid assets", "OUTFLOW": "Cash outflows", "INFLOW": "Cash inflows"}
    sect_total = {"HQLA": "HQLA after caps", "OUTFLOW": "Total cash outflows", "INFLOW": "Cash inflows after cap"}
    tot_row: dict[str, int] = {}
    sumifs = lambda col, row: (f"=SUMIFS(d_mov_line!${col}$2:${col}${ml_last},d_mov_line!$A$2:$A${ml_last},$C$4,"
                               f"d_mov_line!$C$2:$C${ml_last},$A{row})")
    for comp in ("HQLA", "OUTFLOW", "INFLOW"):
        put(ws, f"B{r}", sect_title[comp], bold=True, bg=LIGHT)
        for col in "CDEF":
            ws[f"{col}{r}"].fill = fill(LIGHT)
        r += 1
        for ln in [x for x in lines if x["component"] == comp]:
            put(ws, f"A{r}", ln["driver_line"], MUTED)
            put(ws, f"B{r}", "  " + ln["line_name"])
            put(ws, f"C{r}", sumifs("D", r), GREEN, fmt=AMT)
            put(ws, f"D{r}", sumifs("E", r), GREEN, fmt=AMT)
            put(ws, f"E{r}", f"=D{r}-C{r}", fmt=AMT)
            put(ws, f"F{r}", sumifs("G", r), GREEN, fmt=PP)
            sect_rows[comp].append(r)
            r += 1
        a, b = sect_rows[comp][0], sect_rows[comp][-1]
        put(ws, f"B{r}", sect_total[comp], bold=True)
        for col in "CDEF":
            put(ws, f"{col}{r}", f"=SUM({col}{a}:{col}{b})", bold=True, fmt=PP if col == "F" else AMT)
            ws[f"{col}{r}"].border = Border(top=thin)
        tot_row[comp] = r
        r += 2
    net = r
    put(ws, f"B{net}", "Net cash outflows", bold=True)
    for col in "CDE":
        put(ws, f"{col}{net}", f"={col}{tot_row['OUTFLOW']}-{col}{tot_row['INFLOW']}", bold=True, fmt=AMT)
    put(ws, f"B{net + 1}", "LCR", bold=True)
    put(ws, f"C{net + 1}", f"=C{tot_row['HQLA']}/C{net}", fmt=PCT, bold=True)
    put(ws, f"D{net + 1}", f"=D{tot_row['HQLA']}/D{net}", fmt=PCT, bold=True)
    put(ws, f"B{net + 3}", "Change explained by the driver lines (pp)")
    put(ws, f"F{net + 3}", f"=F{tot_row['HQLA']}+F{tot_row['OUTFLOW']}+F{tot_row['INFLOW']}", fmt=PP, bold=True)
    put(ws, f"B{net + 4}", "Actual change in the ratio (pp)")
    put(ws, f"F{net + 4}", f"=(D{net + 1}-C{net + 1})*100", fmt=PP, bold=True)
    put(ws, f"B{net + 5}", "Unexplained (must be zero)")
    put(ws, f"F{net + 5}", f"=ROUND(F{net + 4}-F{net + 3},6)", fmt='0.000000;-0.000000;"0"', bold=True)

    top = net + 8
    put(ws, f"B{top - 1}", "Ten positions with the largest effect on the ratio", bold=True)
    header(ws, top, ["rank", "Position", "Description", "Component", "Reason", "Rule before", "Rule after",
                     "Weighted change", "LCR impact (pp)"], height=30)
    item = lambda col, row: (f"=IFERROR(INDEX(d_mov_item!${col}$2:${col}${mi_last},"
                             f"MATCH(TEXT($C$4,\"yyyy-mm-dd\")&\"|\"&$A{row},d_mov_item!$A$2:$A${mi_last},0)),\"\")")
    for k in range(1, 11):
        rr = top + k
        put(ws, f"A{rr}", k, MUTED)
        for col, src, fmt in [("B", "E", None), ("C", "F", None), ("D", "D", None), ("E", "G", None), ("F", "H", None),
                              ("G", "I", None), ("H", "J", AMT1), ("I", "K", PP)]:
            put(ws, f"{col}{rr}", item(src, rr), GREEN, fmt=fmt)
    put(ws, f"B{top + 12}", "Reason codes: NEW, MATURED_OR_CLOSED, ROLLED_OVER (maturing trade replaced the same day, shown net), "
                            "ENTERED_30D_WINDOW, LEFT_30D_WINDOW, BECAME_ELIGIBLE / BECAME_INELIGIBLE, RECLASSIFIED, BALANCE_CHANGE.",
        MUTED, italic=True)
    put(ws, f"B{top + 13}", "Position impacts use amounts before the HQLA caps; the cap effect is the line 'Cap adjustment' above.",
        MUTED, italic=True)
    widths(ws, {"B": 52, "C": 44, "D": 15, "E": 24, "F": 15, "G": 12, "H": 16, "I": 15})

    # contiguous copy of the driver lines for the chart (the table above has section and total rows in between)
    h0 = top + 16
    put(ws, f"B{h0 - 1}", "Chart data (feeds the chart; formulas only)", MUTED, italic=True)
    line_rows = sect_rows["HQLA"] + sect_rows["OUTFLOW"] + sect_rows["INFLOW"]
    for i, lr in enumerate(line_rows):
        put(ws, f"B{h0 + i}", f"=TRIM(B{lr})", MUTED)
        put(ws, f"F{h0 + i}", f"=F{lr}", MUTED, fmt=PP)
    ch = BarChart()
    ch.type, ch.style = "bar", 10
    ch.title = "LCR impact by driver line (percentage points)"
    first, last = h0, h0 + len(line_rows) - 1
    ch.add_data(Reference(ws, min_col=6, min_row=first, max_row=last), titles_from_data=False)
    ch.set_categories(Reference(ws, min_col=2, min_row=first, max_row=last))
    s = ch.series[0]
    s.graphicalProperties.solidFill = "257DE0"
    s.graphicalProperties.line.solidFill = "257DE0"
    s.invertIfNegative = False
    ch.legend = None
    ch.y_axis.number_format = "+0.0;-0.0;0.0"
    ch.y_axis.majorGridlines.spPr = None
    ch.x_axis.scaling.orientation = "maxMin"
    ch.x_axis.tickLblPos = "low"
    ch.x_axis.delete = False
    ch.y_axis.delete = False
    ch.roundedCorners = False
    ch.title.overlay = False
    ch.gapWidth = 60
    ch.height, ch.width = 17, 24
    ws.add_chart(ch, "K18")
    MV = "Movement!$C$4"

    # ============================================================================= LIQ1
    ws = wb["LIQ1"]
    ws.sheet_view.showGridLines = False
    put(ws, "B1", "Template LIQ1: Liquidity Coverage Ratio (LCR)", bold=True, size=14, color=NAVY)
    put(ws, "B2", BANK, color=MUTED)
    put(ws, "B3", f"Quarter ended {p_end:%d %B %Y}  |  USD millions  |  simple averages of daily observations", color=MUTED)
    header(ws, 5, ["", "", "a", "b"], height=16)
    header(ws, 6, ["", "", "Total unweighted value\n(average)", "Total weighted value\n(average)"], height=32)
    ws.column_dimensions["E"].width = 3
    header(ws, 6, ["Template arithmetic\nless engine value", "Check"], col=6, height=32)
    rows_def = {r["row_no"]: r for r in q(conn, "SELECT * FROM ref_liq1_row ORDER BY row_no")}
    xl: dict[int, int] = {}
    r = 7

    def section(text, col_d_text=None):
        nonlocal r
        for col in "ABCD":
            ws[f"{col}{r}"].fill = fill(LIGHT)
            ws[f"{col}{r}"].border = BOX
        put(ws, f"B{r}", text, bold=True, bg=LIGHT, border=True)
        if col_d_text:
            put(ws, f"D{r}", col_d_text, bold=True, bg=LIGHT, border=True, align="center")
        r += 1

    idx = lambda col, row: f"=INDEX(d_liq1!${col}$2:${col}${liq_last},MATCH($A{row},d_liq1!$A$2:$A${liq_last},0))"
    section("High-quality liquid assets")
    for no in range(1, 24):
        d = rows_def[no]
        if no == 2:
            section("Cash outflows")
        if no == 17:
            section("Cash inflows")
        if no == 21:
            section("", "Total adjusted value")
        xl[no] = r
        bold = d["row_type"] in ("TOTAL", "SUBTOTAL", "ADJUSTED")
        put(ws, f"A{r}", no, border=True, align="center", bold=bold)
        put(ws, f"B{r}", ("    " * d["indent"]) + d["label"], border=True, bold=bold)
        for col, has in (("C", d["has_unweighted"]), ("D", d["has_weighted"])):
            cell = ws[f"{col}{r}"]
            cell.border = BOX
            if has == "N":
                cell.fill = fill(NA_GREY)
            else:
                put(ws, f"{col}{r}", idx("B" if col == "C" else "C", r), GREEN, bold=bold, border=True,
                    fmt=PCT if no == 23 else AMT)
        r += 1
    # Sub-totals are template arithmetic, written as Excel formulas and compared with the engine's own totals.
    arith = {2: [3, 4], 5: [6, 7, 8], 10: [11, 12, 13], 20: [17, 18, 19], 16: [2, 5, 9, 10, 14, 15]}
    for tot, parts in arith.items():
        for col, key in (("C", "has_unweighted"), ("D", "has_weighted")):
            if rows_def[tot][key] == "N":
                continue
            terms = [p for p in parts if not (col == "C" and rows_def[p]["has_unweighted"] == "N")]
            put(ws, f"{col}{xl[tot]}", "=" + "+".join(f"{col}{xl[p]}" for p in terms), bold=True, border=True, fmt=AMT)
        put(ws, f"F{xl[tot]}", f"=D{xl[tot]}-INDEX(d_liq1!$C$2:$C${liq_last},MATCH($A{xl[tot]},d_liq1!$A$2:$A${liq_last},0))",
            GREEN, fmt='0.000;-0.000;"0"', align="center")
        put(ws, f"G{xl[tot]}", f"=IF(ABS(F{xl[tot]})<0.0005,\"OK\",\"CHECK\")", align="center")
    r += 1
    put(ws, f"B{r}", "Number of data points used in calculating the averages", bold=True)
    put(ws, f"D{r}", f"=INDEX(d_liq1!$D$2:$D${liq_last},MATCH(23,d_liq1!$A$2:$A${liq_last},0))", GREEN, bold=True, fmt="0")
    r += 1
    put(ws, f"B{r}", "Memo: row 21 divided by row 22 (not the disclosed ratio)", color=MUTED)
    put(ws, f"D{r}", f"=D{xl[21]}/D{xl[22]}", fmt=PCT, color=MUTED)
    r += 2
    notes = [
        "Notes",
        "1. Unweighted values are outstanding balances maturing or callable within 30 days. Weighted values are after haircuts "
        "(HQLA) or after run-off and inflow rates (cash flows).",
        "2. Row 1 is after haircuts and before the 40% Level 2 and 15% Level 2B caps. Row 21 is after the caps.",
        "3. Row 22 is after the 75% cap on inflows, so it need not equal row 16 less row 20.",
        "4. Row 23 is the simple average of the daily LCR observations. It is not row 21 divided by row 22; the memo line shows the difference.",
        "5. Sub-total rows 2, 5, 10, 16 and 20 are Excel formulas. Columns F and G compare them with the totals the SQL engine "
        "calculated independently.",
        "6. Layout follows Basel disclosure template LIQ1 (DIS85). National versions add or split rows.",
    ]
    for i, t in enumerate(notes):
        ws.merge_cells(f"B{r}:D{r}")
        put(ws, f"B{r}", t, bold=(i == 0), color=BLACK if i == 0 else MUTED, wrap=True)
        ws.row_dimensions[r].height = 15 if i == 0 else 27
        r += 1
    widths(ws, {"A": 5, "B": 88, "C": 22, "D": 22, "F": 20, "G": 9})
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    LIQ_ROW23 = f"LIQ1!$D${xl[23]}"

    # ============================================================================= HQLA
    ws = wb["HQLA"]
    title(ws, "HQLA composition and cap workings", "For the date selected on the Movement sheet. USD millions.")
    put(ws, "B4", "As of", bold=True); put(ws, "C4", f"={MV}", GREEN, bold=True, fmt=DATE_FMT, align="center")
    header(ws, 6, ["Rule", "Treatment", "Level", "Haircut", "Market value", "Value after haircut", "Basel reference"], height=30)
    rules = q(conn, "SELECT * FROM ref_hqla_rule ORDER BY priority")
    rsum = lambda col, row: (f"=SUMIFS(d_rule_day!${col}$2:${col}${rd_last},d_rule_day!$A$2:$A${rd_last},$C$4,"
                             f"d_rule_day!$B$2:$B${rd_last},$A{row})")
    r = 7
    level_rows: dict[str, list[int]] = {"LEVEL_1": [], "LEVEL_2A": [], "LEVEL_2B": [], "NON_HQLA": []}
    level_name = {"LEVEL_1": "Level 1", "LEVEL_2A": "Level 2A", "LEVEL_2B": "Level 2B", "NON_HQLA": "Not HQLA (memo)"}
    sub: dict[str, int] = {}
    for lvl in ("LEVEL_1", "LEVEL_2A", "LEVEL_2B", "NON_HQLA"):
        for rl in [x for x in rules if x["hqla_level"] == lvl]:
            put(ws, f"A{r}", rl["rule_id"])
            put(ws, f"B{r}", rl["rule_name"])
            put(ws, f"C{r}", level_name[lvl])
            put(ws, f"D{r}", rl["haircut_pct"] / 100, BLUE, fmt="0%", align="center")
            # excluded assets are stored in the "excluded" column of the extract, eligible ones in "in scope"
            put(ws, f"E{r}", rsum("D" if lvl == "NON_HQLA" else "C", r), GREEN, fmt=AMT)
            put(ws, f"F{r}", f"=E{r}*(1-D{r})", fmt=AMT)
            put(ws, f"G{r}", "  " + rl["basel_ref"], MUTED)
            level_rows[lvl].append(r)
            r += 1
        a, b = level_rows[lvl][0], level_rows[lvl][-1]
        put(ws, f"B{r}", f"Total {level_name[lvl]}", bold=True)
        put(ws, f"E{r}", f"=SUM(E{a}:E{b})", bold=True, fmt=AMT); put(ws, f"F{r}", f"=SUM(F{a}:F{b})", bold=True, fmt=AMT)
        for col in "BCDEFG":
            ws[f"{col}{r}"].border = Border(top=thin)
        sub[lvl] = r
        r += 2
    w0 = r
    put(ws, f"B{w0}", "Cap workings (LCR30.38 and LCR30.39)", bold=True, size=11, color=NAVY)
    put(ws, f"B{w0 + 1}", "Cap on Level 2 assets (% of HQLA)"); put(ws, f"F{w0 + 1}", float(par["L2_CAP_PCT"]) / 100, BLUE, fmt="0%")
    put(ws, f"B{w0 + 2}", "Cap on Level 2B assets (% of HQLA)"); put(ws, f"F{w0 + 2}", float(par["L2B_CAP_PCT"]) / 100, BLUE, fmt="0%")
    c2, c2b = f"$F${w0 + 1}", f"$F${w0 + 2}"
    A, B_, C_ = f"F{w0 + 4}", f"F{w0 + 5}", f"F{w0 + 6}"
    work = [
        ("Level 1 after haircut (A)", f"=F{sub['LEVEL_1']}", True),
        ("Level 2A after haircut (B)", f"=F{sub['LEVEL_2A']}", True),
        ("Level 2B after haircut (C)", f"=F{sub['LEVEL_2B']}", True),
        ("Level 2B limit, test 1: 15/85 x (A + B)", f"={c2b}/(1-{c2b})*({A}+{B_})", False),
        ("Level 2B limit, test 2: 15/60 x A", f"={c2b}/(1-{c2})*{A}", False),
        ("Adjustment for the 15% cap = MAX(C - test 1, C - test 2, 0)", f"=MAX({C_}-F{w0 + 7},{C_}-F{w0 + 8},0)", True),
        ("Level 2 limit: 2/3 x A", f"={c2}/(1-{c2})*{A}", False),
        ("Adjustment for the 40% cap = MAX(B + C - 15% adjustment - limit, 0)", f"=MAX({B_}+{C_}-F{w0 + 9}-F{w0 + 10},0)", True),
        ("HQLA after caps = A + B + C - adjustments", f"={A}+{B_}+{C_}-F{w0 + 9}-F{w0 + 11}", True),
    ]
    for i, (lab, fx, bold) in enumerate(work):
        rr = w0 + 4 + i
        put(ws, f"B{rr}", lab, bold=bold); put(ws, f"F{rr}", fx, fmt=AMT, bold=bold)
    hq = w0 + 12
    ws[f"B{hq}"].border = Border(top=thin); ws[f"F{hq}"].border = Border(top=thin)
    put(ws, f"B{hq + 1}", "HQLA per engine"); put(ws, f"F{hq + 1}", lk("G", "$C$4"), GREEN, fmt=AMT)
    put(ws, f"B{hq + 2}", "Excel less engine (must be zero)"); put(ws, f"F{hq + 2}", f"=ROUND(F{hq}-F{hq + 1},3)", fmt='0.000;-0.000;"0"')
    put(ws, f"B{hq + 4}", "Composition after caps", bold=True)
    put(ws, f"B{hq + 5}", "Level 1 share of HQLA"); put(ws, f"F{hq + 5}", f"=IF(F{hq}>0,{A}/F{hq},0)", fmt=PCT)
    put(ws, f"B{hq + 6}", "Level 2 share of HQLA (limit 40%)"); put(ws, f"F{hq + 6}", f"=IF(F{hq}>0,(F{hq}-{A})/F{hq},0)", fmt=PCT)
    put(ws, f"B{hq + 7}", "Level 2B share of HQLA (limit 15%)"); put(ws, f"F{hq + 7}", f"=IF(F{hq}>0,({C_}-F{w0 + 9})/F{hq},0)", fmt=PCT)
    put(ws, f"B{hq + 8}", "Level 2B cap binding?"); put(ws, f"F{hq + 8}", f"=IF(F{w0 + 9}>0.00001,\"Yes\",\"No\")", align="right", bold=True)
    put(ws, f"B{hq + 9}", "Level 2 cap binding?"); put(ws, f"F{hq + 9}", f"=IF(F{w0 + 11}>0.00001,\"Yes\",\"No\")", align="right", bold=True)
    put(ws, f"B{hq + 11}", "Scope: caps are applied to the stock as held. The adjustment for unwinding short-term securities financing "
                           "transactions (LCR30.34 to LCR30.37) is outside version 1.0 - see the BRD.", MUTED, italic=True)
    widths(ws, {"A": 8, "B": 74, "C": 17, "D": 10, "E": 15, "F": 18, "G": 30})
    HQLA_CELL = f"HQLA!$F${hq}"

    # ============================================================================= Cash flows
    ws = wb["Cash flows"]
    title(ws, "Cash outflows and inflows by rule", "For the date selected on the Movement sheet. USD millions.")
    put(ws, "B4", "As of", bold=True); put(ws, "C4", f"={MV}", GREEN, bold=True, fmt=DATE_FMT, align="center")
    cf = q(conn, "SELECT * FROM ref_cashflow_rule ORDER BY direction DESC, liq1_row, priority")
    r = 6
    cf_tot: dict[str, int] = {}
    for direction, label in (("OUT", "Cash outflows"), ("IN", "Cash inflows")):
        put(ws, f"B{r}", label, bold=True, size=11, color=NAVY)
        r += 1
        header(ws, r, ["Rule", "Treatment", "LIQ1 row", "Balance in scope", "Rate", "Weighted amount",
                       "Excluded balance\n(memo)", "Rate basis", "Basel reference"], height=32)
        r += 1
        a = r
        for rl in [x for x in cf if x["direction"] == direction]:
            put(ws, f"A{r}", rl["rule_id"])
            put(ws, f"B{r}", rl["rule_name"])
            put(ws, f"C{r}", rl["liq1_row"], align="center")
            put(ws, f"D{r}", rsum("C", r), GREEN, fmt=AMT)
            put(ws, f"E{r}", rl["rate_pct"] / 100, BLUE, fmt="0%", align="center")
            put(ws, f"F{r}", f"=D{r}*E{r}", fmt=AMT)
            put(ws, f"G{r}", rsum("D", r), GREEN, fmt=AMT)
            put(ws, f"H{r}", "  " + {"BASEL": "Basel", "NATIONAL_DISCRETION_ASSUMED": "National discretion (assumed)",
                                     "CONSERVATIVE_DEFAULT": "Conservative default", "INTERNAL_POLICY": "Internal policy"}[rl["rate_basis"]], MUTED)
            put(ws, f"I{r}", rl["basel_ref"], MUTED)
            r += 1
        put(ws, f"B{r}", f"Total {label.lower()}", bold=True)
        for col in "DFG":
            put(ws, f"{col}{r}", f"=SUM({col}{a}:{col}{r - 1})", bold=True, fmt=AMT)
        for col in "BCDEFGHI":
            ws[f"{col}{r}"].border = Border(top=thin)
        cf_tot[direction] = r
        r += 3
    n0 = r
    put(ws, f"B{n0}", "Net cash outflows and the ratio", bold=True, size=11, color=NAVY)
    calc = [
        ("Total cash outflows", f"=F{cf_tot['OUT']}", AMT, False),
        ("Total cash inflows", f"=F{cf_tot['IN']}", AMT, False),
        ("Inflow cap: 75% of outflows", f"={DL}$C$5*F{n0 + 1}", AMT, False),
        ("Inflows after cap = MIN(inflows, cap)", f"=MIN(F{n0 + 2},F{n0 + 3})", AMT, False),
        ("Net cash outflows", f"=F{n0 + 1}-F{n0 + 4}", AMT, True),
        ("HQLA after caps (from the HQLA sheet)", f"={HQLA_CELL}", AMT, True),
        ("Liquidity Coverage Ratio", f"=IF(F{n0 + 5}>0,F{n0 + 6}/F{n0 + 5},\"\")", PCT, True),
        ("LCR per engine", lk("S", "$C$4"), "0.000%", False),
        ("Excel less engine (must be zero)", f"=ROUND(F{n0 + 7}-F{n0 + 8},8)", '0.000%;-0.000%;"0"', False),
    ]
    for i, (lab, fx, fm, bold) in enumerate(calc):
        rr = n0 + 1 + i
        is_link = fx.startswith("=HQLA") or fx.startswith("=INDEX") or fx.startswith(f"={DL}")
        put(ws, f"B{rr}", lab, bold=bold); put(ws, f"F{rr}", fx, GREEN if is_link else BLACK, fmt=fm, bold=bold)
    put(ws, f"B{n0 + 11}", "Rates are read from the rule table (blue). 'Excluded balance' shows what the rule keeps out of the 30-day "
                           "calculation, for example term deposits maturing after day 30.", MUTED, italic=True)
    widths(ws, {"A": 8, "B": 88, "C": 14, "D": 16, "E": 8, "F": 16, "G": 16, "H": 29, "I": 32})
    ws.freeze_panes = "C6"

    # ============================================================================= Rules
    ws = wb["Rules"]
    title(ws, "Rule tables in force for this run", "Extract of ref_hqla_rule and ref_cashflow_rule. The first matching rule by priority wins; "
                                                    "an empty criterion matches any value.")
    put(ws, "A4", "HQLA classification rules", bold=True, size=11, color=NAVY)
    hc = ["rule_id", "priority", "rule_name", "asset_group", "issuer_group", "encumbered_flag", "treasury_control_flag",
          "rw_min_excl", "rw_max_incl", "rating_rank_min", "rating_rank_max", "main_index_flag", "hqla_level", "haircut_pct",
          "exclusion_reason", "basel_ref"]
    header(ws, 5, hc, height=30)
    r = 6
    for rl in rules:
        for i, k in enumerate(hc, start=1):
            ws.cell(row=r, column=i, value=rl[k]).font = f(BLUE)
        r += 1
    r += 1
    put(ws, f"A{r}", "Cash-flow rules (run-off, drawdown and inflow rates)", bold=True, size=11, color=NAVY)
    cc = ["rule_id", "priority", "rule_name", "direction", "source", "cpty_group", "product_class", "stable_flag", "operational_flag",
          "insured_flag", "horizon_flag", "performing_flag", "rate_pct", "liq1_row", "rate_basis", "basel_ref"]
    header(ws, r + 1, cc, height=30)
    r += 2
    for rl in q(conn, "SELECT * FROM ref_cashflow_rule ORDER BY direction DESC, source, priority"):
        for i, k in enumerate(cc, start=1):
            ws.cell(row=r, column=i, value=rl[k]).font = f(BLUE)
        r += 1
    widths(ws, {"A": 9, "B": 9, "C": 78, **{get_column_letter(i): 17 for i in range(4, 16)}, "P": 30})
    ws.freeze_panes = "D6"

    # ============================================================================= Controls
    ws = wb["Controls"]
    title(ws, "Controls and test evidence", "Controls run inside the engine on every execution (sql/70_controls.sql). UAT evidence from src/run_uat.py.")
    header(ws, 4, ["Control", "Type", "What it checks", "Severity", "Exceptions", "Status", "Detail"], height=28)
    ctl = q(conn, "SELECT * FROM lcr_dq_result ORDER BY check_id")
    r = 5
    for cch in ctl:
        vals = [cch["check_id"], cch["check_type"].replace("_", " ").title(), cch["check_name"], cch["severity"].title(),
                cch["failed_count"], cch["status"], cch["detail"]]
        for i, v in enumerate(vals, start=1):
            cell = ws.cell(row=r, column=i, value=v)
            cell.font = f(BLUE, bold=(i == 6))
            cell.alignment = Alignment(vertical="top", wrap_text=(i in (3, 7)), horizontal="center" if i in (5, 6) else None)
        r += 1
    c0, c1 = 5, r - 1
    put(ws, f"C{r + 1}", "Controls passed"); put(ws, f"F{r + 1}", f"=COUNTIF(F{c0}:F{c1},\"PASS\")", bold=True, align="center")
    put(ws, f"C{r + 2}", "Controls failed"); put(ws, f"F{r + 2}", f"=COUNTIF(F{c0}:F{c1},\"FAIL\")", bold=True, align="center")
    put(ws, f"C{r + 3}", "Alerts and information items (ratio correct, needs attention)")
    put(ws, f"F{r + 3}", f"=COUNTA(F{c0}:F{c1})-F{r + 1}-F{r + 2}", bold=True, align="center")
    ctl_pass, ctl_fail, ctl_alert = f"Controls!$F${r + 1}", f"Controls!$F${r + 2}", f"Controls!$F${r + 3}"
    status_rng = f"F{c0}:F{c1}"
    r += 6
    put(ws, f"A{r}", "UAT execution summary", bold=True, size=11, color=NAVY)
    header(ws, r + 1, ["Case", "Area", "Scenario", "Checks", "Passed", "Result"], height=24)
    uat_path = ROOT / "output" / "uat_results.csv"
    cases: dict[str, dict] = {}
    if uat_path.exists():
        with open(uat_path, newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                cse = cases.setdefault(row["case_id"], dict(area=row["area"], title=row["title"], n=0, ok=0))
                cse["n"] += 1
                cse["ok"] += row["result"] == "PASS"
    r += 2
    u0 = r
    for cid, cse in cases.items():
        for i, v in enumerate([cid, cse["area"], cse["title"], cse["n"], cse["ok"]], start=1):
            ws.cell(row=r, column=i, value=v).font = f(BLUE)
        put(ws, f"F{r}", f"=IF(D{r}=E{r},\"PASS\",\"FAIL\")", bold=True, align="center")
        r += 1
    put(ws, f"C{r}", "Total", bold=True)
    put(ws, f"D{r}", f"=SUM(D{u0}:D{r - 1})", bold=True); put(ws, f"E{r}", f"=SUM(E{u0}:E{r - 1})", bold=True)
    put(ws, f"F{r}", f"=IF(D{r}=E{r},\"PASS\",\"FAIL\")", bold=True, align="center")
    uat_cases_cell, uat_checks_cell, uat_pass_cell = f"=COUNTA(Controls!$A${u0}:$A${r - 1})", f"=Controls!$D${r}", f"=Controls!$E${r}"
    for rng_ in (status_rng, f"F{u0}:F{r}"):
        ws.conditional_formatting.add(rng_, CellIsRule(operator="equal", formula=['"PASS"'], fill=fill("DDF0DD")))
        ws.conditional_formatting.add(rng_, CellIsRule(operator="equal", formula=['"FAIL"'], fill=fill("F8D0D0")))
        ws.conditional_formatting.add(rng_, FormulaRule(formula=[f'OR({rng_.split(":")[0]}="ALERT",{rng_.split(":")[0]}="INFO",{rng_.split(":")[0]}="WARN")'],
                                                        fill=fill("FCE4B8")))
    widths(ws, {"A": 10, "B": 20, "C": 66, "D": 10, "E": 11, "F": 9, "G": 90})

    # ============================================================================= Cover
    ws = cover
    ws.sheet_view.showGridLines = False
    put(ws, "B2", "Liquidity Coverage Ratio - Reporting Pack", bold=True, size=18, color=NAVY)
    put(ws, "B3", BANK, color=MUTED, size=11)
    put(ws, "B4", f"Reporting period: {p_start:%d %B %Y} to {p_end:%d %B %Y}  |  Reporting currency: USD  |  Amounts in USD millions",
        color=MUTED)
    tiles = [("B", "Average LCR for the quarter", f"={LIQ_ROW23}", PCT, "LIQ1 row 23: average of daily ratios"),
             ("D", "Quarter-end LCR", f"={DL}$I$8", PCT, "last business day"),
             ("F", "Lowest daily LCR", f"={DL}$I$6", PCT, None),
             ("H", "Days below internal trigger", f"={DL}$P$6", "0", "trigger shown on Daily LCR sheet"),
             ("J", "Days a cap was binding", f"={DL}$P$10", "0", "Level 2B, Level 2 or inflow cap")]
    for col, lab, fx, fm, note in tiles:
        nxt = get_column_letter(ws[f"{col}6"].column + 1)
        for rr in (6, 7, 8):
            ws.merge_cells(f"{col}{rr}:{nxt}{rr}")
            for cc_ in (col, nxt):
                ws[f"{cc_}{rr}"].fill = fill(LIGHT)
        put(ws, f"{col}6", lab, color=MUTED, bg=LIGHT, align="left")
        put(ws, f"{col}7", fx, NAVY, bold=True, size=20, fmt=fm, bg=LIGHT, align="left")
        put(ws, f"{col}8", note or "", color=MUTED, italic=True, bg=LIGHT, align="left", size=9)
        ws.row_dimensions[7].height = 32
    put(ws, "F8", f"=\"on \"&TEXT({DL}$J$6,\"dd mmm yyyy\")", MUTED, italic=True, bg=LIGHT, align="left", size=9)

    lc = LineChart()
    lc.title = "Daily LCR against the regulatory minimum and the internal trigger"
    dws = wb["Daily LCR"]
    for col, name, colour, width, dash in ((13, "LCR", "257DE0", 28000, None), (21, "Regulatory minimum (100%)", "191919", 12700, None),
                                           (22, "Internal early-warning trigger (110%)", "8C8C8C", 12700, "dash")):
        lc.add_data(Reference(dws, min_col=col, min_row=R0, max_row=R1), titles_from_data=False)
        s = lc.series[-1]
        from openpyxl.chart.series import SeriesLabel
        s.tx = SeriesLabel(v=name)
        s.graphicalProperties.line.solidFill = colour
        s.graphicalProperties.line.width = width
        if dash:
            s.graphicalProperties.line.dashStyle = dash
        s.smooth = False
        s.marker.symbol = "none"
    lc.set_categories(Reference(dws, min_col=1, min_row=R0, max_row=R1))
    lc.x_axis.number_format = "dd mmm"
    lc.x_axis.tickLblSkip = 5
    lc.x_axis.tickMarkSkip = 5
    lc.y_axis.number_format = "0%"
    lc.y_axis.scaling.min, lc.y_axis.scaling.max = 0.9, 1.5
    lc.y_axis.majorUnit = 0.1
    lc.legend.position = "b"
    lc.legend.overlay = False
    lc.title.overlay = False
    lc.x_axis.delete = False
    lc.y_axis.delete = False
    lc.roundedCorners = False
    lc.height, lc.width = 9.5, 27
    ws.add_chart(lc, "B10")

    r = 31
    put(ws, f"B{r}", "What is in this pack", bold=True, size=11, color=NAVY)
    contents = [
        ("LIQ1", "Pillar 3 disclosure template LIQ1 (Basel DIS85): quarter averages of daily observations."),
        ("Daily LCR", "One row per business day: HQLA by level, caps, outflows, inflows, net outflows and the ratio, recomputed in Excel."),
        ("Movement", "Interactive day-on-day explainer: pick a date and see which lines and which positions moved the ratio."),
        ("Movement log", "Every day's movement with the commentary the engine drafted."),
        ("HQLA", "Liquid assets by rule for the selected date, with the 15% and 40% cap workings as live formulas."),
        ("Cash flows", "Outflows and inflows by rule for the selected date, the 75% inflow cap and the ratio."),
        ("Rules", "The rule tables that produced these numbers, with Basel references."),
        ("Controls", "Data-quality, reconciliation and calculation controls, and the UAT execution summary."),
        ("d_ sheets", "Extracts from the SQL engine that feed the formulas. Not for reading."),
    ]
    for i, (nm, desc) in enumerate(contents):
        put(ws, f"B{r + 1 + i}", nm, bold=True)
        put(ws, f"D{r + 1 + i}", desc)
    r += len(contents) + 2
    put(ws, f"B{r}", "Assurance", bold=True, size=11, color=NAVY)
    put(ws, f"B{r + 1}", "Engine controls"); put(ws, f"D{r + 1}", f"={ctl_pass}&\" passed, \"&{ctl_fail}&\" failed, \"&{ctl_alert}&\" alerts or information items\"", GREEN)
    put(ws, f"B{r + 2}", "UAT"); put(ws, f"D{r + 2}", f"{uat_cases_cell}&\" cases, \"&{uat_checks_cell[1:]}&\" checks, \"&{uat_pass_cell[1:]}&\" passed\"", GREEN)
    put(ws, f"B{r + 3}", "Excel versus SQL"); put(ws, f"D{r + 3}", f"=\"Largest difference in daily LCR: \"&TEXT({DL}$P$11,\"0.000%\")", GREEN)
    r += 5
    put(ws, f"B{r}", "How to read the colours on the working sheets", bold=True, size=11, color=NAVY)
    put(ws, f"B{r + 1}", "Blue", BLUE, bold=True); put(ws, f"D{r + 1}", "Value extracted from the SQL engine, or a parameter.")
    put(ws, f"B{r + 2}", "Black", bold=True); put(ws, f"D{r + 2}", "Formula calculated on the same sheet.")
    put(ws, f"B{r + 3}", "Green", GREEN, bold=True); put(ws, f"D{r + 3}", "Formula that pulls from another sheet.")
    put(ws, f"B{r + 4}", "Yellow cell", bold=True, bg="FFFF00"); put(ws, f"D{r + 4}", "The one cell to change: the reporting date on the Movement sheet.")
    r += 6
    put(ws, f"B{r}", "Data and scope", bold=True, size=11, color=NAVY)
    for i, t in enumerate([
        "All positions, counterparties and identifiers are synthetic. Demo Bank Ltd does not exist.",
        "Rates follow the Basel III LCR standard (LCR30, LCR40). Rates the standard leaves to national discretion are assumptions and are labelled as such on the Cash flows sheet.",
        "Out of scope in version 1.0: unwinding of securities financing transactions in the cap calculation, currency-level LCR, consolidation. See the BRD.",
    ]):
        put(ws, f"B{r + 1 + i}", t, color=MUTED)
    widths(ws, {"A": 2, **{get_column_letter(i): 14 for i in range(2, 13)}})

    order = ["Cover", "LIQ1", "Daily LCR", "Movement", "Movement log", "HQLA", "Cash flows", "Rules", "Controls",
             "d_liq1", "d_mov_line", "d_mov_item", "d_rule_day"]
    wb._sheets = [wb[n] for n in order]
    wb.active = 0
    wb.save(OUT)
    conn.close()
    print(f"written {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    build()
