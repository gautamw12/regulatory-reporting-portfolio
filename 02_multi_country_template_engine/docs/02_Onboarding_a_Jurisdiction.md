# Onboarding a Jurisdiction

| | |
|---|---|
| Document | 02 — How to add a country to the template engine |
| Audience | Business analysts in regulatory reporting |
| Principle | A new country is a set of rows. If you find yourself opening `10_engine.sql`, stop and read section 6 |

## 1. What it takes

Rows in force at 31 December 2026 for the three jurisdictions already loaded:

| Jurisdiction | Reports | Columns | Lines | Mapping rows | Formula rows | Validation rules |
|---|---:|---:|---:|---:|---:|---:|
| Astoria | 2 | 4 | 48 | 32 | 42 | 5 |
| Borealia | 2 | 4 | 46 | 39 | 41 | 5 |
| Cascadia | 2 | 2 | 52 | 40 | 46 | 3 |

A balance sheet and a P&L for a new country come to roughly 130 to 150 rows. No SQL.

## 2. Steps

| # | Step | Table | Notes |
|---|---|---|---|
| 1 | Read the form and its completion instructions | — | Mark every line as heading, data or total. Note the columns and what distinguishes them |
| 2 | Check the ledger can supply every breakdown | — | Each column and each "of which" needs a ledger dimension. If one is missing, raise a data requirement with Finance before anything else |
| 3 | Register the jurisdiction and entity | `jurisdiction`, `entity` | |
| 4 | Register each form | `report` | `statement_type` BS or PL decides which accounts must be fully mapped |
| 5 | Define the columns | `report_column` | One row per column; set the dimension filter; mark the total column |
| 6 | Define the lines | `report_line` | Use the regulator's item numbers. Allocate `line_order` in tens so later insertions do not renumber. Set `display_sign`: +1 for asset and expense lines, −1 for liability, equity and income lines |
| 7 | Tag three lines | `report_line.semantic_tag` | `TOTAL_ASSETS`, `TOTAL_LIAB_EQUITY`, `NET_PROFIT`. This switches on controls S05 to S07 |
| 8 | Map the ledger to data lines | `line_mapping` | Walk the chart of accounts top to bottom and give every account a home. Map the whole P&L range (400000 to 599999) to the balance sheet's current-year profit line |
| 9 | Define totals | `line_formula` | Components by item number with +1 or −1. Totals may use totals |
| 10 | Load the regulator's validations | `validation_rule`, `validation_term` | At minimum: balance-sheet identity; column additivity; balance-sheet profit equals P&L profit |
| 11 | Run the engine and read the controls | — | S03 and S04 will list every gap. Iterate until both pass |
| 12 | Tie out | — | S05 to S07 pass. Then agree the rendered form line by line with a manually prepared return for one period |

## 3. Worked example

`src/run_control_tests.py`, test CT-10, onboards a fourth jurisdiction, **Deltora**, with a condensed
eight-line balance sheet:

| Table | Rows inserted |
|---|---:|
| `jurisdiction`, `entity` | 2 |
| `report`, `report_column` | 2 |
| `report_line` | 8 |
| `line_mapping` | 6 |
| `line_formula` | 6 |
| `validation_rule`, `validation_term` | 3 |
| **Total** | **27** |

The test then runs the unchanged engine and confirms that every structural control passes and that Deltora's
total assets equal the same ledger rendered in the Cascadia layout.

## 4. Reading the controls while you build

| Control says | It means | Do this |
|---|---|---|
| S03: `XXX-BS 103300/CORPORATE unmapped` | No mapping row catches that account and sector | Add or widen a mapping row |
| S03: `... mapped 2 times` | Two mapping rows overlap | Narrow one of them |
| S04: `... is a data line with no mapping` | A line will always show zero | Map it, or confirm the bank has no such business and record that |
| S04: `... is a total with no formula` | A total will always show zero | Add formula rows |
| S04: `... formula references ...` | Component item does not exist or is a heading | Fix the item number |
| S05 fails, S03 passes | Mapping is complete but a formula omits a line, or a sign is wrong | Check the total-assets formula and `display_sign` |
| A validation rule fails, structural controls pass | The form is internally inconsistent in the regulator's terms | Usually a formula; occasionally a genuine reporting issue |

## 5. Common traps

- **Contra accounts.** Allowances and accumulated depreciation are credit balances inside the assets. Give the
  line `display_sign` +1 and add it in the formula; it arrives negative.
- **Capital inside liabilities.** Some forms (Borealia here) put capital and reserves within "total liabilities".
  Tag that line `TOTAL_LIAB_EQUITY`.
- **Expenses shown as positive.** Give expense lines `display_sign` +1 and subtract them in the formula.
- **"Of which" lines.** If the regulator asks for a line and then some of its parts, make the line a total of
  data lines that partition it. If the parts do not cover the whole, add a residual "other" data line; otherwise
  S03 will report the remainder as unmapped.
- **Dimension gaps.** A row booked to a sector you did not expect is unmapped. That is the control working.
  Decide whether to map it or to send it back as a booking error.

## 6. When rows are not enough

| Situation | Why metadata cannot do it | What is needed |
|---|---|---|
| The form needs a breakdown the ledger does not carry (for example by remaining maturity) | Mapping can only select on dimensions that exist | New ledger dimension; new filter column in `report_column` and `line_mapping` (backlog T-03) |
| A line is defined by exclusion across many values | Criteria are equalities | Several rows today; sector groups later (T-01) |
| A validation is an inequality | Rules are equalities | Operator on rules (T-02) |
| The form reports averages or flows | The ledger holds balances | New measure (T-05) |

Each of these is an engine or data change that then serves every jurisdiction, not a per-country program.
