"""
Write the regulatory returns pack to Excel.

  output/templates.db  ->  output/Regulatory_Returns_Pack.xlsx

One sheet per return, laid out as each (mock) regulator's form. Data lines hold
the engine's values. Total lines are Excel formulas generated from the same
formula metadata the engine uses, and each is compared with the engine's own
total - so the workbook checks the SQL and the SQL checks the workbook.

Colour convention: blue = value from the engine, black = formula on the sheet,
green = formula that pulls from another sheet.

Usage:  python src/build_excel.py      (run run_regression.py, run_reports.py and run_control_tests.py first)
"""
from __future__ import annotations

import csv
import sqlite3
from datetime import datetime

from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

import engine
from run_reports import current_release

OUT = engine.ROOT / "output"
PERIOD = "2026-12-31"
FONT = "Arial"
NAVY, LIGHT, RULE, MUTED = "1F2A44", "F3F4F6", "BFBFBF", "595959"
BLUE, GREEN, BLACK = "0000FF", "008000", "000000"
AMT = '#,##0;(#,##0);"-"'
thin = Side(style="thin", color=RULE)
BOX = Border(left=thin, right=thin, top=thin, bottom=thin)


def font(color=BLACK, bold=False, size=10, italic=False):
    return Font(name=FONT, size=size, bold=bold, italic=italic, color=color)


def fill(h):
    return PatternFill("solid", start_color=h, end_color=h)


def put(ws, ref, value, color=BLACK, bold=False, fmt=None, align=None, bg=None, border=False, size=10, italic=False, wrap=False):
    c = ws[ref]
    c.value = value
    c.font = font(color, bold, size, italic)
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


def main() -> None:
    conn = sqlite3.connect(OUT / "templates.db")
    conn.row_factory = sqlite3.Row
    q = lambda sql, p=(): conn.execute(sql, p).fetchall()
    release = current_release()
    wb = Workbook()
    cover = wb.active
    cover.title = "Cover"
    cover.sheet_properties.tabColor = NAVY

    # ---- data sheet: every engine cell for the period, keyed for lookups
    d = wb.create_sheet("d_cells")
    d.sheet_properties.tabColor = "A6A6A6"
    header(d, 1, ["key", "entity_code", "report_code", "line_code", "column_code", "line_type", "engine_value"], height=18)
    cells = q("SELECT * FROM rep_cell WHERE period_end = ? ORDER BY entity_code, report_code, line_order, column_order", (PERIOD,))
    for i, c in enumerate(cells, start=2):
        vals = [f"{c['report_code']}|{c['line_code']}|{c['column_code']}", c["entity_code"], c["report_code"], c["line_code"],
                c["column_code"], c["line_type"], c["value"]]
        for j, v in enumerate(vals, start=1):
            cell = d.cell(row=i, column=j, value=v)
            cell.font = font(BLUE)
            if j == 7:
                cell.number_format = AMT
    d_last = len(cells) + 1
    for i, w in enumerate([24, 12, 12, 10, 12, 10, 16], start=1):
        d.column_dimensions[get_column_letter(i)].width = w
    d.freeze_panes = "A2"

    # ---- one sheet per return
    reports = q("""SELECT r.*, j.jurisdiction_name, j.regulator_name, e.entity_code, e.entity_name, e.reporting_currency
                   FROM report r JOIN jurisdiction j ON j.jurisdiction_code = r.jurisdiction_code
                   JOIN entity e ON e.jurisdiction_code = r.jurisdiction_code ORDER BY r.report_code""")
    summary: list[dict] = []
    for rep in reports:
        ws = wb.create_sheet(rep["report_code"])
        ws.sheet_properties.tabColor = NAVY
        ws.sheet_view.showGridLines = False
        cols = q("SELECT * FROM report_column WHERE report_code = ? ORDER BY column_order", (rep["report_code"],))
        lines = q("""SELECT * FROM report_line WHERE report_code = ? AND ? BETWEEN valid_from AND COALESCE(valid_to, '9999-12-31')
                     ORDER BY line_order""", (rep["report_code"], PERIOD))
        formulas: dict[str, list] = {}
        for f in q("""SELECT * FROM line_formula WHERE report_code = ? AND ? BETWEEN valid_from AND COALESCE(valid_to, '9999-12-31')""",
                   (rep["report_code"], PERIOD)):
            formulas.setdefault(f["line_code"], []).append((f["component_line_code"], f["operator"]))
        value = {(c["line_code"], c["column_code"]): c["value"] for c in cells if c["report_code"] == rep["report_code"]}

        put(ws, "A1", f"{rep['regulator_name']} (fictional)", color=MUTED)
        put(ws, "A2", f"{rep['form_reference']} - {rep['report_name']}", bold=True, size=14, color=NAVY)
        put(ws, "A4", "Reporting institution"); put(ws, "C4", f"{rep['entity_name']} ({rep['entity_code']})", bold=True)
        put(ws, "A5", "Position as at"); put(ws, "C5", datetime.strptime(PERIOD, "%Y-%m-%d"), bold=True, fmt="dd mmmm yyyy", align="left")
        put(ws, "A6", "Currency and unit"); put(ws, "C6", f"{rep['reporting_currency']} thousands", bold=True)
        put(ws, "A7", "Layout"); put(ws, "C7", rep["layout_note"], color=MUTED, italic=True)
        H = 9
        n = len(cols)
        header(ws, H, ["Item", "Description", *[c["column_label"] for c in cols]], height=30)
        chk_col = get_column_letter(3 + n + 1)
        header(ws, H, ["Excel total less engine total", "Check"], col=3 + n + 1, height=30)
        ws.column_dimensions[get_column_letter(3 + n)].width = 3
        row_of = {ln["line_code"]: H + 1 + i for i, ln in enumerate(lines)}
        for ln in lines:
            r = row_of[ln["line_code"]]
            is_total, is_header = ln["line_type"] == "TOTAL", ln["line_type"] == "HEADER"
            put(ws, f"A{r}", "" if is_header else ln["line_code"], bold=is_total, border=True, align="left", bg=LIGHT if is_header else None)
            put(ws, f"B{r}", ("    " * ln["indent"]) + ln["line_label"], bold=is_total or is_header, border=True, bg=LIGHT if is_header else None)
            for j, c in enumerate(cols):
                ref = f"{get_column_letter(3 + j)}{r}"
                if is_header:
                    put(ws, ref, None, border=True, bg=LIGHT)
                elif is_total:
                    expr = "".join(("+" if op > 0 else "-") + f"{get_column_letter(3 + j)}{row_of[comp]}" for comp, op in formulas[ln["line_code"]])
                    put(ws, ref, "=" + expr.lstrip("+"), bold=True, fmt=AMT, border=True)
                else:
                    put(ws, ref, value[(ln["line_code"], c["column_code"])], BLUE, fmt=AMT, border=True)
            if is_total:
                # compare every column's Excel total with the engine's total for the same cell
                terms = "+".join(
                    f"ABS({get_column_letter(3 + j)}{r}-INDEX(d_cells!$G$2:$G${d_last},MATCH(\"{rep['report_code']}|{ln['line_code']}|{c['column_code']}\",d_cells!$A$2:$A${d_last},0)))"
                    for j, c in enumerate(cols))
                put(ws, f"{chk_col}{r}", "=" + terms, GREEN, fmt='#,##0;-#,##0;"0"', align="center")
                put(ws, f"{get_column_letter(3 + n + 2)}{r}", f"=IF({chk_col}{r}<0.5,\"OK\",\"CHECK\")", align="center")
        last = H + len(lines)
        tot_col = get_column_letter(3 + [c["is_total"] for c in cols].index("Y"))
        tags = {ln["semantic_tag"]: f"'{rep['report_code']}'!${tot_col}${row_of[ln['line_code']]}" for ln in lines if ln["semantic_tag"]}
        summary.append(dict(rep=rep, tags=tags, check_range=f"'{rep['report_code']}'!${get_column_letter(3 + n + 2)}${H + 1}:${get_column_letter(3 + n + 2)}${last}"))
        put(ws, f"A{last + 2}", "Blue figures come from the engine (SQL). Bold totals are Excel formulas built from the same formula metadata; "
                                "the last two columns compare each total with the engine's own.", MUTED, italic=True)
        ws.column_dimensions["A"].width = 8
        ws.column_dimensions["B"].width = 74
        for j in range(n):
            ws.column_dimensions[get_column_letter(3 + j)].width = 18
        ws.column_dimensions[chk_col].width = 18
        ws.column_dimensions[get_column_letter(3 + n + 2)].width = 9
        ws.freeze_panes = f"C{H + 1}"
        ws.page_setup.orientation = "portrait"
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_setup.fitToHeight = 0

    # ---- validations
    ws = wb.create_sheet("Validations")
    ws.sheet_properties.tabColor = NAVY
    ws.sheet_view.showGridLines = False
    put(ws, "A1", "Regulator validation rules", bold=True, size=14, color=NAVY)
    put(ws, "A2", "Each rule is metadata: sum of left-hand cells = sum of right-hand cells. ERROR blocks submission; WARNING needs an explanation; "
                  "NOT_RUN means a term was unavailable (no previous period).", color=MUTED)
    header(ws, 4, ["Period", "Entity", "Rule", "What it checks", "Type", "Severity", "Left side", "Right side", "Difference", "Status"], height=28)
    vr = q("SELECT * FROM rep_validation_result ORDER BY period_end DESC, entity_code, rule_id")
    for i, v in enumerate(vr, start=5):
        vals = [v["period_end"], v["entity_code"], v["rule_id"], v["rule_name"], v["rule_type"].replace("_", " ").title(), v["severity"].title(),
                v["lhs"], v["rhs"], v["difference"], v["status"]]
        for j, x in enumerate(vals, start=1):
            c = ws.cell(row=i, column=j, value=x)
            c.font = font(BLUE, bold=(j == 10))
            if j in (7, 8, 9):
                c.number_format = AMT
            if j == 10:
                c.alignment = Alignment(horizontal="center")
    v0, v1 = 5, 4 + len(vr)
    put(ws, f"D{v1 + 2}", "Passed"); put(ws, f"J{v1 + 2}", f"=COUNTIF(J{v0}:J{v1},\"PASS\")", bold=True, align="center")
    put(ws, f"D{v1 + 3}", "Failed (ERROR severity)"); put(ws, f"J{v1 + 3}", f"=COUNTIF(J{v0}:J{v1},\"FAIL\")", bold=True, align="center")
    put(ws, f"D{v1 + 4}", "Warnings to explain"); put(ws, f"J{v1 + 4}", f"=COUNTIF(J{v0}:J{v1},\"WARN\")", bold=True, align="center")
    put(ws, f"D{v1 + 5}", "Not run"); put(ws, f"J{v1 + 5}", f"=COUNTIF(J{v0}:J{v1},\"NOT_RUN\")", bold=True, align="center")
    put(ws, f"D{v1 + 7}", "Explanation of warning V-CAS-03 (31 Dec 2026): total equity moved by 30,000 less than profit for the quarter because "
                          "Demo Bank (Cascadia) Ltd paid a dividend of 30,000 out of retained earnings in Q4. The rule is working as intended.",
        MUTED, italic=True)
    val_cells = (f"Validations!$J${v1 + 2}", f"Validations!$J${v1 + 3}", f"Validations!$J${v1 + 4}")
    for i, w in enumerate([12, 10, 11, 74, 14, 10, 15, 15, 13, 10], start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A5"

    # ---- controls and tests
    ws = wb.create_sheet("Controls")
    ws.sheet_properties.tabColor = NAVY
    ws.sheet_view.showGridLines = False
    put(ws, "A1", "Structural controls and test evidence", bold=True, size=14, color=NAVY)
    put(ws, "A2", "Structural controls are identical for every jurisdiction: is the metadata complete, and is each form faithful to the ledger?", color=MUTED)
    header(ws, 4, ["Period", "Control", "What it checks", "Exceptions", "Status", "Detail"], height=24)
    cr = q("SELECT * FROM rep_control_result ORDER BY period_end DESC, control_id")
    for i, c in enumerate(cr, start=5):
        for j, x in enumerate([c["period_end"], c["control_id"], c["control_name"], c["exceptions"], c["status"], c["detail"]], start=1):
            cell = ws.cell(row=i, column=j, value=x)
            cell.font = font(BLUE, bold=(j == 5))
            if j in (4, 5):
                cell.alignment = Alignment(horizontal="center")
    c0, c1 = 5, 4 + len(cr)
    put(ws, f"C{c1 + 2}", "Structural controls passed"); put(ws, f"E{c1 + 2}", f"=COUNTIF(E{c0}:E{c1},\"PASS\")", bold=True, align="center")
    put(ws, f"C{c1 + 3}", "Structural controls failed"); put(ws, f"E{c1 + 3}", f"=COUNTA(E{c0}:E{c1})-E{c1 + 2}", bold=True, align="center")
    ctl_cells = (f"Controls!$E${c1 + 2}", f"Controls!$E${c1 + 3}")
    r = c1 + 6
    put(ws, f"A{r}", "Negative tests: an error is planted and the control must catch it (src/run_control_tests.py)", bold=True, size=11, color=NAVY)
    header(ws, r + 1, ["Test", "", "Planted error", "", "Result", "What the controls reported"], height=24)
    tests = list(csv.DictReader(open(OUT / "control_test_results.csv", newline="", encoding="utf-8")))
    for i, t in enumerate(tests, start=r + 2):
        put(ws, f"A{i}", t["test_id"], BLUE); put(ws, f"C{i}", t["planted_error"], BLUE)
        put(ws, f"E{i}", t["result"], BLUE, bold=True, align="center"); put(ws, f"F{i}", t["observed"] + (" | " + t["evidence"] if t["evidence"] else ""), BLUE)
    t0, t1 = r + 2, r + 1 + len(tests)
    put(ws, f"C{t1 + 2}", "Negative tests passed"); put(ws, f"E{t1 + 2}", f"=COUNTIF(E{t0}:E{t1},\"PASS\")", bold=True, align="center")
    put(ws, f"C{t1 + 3}", "Negative tests run"); put(ws, f"E{t1 + 3}", f"=COUNTA(E{t0}:E{t1})", bold=True, align="center")
    test_cells = (f"Controls!$E${t1 + 2}", f"Controls!$E${t1 + 3}")
    for rng in (f"E{c0}:E{c1}", f"E{t0}:E{t1}"):
        ws.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=['"PASS"'], fill=fill("DDF0DD")))
        ws.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=['"FAIL"'], fill=fill("F8D0D0")))
    wb["Validations"].conditional_formatting.add(f"J{v0}:J{v1}", CellIsRule(operator="equal", formula=['"PASS"'], fill=fill("DDF0DD")))
    wb["Validations"].conditional_formatting.add(f"J{v0}:J{v1}", CellIsRule(operator="equal", formula=['"FAIL"'], fill=fill("F8D0D0")))
    wb["Validations"].conditional_formatting.add(f"J{v0}:J{v1}", FormulaRule(formula=[f'OR(J{v0}="WARN",J{v0}="NOT_RUN")'], fill=fill("FCE4B8")))
    for i, w in enumerate([12, 9, 78, 11, 9, 110], start=1):
        ws.column_dimensions[get_column_letter(i)].width = w

    # ---- mapping in force
    ws = wb.create_sheet("Mapping")
    ws.sheet_properties.tabColor = NAVY
    ws.sheet_view.showGridLines = False
    put(ws, "A1", "Line mapping: which ledger accounts feed which form line", bold=True, size=14, color=NAVY)
    put(ws, "A2", f"Metadata release {release}. All rows, including rows that are no longer in force (see Valid to). Empty criterion = any value.", color=MUTED)
    header(ws, 4, ["Report", "Item", "Description", "Account from", "Account to", "Counterparty sector", "Valid from", "Valid to", "Change reference", "Mapping id"], height=28)
    mp = q("""SELECT m.*, (SELECT l.line_label FROM report_line l WHERE l.report_code = m.report_code AND l.line_code = m.line_code
                            ORDER BY l.valid_from DESC LIMIT 1) AS label,
                     (SELECT l.line_order FROM report_line l WHERE l.report_code = m.report_code AND l.line_code = m.line_code
                            ORDER BY l.valid_from DESC LIMIT 1) AS line_order
              FROM line_mapping m ORDER BY m.report_code, line_order, m.valid_from, m.mapping_id""")
    for i, m in enumerate(mp, start=5):
        for j, x in enumerate([m["report_code"], m["line_code"], m["label"], m["account_from"], m["account_to"], m["counterparty_sector"] or "",
                               m["valid_from"], m["valid_to"] or "", m["change_ref"], m["mapping_id"]], start=1):
            ws.cell(row=i, column=j, value=x).font = font(BLUE)
    ws.conditional_formatting.add(f"A5:J{4 + len(mp)}", FormulaRule(formula=['$I5="CR-001"'], fill=fill("DCEBFA")))
    ws.conditional_formatting.add(f"A5:J{4 + len(mp)}", FormulaRule(formula=['$H5<>""'], font=Font(name=FONT, color="8C8C8C", italic=True)))
    for i, w in enumerate([10, 8, 66, 13, 12, 19, 12, 12, 26, 20], start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A5"

    # ---- cover
    ws = cover
    ws.sheet_view.showGridLines = False
    put(ws, "B2", "Regulatory Returns Pack - one ledger, three jurisdictions", bold=True, size=18, color=NAVY)
    put(ws, "B3", "Demo Bank (fictional). Jurisdictions, regulators and forms are invented; all figures are synthetic.", color=MUTED, size=11)
    put(ws, "B4", f"Position as at {datetime.strptime(PERIOD, '%Y-%m-%d'):%d %B %Y}  |  Metadata release {release}  |  Thousands of local currency", color=MUTED)
    header(ws, 6, ["Jurisdiction", "Return", "Sheet", "Layout", "Total assets\nper return", "Total liabilities and\nequity per return",
                   "Profit after tax\nper return", "Totals agree with\nthe engine"], col=2, height=40)
    by_j: dict[str, dict] = {}
    for s in summary:
        by_j.setdefault(s["rep"]["jurisdiction_code"], {})[s["rep"]["statement_type"]] = s
    r = 7
    for jc, pair in by_j.items():
        for st in ("BS", "PL"):
            s = pair[st]
            rep = s["rep"]
            put(ws, f"B{r}", rep["jurisdiction_name"] if st == "BS" else "", bold=True)
            put(ws, f"C{r}", f"{rep['form_reference']} {rep['report_name']}")
            put(ws, f"D{r}", rep["report_code"])
            put(ws, f"E{r}", rep["layout_note"], color=MUTED)
            if st == "BS":
                put(ws, f"F{r}", "=" + s["tags"]["TOTAL_ASSETS"], GREEN, fmt=AMT)
                put(ws, f"G{r}", "=" + s["tags"]["TOTAL_LIAB_EQUITY"], GREEN, fmt=AMT)
            else:
                put(ws, f"H{r}", "=" + s["tags"]["NET_PROFIT"], GREEN, fmt=AMT)
            put(ws, f"I{r}", f"=IF(COUNTIF({s['check_range']},\"CHECK\")=0,\"Yes\",\"No\")", GREEN, align="center", bold=True)
            r += 1
    r += 1
    put(ws, f"B{r}", "Assurance", bold=True, size=11, color=NAVY)
    put(ws, f"B{r + 1}", "Structural controls"); put(ws, f"D{r + 1}", f"={ctl_cells[0]}&\" passed, \"&{ctl_cells[1]}&\" failed (7 controls x 2 periods)\"", GREEN)
    put(ws, f"B{r + 2}", "Validation rules"); put(ws, f"D{r + 2}", f"={val_cells[0]}&\" passed, \"&{val_cells[1]}&\" failed, \"&{val_cells[2]}&\" warning to explain\"", GREEN)
    put(ws, f"B{r + 3}", "Negative tests"); put(ws, f"D{r + 3}", f"={test_cells[0]}&\" of \"&{test_cells[1]}&\" passed: each planted error was caught by the expected control\"", GREEN)
    reg = list(csv.DictReader(open(OUT / "regression_test_results.csv", newline="", encoding="utf-8")))
    reg_pass = sum(t["result"] == "PASS" for t in reg)
    put(ws, f"B{r + 4}", "Change request CR-001")
    put(ws, f"D{r + 4}", f"{reg_pass} of {len(reg)} regression tests passed (change_request/CR-001/04_Regression_Test_Report.md)", BLUE)
    r += 6
    put(ws, f"B{r}", "What to look at", bold=True, size=11, color=NAVY)
    notes = [
        ("AST-BS / BOR-BS / CAS-BS", "The same ledger design rendered three ways: residency columns, currency columns with liabilities first, counterparty-sector rows."),
        ("BOR-BS items A.6.1 to A.6.4", "Added by change request CR-001 with 24 new metadata rows and no SQL change. A.6 and total assets are unchanged."),
        ("Mapping", "The rows that drive everything. CR-001 rows are shaded; closed rows are greyed."),
        ("Validations", "Each regulator's cross-checks, held as data. One warning is expected and explained."),
        ("Controls", "Completeness and reconciliation controls, and the negative tests that prove they fire."),
    ]
    for i, (a, b) in enumerate(notes):
        put(ws, f"B{r + 1 + i}", a, bold=True); put(ws, f"D{r + 1 + i}", b)
    r += len(notes) + 2
    put(ws, f"B{r}", "Colours on the return sheets: blue = engine value, black bold = Excel formula, green = formula that pulls from another sheet.", color=MUTED, italic=True)
    for col, w in {"A": 2, "B": 16, "C": 62, "D": 11, "E": 96, "F": 16, "G": 20, "H": 16, "I": 17}.items():
        ws.column_dimensions[col].width = w

    order = ["Cover"] + [s["rep"]["report_code"] for s in summary] + ["Validations", "Controls", "Mapping", "d_cells"]
    wb._sheets = [wb[n] for n in order]
    wb.active = 0
    wb.save(OUT / "Regulatory_Returns_Pack.xlsx")
    conn.close()
    print("written output/Regulatory_Returns_Pack.xlsx")


if __name__ == "__main__":
    main()
