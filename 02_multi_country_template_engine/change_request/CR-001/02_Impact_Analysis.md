# CR-001 — Impact Analysis

| | |
|---|---|
| Change request | CR-001 |
| Trigger | Borealia Banking Commission, Circular BBC/2026/07 (mock), dated 14 October 2026 |
| Summary | Return BO-AL1 item A.6 "Loans and advances to customers" becomes the total of four new items |
| Effective | Reporting periods ending on or after 31 December 2026 |
| First submission affected | Position as at 31 December 2026 |
| Recommendation | Proceed as a metadata-only release (v1.0 → v1.1) |

## 1. What the regulator is asking for

| Paragraph | Requirement | Reading |
|---|---|---|
| 2 | A.6 reported as the total of A.6.1 to A.6.4 | Four new data lines; A.6 changes from a data line to a total |
| 2 | A.6.2 includes overdrafts to individuals; A.6.3 includes overdrafts to non-individuals | Overdrafts must be split by **who the customer is**, not by product |
| 3 | New items in all three columns, gross of provisions | Same columns as the rest of the form; provisions stay in A.7 |
| 4 | A.6 must be consistent with the previous form | The total must not move. This becomes a regression test |
| 5 | Validation: items add up to A.6 | New validation rule |
| 6 | Earlier periods on the previous form, including resubmissions | The old layout must remain reproducible after the release |
| 7 | Nothing else changes | Regression must show every other figure unchanged |

## 2. Can the data support it?

The breakdown needs two things from the ledger: the product (already given by the account) and, for overdrafts,
the customer type (given by the `counterparty_sector` dimension of the trial balance).

Position of Demo Bank – Borealia Branch at 31 December 2026, thousands of BOD:

| Ledger account | Counterparty sector | Balance | Goes to |
|---|---|---:|---|
| 104100 Residential mortgage loans | Individual | 7,734,145 | A.6.1 |
| 104200 Other personal loans | Individual | 1,662,029 | A.6.2 |
| 104500 Overdrafts | Individual | 502,957 | A.6.2 |
| 104300 Corporate term loans | Corporate | 7,676,662 | A.6.3 |
| 104300 Corporate term loans | Non-bank financial | 1,123,413 | A.6.3 |
| 104300 Corporate term loans | Government | 561,707 | A.6.3 |
| 104500 Overdrafts | Corporate | 934,066 | A.6.3 |
| 104400 Trade finance and bills | Corporate | 2,036,049 | A.6.4 |
| **Total** | | **22,231,028** | **A.6 (unchanged)** |

**Finding:** every balance has a home. No new data is needed from Finance. No new ledger account is needed.

**Data point to watch:** overdrafts are the only account split by sector. The split is only as good as the sector
coding on overdraft accounts. Recommend Finance confirms that every overdraft carries a sector (today: 100% coded,
two sectors in use).

## 3. What is affected

| Area | Affected? | Detail |
|---|---|---|
| Return BO-AL1 layout | **Yes** | 4 new lines; A.6 becomes a total |
| Return BO-AL1 mapping | **Yes** | 1 mapping row closed; 9 added |
| Return BO-AL1 formulas | **Yes** | 4 formula rows for A.6. The formula of total assets already refers to A.6 and does not change |
| Validation rules | **Yes** | 1 rule added (V-BOR-05) |
| Return BO-PL1 | No | Circular paragraph 7 |
| Astoria and Cascadia returns | No | Separate metadata; shared engine is not changing |
| Engine SQL | **No** | The engine already supports totals of totals, sector criteria and effective dating |
| Table structures | No | |
| Trial balance feed | No | Sector dimension already supplied |
| Excel output | No | Sheets are generated from metadata; the new lines appear by themselves |
| Structural controls S01 to S07 | No change to logic | S03 will confirm the new mapping is complete; S04 that the old line was end-dated |
| Historical periods | No | Effective dating keeps the old layout for periods before 31 December 2026 |

## 4. Options

| Option | Description | Assessment |
|---|---|---|
| A | Metadata release with effective dating: close the old A.6 on 30 Dec, open the new structure on 31 Dec | **Recommended.** No code. Old periods reproduce. Fully reversible |
| B | Overwrite A.6 in place | Rejected. A resubmission for September would come out on the new form, against paragraph 6 |
| C | Add a second report code for the new form | Rejected. Duplicates the 24 unchanged lines and every validation rule; two things to maintain |

## 5. Risks

| Risk | Likelihood | Effect | Mitigation |
|---|---|---|---|
| A.6 total moves because a loan row falls between the new mappings | Low | Wrong total assets; failed submission | Control S03 (each ledger row feeds exactly one line); regression RT-05 and RT-07 |
| An overdraft is booked to a sector with no mapping (for example a non-bank financial customer) | Medium over time | Run stops on S03 | Map all non-individual sectors to A.6.3 now, although only Corporate is in use |
| Old definition not end-dated, so two versions of A.6 are in force | Low | Ambiguous layout | Control S04 reports a line defined twice; negative test CT-08 |
| Release applied early and September is rerun | Medium | September must stay on the old form | Effective dating; regression RT-02; negative test CT-09 |
| Sector miscoding on overdrafts shifts balances between A.6.2 and A.6.3 | Medium | Wrong split, correct total | Outside this change. Raised with Finance as a data-quality item |

## 6. Effort and plan

| Step | Owner | Output |
|---|---|---|
| Impact analysis | Business analyst | This document |
| Design update | Business analyst | `03_Design_Update.md` |
| Metadata release script | Business analyst / developer | `cr001_metadata_release.sql` (7 statements) |
| Regression test | Tester | `04_Regression_Test_Report.md` |
| Negative tests rerun | Tester | `output/control_test_results.csv` |
| Release note and sign-off | Business analyst, Head of Regulatory Reporting | `05_Release_Note.md` |

No development of engine code is required.

## 7. Open questions put to the regulator's helpdesk

| # | Question | Working assumption until answered |
|---|---|---|
| 1 | Do loans to government bodies and non-bank financial institutions belong in A.6.3? | Yes: "all customers other than individuals" |
| 2 | Are overdrafts of sole proprietors "individuals"? | Follow the ledger's sector coding |
| 3 | Are comparatives required for September on the new form? | No: paragraph 6 |
