# Phase 3 — Existing Trial Balance Contract Audit

Date: 2026-12-24
Branch: `feature/phase3-financial-mis-engine`
Scope: Read-only review of the current v1.3 workbook generator, importer, calculations, tests, app integration and Phase 3 plan.

## Executive conclusion

The existing v1.3 workbook already gives MIS Studio a useful starting point: a ledger-level Trial Balance with opening, period movement and closing debit/credit columns, explicit period metadata, a source-row-preserving importer, Decimal parsing, and a party-wise ageing contract.

**Do not replace the workbook or importer.** Build a small, separately tested Trial Balance normalisation and control layer on top of the imported records. Do not begin statement generation until that layer has clear acceptance tests.

## 1. Actual current TB data contract

Both `TB_Current` and `TB_Comparative` have these exact columns:

1. Ledger Code
2. Ledger Name
3. Primary Group
4. MIS Group
5. Opening Debit
6. Opening Credit
7. Period Debit
8. Period Credit
9. Closing Debit
10. Closing Credit

The entity profile supplies:
- Entity name and entity type
- Industry
- Accounting framework
- Financial year
- Period start date and period end date
- Comparative period end date
- Currency

The importer preserves each extracted row as:
- `source_sheet`
- `source_row`
- `values` dictionary containing the workbook columns

The import result also preserves the source file name and SHA-256 hash. This is a good provenance baseline.

## 2. Existing behaviour that should be retained

- Workbook schema/version and included/excluded sheet metadata are checked.
- Sheet headings and row positions are checked against the v1.3 contract.
- Excel dates and Decimal numeric values are parsed.
- Blank and zero are distinct at the parsing layer.
- Raw extracted values are not overwritten by calculated outputs.
- Formula outputs are recomputed independently rather than trusting cached workbook formula values.
- Ageing is party-wise with exactly seven columns and checks only that the five client-supplied buckets equal Closing Balance. No invoice-level ageing is performed.
- Source sheet and Excel row are retained for imported records.
- The source file is processed from immutable bytes and is not modified.
- Mapping suggestions remain distinct from mapping approvals.

## 3. Gaps before financial statements can be trusted

### A. TB arithmetic integrity is not yet checked

The calculation engine parses TB numeric fields, but currently does not test the basic ledger roll-forward for each row:

- Opening net = Opening Debit − Opening Credit
- Period net = Period Debit − Period Credit
- Expected closing net = Opening net + Period net
- Supplied closing net = Closing Debit − Closing Credit

The difference between expected and supplied closing net must be reported; it must never be corrected automatically.

The check must be explicit about whether the workbook's debit/credit fields represent movement totals or net balance columns. Current headers describe separate debit and credit amounts, so retain both sides and compute the net only as a derived value.

### B. Trial Balance control totals are not generated from TB rows

`Control_Totals` currently contains manually supplied totals and a recomputed difference. The importer does not yet independently generate TB debit/credit totals or compare them to the Control_Totals declarations.

The normalisation layer should calculate, separately for opening, period and closing:
- Total debit
- Total credit
- Net difference (debit less credit)
- Number of rows included
- Number of rows with missing/invalid required values

Do not treat a zero total as proof of completeness if rows are invalid or omitted.

### C. Required row-level validation is incomplete

Before normalisation, validate:
- Ledger Name is present.
- Duplicate ledger codes and duplicate normalised names are detected, but not silently merged.
- Amounts are non-negative in debit/credit columns unless the workbook contract explicitly permits signed values; a negative debit/credit should be a flagged review item, not silently converted.
- At least one side of each required balance pair is supplied where the row is otherwise populated.
- Both debit and credit being supplied on the same row is allowed only if the source contract permits gross balances; preserve both and calculate net without discarding either side.
- Empty, zero, missing and invalid remain separate states.
- Rows with malformed values cannot feed totals or statements.

Do not assume that a missing opening balance means zero. The workbook's current TB columns do not explicitly define blank-as-zero semantics. Require a deliberate contract decision or flag the row as incomplete.

### D. Comparative period metadata is underspecified

The profile currently contains only Comparative period end date. It does not explicitly capture comparative period start date. That matters for flow reports such as P&L and cash flow, even if a comparative TB is a point-in-time closing balance.

Do not silently infer comparative period start date from current period dates unless we define and document a matching-period rule. For balance sheet comparisons, compare as-of dates. For P&L comparisons, require matching start/end periods.

### E. Currency and reporting profile need stronger validation

Currency is collected but is not part of the required profile fields. The mapping database has reporting profile fields, but the current importer does not yet connect the imported profile to an approved persisted reporting profile.

Before statements:
- Validate currency code / display currency explicitly.
- Keep legal entity type separate from accounting framework and presentation profile.
- Require explicit confirmation of framework and presentation profile.
- Do not infer Schedule III division from legal entity type alone.
- Record effective dates / profile version when a reporting profile is approved.

### F. Source facts and mapping decisions must remain separate

The existing TB contains client-supplied Primary Group and MIS Group. Preserve them as source-provided labels. Do not overwrite them with canonical taxonomy or treat them as approved mapping decisions.

Each normalised row should carry:
- Original source values
- Source sheet and row
- Original ledger code/name/groups
- Parsed opening, movement and closing debit/credit values
- Derived net balances
- Validation status and finding references
- Entity, period and currency context

Mapping should be a separate joined result keyed to the entity, reporting profile and source account identity.

## 4. Recommended first implementation slice

Create a pure Python domain module (no Streamlit dependency), for example:

- `mis/financial/tb_normalizer.py`
- `tests/test_tb_normalizer.py`

It should accept the existing importer schedule shape and return a structured Trial Balance snapshot with:
- Source-preserving normalised rows
- Opening / period / closing totals
- Row-level roll-forward differences
- Duplicate account warnings
- Missing / malformed / negative-value findings
- Explicit completeness status

It should not:
- Map or approve accounts
- Generate financial statements
- Auto-balance or adjust rows
- Merge duplicate accounts
- Infer missing values as zero
- Save client data to SQLite or public GitHub

## 5. Test cases required before proceeding

1. Balanced opening, period and closing values.
2. Closing net differs from opening net plus period net.
3. Debit and credit totals balance but individual row roll-forward does not.
4. Blank opening amount remains missing, not zero.
5. Explicit zero remains zero.
6. Invalid amount blocks the row from totals.
7. Negative debit/credit input is flagged and retained for review.
8. Duplicate ledger code is flagged without merging.
9. Duplicate ledger name with different codes is flagged without merging.
10. Missing ledger name is blocking.
11. Empty TB is not reported as a valid zero-balance TB.
12. Source sheet, row, original values and source file hash remain traceable.
13. Comparative TB is treated as a separate period snapshot.
14. Currency/profile uncertainty prevents final statement status.

## 6. Ageing contract confirmation

Keep the current exact seven columns for both debtor and creditor ageing:

`Name of the Party | Closing Balance | 0-45 | 46-90 | 91-180 | 181-365 | Remaining (Oldest)`

The importer already checks that the five supplied buckets add to Closing Balance, preserves signed values, and does not derive invoice-level ageing. Retain this behaviour. Future debtor/creditor reconciliation to the TB requires an approved account mapping and should be a separate control, not a reason to recalculate the ageing buckets.

## 7. Implementation sequence after this audit

1. Add the pure Trial Balance normaliser and its tests.
2. Add independently computed TB control totals and roll-forward checks.
3. Add a synthetic end-to-end fixture from workbook import → TB normalisation.
4. Review results and freeze the normalised TB contract.
5. Only then connect the normalised snapshot to mapping suggestions and review.
6. Only approved, complete mappings may feed draft statements.

## 8. Files reviewed

- `tools/generate_client_workbook.py`
- `mis/importer/client_workbook.py`
- `mis/importer/calculations.py`
- `tests/test_client_workbook_importer.py`
- `tests/test_client_workbook_calculations.py`
- `app.py`
- `docs/CLIENT_DATA_COLLECTION_WORKBOOK_SPEC.md`
- `docs/PHASE3_FINANCIAL_MIS_PLAN.md`
- `mis/mapping/taxonomy.py`
- `mis/mapping/database.py`

This is an implementation-readiness review. No client workbook or client data was accessed or uploaded for this audit.
