"""
Generate the two documents that are views of the metadata:

  docs/03_Controls_Catalogue.md      structural controls and every validation rule in force
  docs/04_Mapping_Specification.md   every line of every report with its ledger mapping and formula

They are generated so that what reviewers read is what the engine runs.

Usage:  python src/build_docs.py
"""
from __future__ import annotations

import engine
from run_reports import current_release

DOCS = engine.ROOT / "docs"
OPEN = "9999-12-31"

STRUCTURAL = [
    ("S01", "Trial balance: debits equal credits for every entity", "Ledger extract is complete and internally consistent", "Stop. Return the extract to Finance."),
    ("S02", "Every account in the trial balance exists in the chart of accounts", "No account has been opened without the reporting team knowing", "Stop. Add the account to the chart and map it."),
    ("S03", "Every ledger row feeds exactly one line of each report that should contain it", "Nothing is left out of a form and nothing is counted twice. Balance-sheet forms must take every account; P&L forms every income and expense account", "Stop. Fix the mapping rows named in the detail."),
    ("S04", "Lines, mappings and formulas are consistent", "No line defined twice for the same date, no mapping to a non-data line, no formula pointing at a missing line, no empty data or total line", "Stop. Correct the metadata release."),
    ("S05", "Reported total assets equal ledger assets", "The rendered balance sheet is faithful to the ledger, whatever its layout (uses semantic tag TOTAL_ASSETS)", "Stop. Investigate with S03 detail."),
    ("S06", "Reported total liabilities and equity equal ledger liabilities, equity and current-year result", "As S05 for the other side of the balance sheet (tag TOTAL_LIAB_EQUITY)", "Stop."),
    ("S07", "Reported profit after tax equals ledger income less expenses", "The rendered P&L is faithful to the ledger (tag NET_PROFIT)", "Stop."),
]


def term_text(conn, rule_id: str, side: str) -> str:
    parts = []
    for t in conn.execute("SELECT * FROM validation_term WHERE rule_id = ? AND side = ? ORDER BY period_offset DESC, line_code, column_code", (rule_id, side)):
        sign = "−" if t["multiplier"] < 0 else ("+" if parts else "")
        when = " (previous period)" if t["period_offset"] else ""
        parts.append(f"{sign} {t['report_code']} item {t['line_code']} [{t['column_code']}]{when}".strip())
    return " ".join(parts)


def controls_catalogue(conn, release: str) -> str:
    out = [f"""# Controls Catalogue — Multi-country Template Engine

| | |
|---|---|
| Document | 03 — Controls catalogue |
| Metadata release | {release} |
| Generated from | `sql/20_controls.sql` (structural controls) and tables `validation_rule`, `validation_term` |

> Regenerate with `python src/build_docs.py`.

## 1. Two kinds of control

| | Structural controls | Validation rules |
|---|---|---|
| Question | Is the metadata complete, and is each form faithful to the ledger? | Does the form satisfy the regulator's own cross-checks? |
| Defined in | SQL, once, for all jurisdictions | Metadata rows, per jurisdiction |
| Finds lines by | Semantic tag (`TOTAL_ASSETS`, `TOTAL_LIAB_EQUITY`, `NET_PROFIT`) | Report, item and column |
| A new country needs | Nothing, apart from tagging three lines | Its own rule rows |
| Proven by | Negative tests CT-01 to CT-08 | Negative tests CT-01, CT-04, CT-07 |

## 2. Structural controls

| ID | Control | What a pass means | On failure |
|---|---|---|---|"""]
    out += [f"| {a} | {b} | {c} | {d} |" for a, b, c, d in STRUCTURAL]
    out.append("""
## 3. Validation rules

A rule states that the sum of its left-hand cells equals the sum of its right-hand cells, within a tolerance.

- **ERROR** rules block submission.
- **WARNING** rules can fail for a legitimate reason and then need a written explanation.
- A rule whose terms are not all available is reported as **NOT_RUN** (for example a prior-period rule in the first period loaded).
""")
    for j in conn.execute("SELECT * FROM jurisdiction ORDER BY jurisdiction_code"):
        out.append(f"### {j['jurisdiction_name']}\n")
        out.append("| Rule | Check | Type | Severity | Left side | = | Right side | In force | Source |\n|---|---|---|---|---|---|---|---|---|")
        for v in conn.execute("""SELECT DISTINCT vr.* FROM validation_rule vr JOIN validation_term vt ON vt.rule_id = vr.rule_id
                                 JOIN report r ON r.report_code = vt.report_code WHERE r.jurisdiction_code = ? ORDER BY vr.rule_id""",
                              (j["jurisdiction_code"],)):
            force = f"from {v['valid_from']}" + (f" to {v['valid_to']}" if v["valid_to"] else "")
            out.append(f"| {v['rule_id']} | {v['rule_name']} | {v['rule_type'].replace('_', ' ').title()} | {v['severity'].title()} | "
                       f"{term_text(conn, v['rule_id'], 'L')} | = | {term_text(conn, v['rule_id'], 'R')} | {force} | {v['source']} |")
        out.append("")
    out.append("""## 4. Limits of the validation model

The model expresses equalities between sums of cells, across reports and across two periods. It does not express
inequalities ("item A must not exceed item B"), conditional rules, or checks against external data. Those would
need an operator column on `validation_rule` and are listed in the Functional Design backlog.
""")
    return "\n".join(out)


def mapping_spec(conn, release: str) -> str:
    out = [f"""# Mapping Specification — Multi-country Template Engine

| | |
|---|---|
| Document | 04 — Mapping specification |
| Metadata release | {release} |
| Generated from | Tables `report`, `report_column`, `report_line`, `line_mapping`, `line_formula` |

> Regenerate with `python src/build_docs.py`. This is the readable form of the metadata: review this, and you have reviewed what the engine runs.

How to read it

- **Data** lines are fed by ledger accounts. "Shown as" says whether debit or credit balances appear as positive figures.
- **Total** lines are built from other lines by the formula shown.
- A mapping such as `104500 [INDIVIDUAL]` takes only the rows of that account booked against that counterparty sector.
- Rows with a "Valid to" date are no longer in force after that date and are kept so that earlier periods can be reproduced.
"""]
    for r in conn.execute("""SELECT r.*, j.jurisdiction_name, j.regulator_name FROM report r
                             JOIN jurisdiction j ON j.jurisdiction_code = r.jurisdiction_code ORDER BY r.report_code"""):
        cols = conn.execute("SELECT * FROM report_column WHERE report_code = ? ORDER BY column_order", (r["report_code"],)).fetchall()
        out.append(f"## {r['report_code']} — {r['jurisdiction_name']}: {r['form_reference']}, {r['report_name']}\n")
        out.append(f"{r['layout_note']}\n")
        out.append("Columns: " + "; ".join(
            f"**{c['column_label']}**" + (f" (residency = {c['residency_filter']})" if c["residency_filter"] else "")
            + (f" (currency = {c['currency_filter']})" if c["currency_filter"] else "") + (" (all rows)" if c["is_total"] == "Y" else "")
            for c in cols) + "\n")
        out.append("| Item | Description | Type | Shown as | Fed by ledger accounts / formula | Valid from | Valid to |\n|---|---|---|---|---|---|---|")
        for ln in conn.execute("SELECT * FROM report_line WHERE report_code = ? ORDER BY line_order, valid_from", (r["report_code"],)):
            if ln["line_type"] == "HEADER":
                src, shown = "", ""
            elif ln["line_type"] == "TOTAL":
                parts = conn.execute("""SELECT * FROM line_formula WHERE report_code = ? AND line_code = ? AND valid_from = ?
                                        ORDER BY rowid""", (r["report_code"], ln["line_code"], ln["valid_from"])).fetchall() or \
                        conn.execute("""SELECT * FROM line_formula WHERE report_code = ? AND line_code = ? ORDER BY rowid""",
                                     (r["report_code"], ln["line_code"])).fetchall()
                src = " ".join(("+ " if p["operator"] > 0 else "− ") + p["component_line_code"] for p in parts).lstrip("+ ")
                shown = ""
            else:
                maps = conn.execute("""SELECT * FROM line_mapping WHERE report_code = ? AND line_code = ?
                                         AND valid_from <= COALESCE(?, ?) AND COALESCE(valid_to, ?) >= ?
                                       ORDER BY mapping_id""",
                                    (r["report_code"], ln["line_code"], ln["valid_to"], OPEN, OPEN, ln["valid_from"])).fetchall()
                src = "; ".join((m["account_from"] if m["account_from"] == m["account_to"] else f"{m['account_from']} to {m['account_to']}")
                                + (f" [{m['counterparty_sector']}]" if m["counterparty_sector"] else "") for m in maps)
                shown = "Debit +" if ln["display_sign"] > 0 else "Credit +"
            tag = f" `{ln['semantic_tag']}`" if ln["semantic_tag"] else ""
            label = ("&nbsp;&nbsp;" * ln["indent"]) + ln["line_label"]
            out.append(f"| {ln['line_code']} | {label}{tag} | {ln['line_type'].title()} | {shown} | {src} | {ln['valid_from']} | {ln['valid_to'] or ''} |")
        out.append("")
    out.append("## Chart of accounts\n\n| Account | Name | Class | Normal side |\n|---|---|---|---|")
    out += [f"| {a['account_code']} | {a['account_name']} | {a['account_class'].title()} | {a['normal_side']} |"
            for a in conn.execute("SELECT * FROM gl_account ORDER BY account_code")]
    out.append("")
    return "\n".join(out)


def main() -> None:
    release = current_release()
    conn = engine.build(release)
    DOCS.mkdir(exist_ok=True)
    (DOCS / "03_Controls_Catalogue.md").write_text(controls_catalogue(conn, release), encoding="utf-8")
    (DOCS / "04_Mapping_Specification.md").write_text(mapping_spec(conn, release), encoding="utf-8")
    print("written docs/03_Controls_Catalogue.md, docs/04_Mapping_Specification.md")


if __name__ == "__main__":
    main()
