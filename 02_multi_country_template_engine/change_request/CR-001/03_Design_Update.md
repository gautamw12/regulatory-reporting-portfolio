# CR-001 — Design Update

| | |
|---|---|
| Change request | CR-001 |
| Updates | Functional Design (docs/01) section 4, Mapping Specification (docs/04, regenerated), Controls Catalogue (docs/03, regenerated) |
| Release | Metadata v1.0 → v1.1 |
| Implementation | `cr001_metadata_release.sql` |

## 1. Design principle

The change is expressed entirely as rows with validity dates. Nothing is deleted or overwritten:

- the old definition of A.6 is **closed** on 2026-12-30;
- the new definition is **opened** on 2026-12-31.

The engine picks, for each period end, the rows whose validity covers that date. A rerun of September therefore
renders the old form; December renders the new one.

## 2. Layout: `report_line`

| Action | Item | Type | Order | Indent | Valid from | Valid to |
|---|---|---|---:|---:|---|---|
| Close | A.6 Loans and advances to customers | Data | 210 | 1 | 2026-01-01 | **2026-12-30** |
| Add | A.6 Loans and advances to customers | **Total** | 210 | 1 | 2026-12-31 | open |
| Add | A.6.1 Residential mortgage loans | Data | 211 | 2 | 2026-12-31 | open |
| Add | A.6.2 Other loans and advances to individuals | Data | 212 | 2 | 2026-12-31 | open |
| Add | A.6.3 Loans and advances to corporates and other non-individual customers | Data | 213 | 2 | 2026-12-31 | open |
| Add | A.6.4 Trade finance and trade bills | Data | 214 | 2 | 2026-12-31 | open |

Line orders 211 to 214 sit in the gap between A.6 (210) and A.7 (220). Orders were allocated in tens for this
reason; no other line is renumbered.

## 3. Mapping: `line_mapping`

| Action | Mapping | Item | Accounts | Counterparty sector | Valid |
|---|---|---|---|---|---|
| Close | M-BOR-BS-016 | A.6 | 104100 to 104500 | any | to 2026-12-30 |
| Add | M-BOR-BS-CR001-01 | A.6.1 | 104100 | any | from 2026-12-31 |
| Add | M-BOR-BS-CR001-02 | A.6.2 | 104200 | any | from 2026-12-31 |
| Add | M-BOR-BS-CR001-03 | A.6.2 | 104500 | INDIVIDUAL | from 2026-12-31 |
| Add | M-BOR-BS-CR001-04 | A.6.3 | 104300 | any | from 2026-12-31 |
| Add | M-BOR-BS-CR001-05 | A.6.3 | 104500 | CORPORATE | from 2026-12-31 |
| Add | M-BOR-BS-CR001-06 | A.6.3 | 104500 | NON_BANK_FI | from 2026-12-31 |
| Add | M-BOR-BS-CR001-07 | A.6.3 | 104500 | GOVERNMENT | from 2026-12-31 |
| Add | M-BOR-BS-CR001-08 | A.6.3 | 104500 | BANK | from 2026-12-31 |
| Add | M-BOR-BS-CR001-09 | A.6.4 | 104400 | any | from 2026-12-31 |

Design notes

- **Overdrafts are mapped by sector.** This is the first Borealia mapping that uses the sector criterion. The engine
  already supports it (Cascadia's layout is built on it), so no engine change is needed.
- **Defensive rows 06 to 08.** Only Individual and Corporate overdrafts exist today. The mapping criterion is an
  equality, so "everything except individuals" needs one row per sector. Three sectors with no balances are mapped
  now; otherwise the first such overdraft would stop the run on control S03.
- **Sectors NA and CENTRAL_BANK are deliberately not mapped.** An overdraft with no sector, or to a central bank, is a data error and should stop the run.

## 4. Formula: `line_formula`

| Action | Total | Components | Valid from |
|---|---|---|---|
| Add | A.6 | + A.6.1 + A.6.2 + A.6.3 + A.6.4 | 2026-12-31 |
| No change | A.T Total assets | + A.1 … + A.6 … + A.9 | 2026-01-01 |

A.T refers to A.6 by item number. Before the change A.6 is a data line; after it, a total. The engine expands
formulas down to data lines at run time, so A.T needs no edit and its value cannot change as long as A.6's does not.

## 5. Validation: `validation_rule`, `validation_term`

| Action | Rule | Statement | Severity | Valid from |
|---|---|---|---|---|
| Add | V-BOR-05 | A.6.1 + A.6.2 + A.6.3 + A.6.4 = A.6 (Total column) | Error | 2026-12-31 |

The rule is satisfied by construction today, because A.6 is computed from the four items. It is still loaded,
because it is the regulator's check and it protects against a later edit to the formula or mapping.

## 6. What does not change

| Component | Evidence |
|---|---|
| `sql/10_engine.sql`, `sql/20_controls.sql`, `sql/00_schema.sql` | Regression RT-01 records the script hashes; the release script contains INSERT and UPDATE only |
| Excel generator | Sheets are built from metadata. The new lines appear on sheet BOR-BS with no code change |
| Astoria and Cascadia metadata | Regression RT-03: zero cells differ |

## 7. Test approach

| Question | Test |
|---|---|
| Did anything move before the effective date? | RT-02 |
| Did anything move in other jurisdictions or in BO-PL1? | RT-03, RT-04 |
| Did any existing cell of BO-AL1 move, including A.6 and total assets? | RT-05 |
| Are the only new cells the four new items? | RT-06 |
| Do the items add up, in every column? | RT-07 |
| Is each item right, checked against the ledger without the engine? | RT-08 |
| Do the structural controls still pass? | RT-09 |
| Are existing validations unaffected, and does the new one run only from the effective date? | RT-10 |
| Is every loan row mapped once? | RT-11 |
| Does the exported release reproduce the result? | RT-12 |
| If the old line had not been closed, would we know? | Negative test CT-08 |
| If September is rerun after the release, does it come out on the old form? | Negative test CT-09 |

## 8. Rollback

Delete the rows with `valid_from = '2026-12-31'` on `BOR-BS` item A.6 and its sub-items and the rows with
`change_ref = 'CR-001'`, delete rule V-BOR-05 and its terms, and set `valid_to` back to empty on the two closed
rows. Or reload metadata release v1.0, which is kept unchanged in `metadata/v1.0/`.
