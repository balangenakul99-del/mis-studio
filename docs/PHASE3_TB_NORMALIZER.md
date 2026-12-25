# Phase 3.1 — Trial Balance Normaliser and Workbook Integration

Status: Implemented on `feature/phase3-financial-mis-engine`
Default tolerance: INR 0.01
Blank amount policy: blank debit/credit cells are zero for arithmetic; source values remain unchanged.

## Purpose

The normaliser is a source-preserving Python domain layer between the v1.3 client workbook importer and future account mapping / statement generation. The application adapter connects the importer's current and comparative Trial Balance schedules to independent snapshots, and the Streamlit client-workbook flow displays their integrity controls and row-level findings.

It does not change the uploaded workbook, approve account mappings, persist client data, create journals, balance the Trial Balance or infer statutory conclusions.

## Public APIs

Direct normalisation:

```python
from mis.financial import normalize_trial_balance

snapshot = normalize_trial_balance(
    import_result.schedules["TB_Current"],
    schedule_name="TB_Current",
    source_file_sha256=import_result.source_file_sha256,
)
```

Client-workbook integration:

```python
from mis.financial import normalize_client_workbook_trial_balances

snapshots = normalize_client_workbook_trial_balances(import_result)
current = snapshots.current
comparative = snapshots.comparative
```

The adapter returns separate current and comparative snapshots. It does not invent a comparative period when no comparative rows are supplied. The Streamlit client-workbook screen invokes this adapter only after the importer reports that the workbook is structurally and typographically ready.

## Streamlit behaviour

After a successful client-workbook validation, the application displays for each available Trial Balance snapshot:

- Normaliser status, valid ledger row count and excluded row count.
- Opening, period and closing debit/credit totals, net debit difference and balanced-within-tolerance indicator.
- Source workbook SHA-256 and source sheet / Excel row provenance.
- Normaliser findings, including malformed amounts, missing ledger names, duplicates, negative amounts, row roll-forward differences and unbalanced controls.
- Normalised ledger rows with source values and calculated opening/period/closing nets.

A structurally invalid client workbook is blocked from financial normalisation. An incomplete current-period snapshot blocks downstream mapping and statement generation. A review snapshot remains review-only; it is not an approved Trial Balance. A missing comparative snapshot is shown as unavailable rather than inferred.

## Amount semantics

- `None`, empty strings and whitespace-only amount cells are interpreted as Decimal zero for arithmetic.
- The original values are copied into `NormalizedTBRow.source_values`; a blank remains blank there.
- Explicit zero remains the original zero value in `source_values`.
- Non-blank invalid values create a blocking error and exclude that row from aggregate totals.
- Negative debit/credit values are retained exactly as parsed and create a review warning. They are never silently converted to positive amounts.

## Derived calculations

For each accepted row:

- Opening net = opening debit − opening credit
- Period net = period debit − period credit
- Expected closing net = opening net + period net
- Supplied closing net = closing debit − closing credit
- Roll-forward difference = supplied closing net − expected closing net

No value is adjusted or balanced.

For opening, period and closing separately, the snapshot also returns total debit, total credit, net debit difference, included row count and a balanced flag. The default tolerance is one paisa (₹0.01).

## Findings and readiness

Blocking errors:
- `TB_LEDGER_NAME_MISSING`
- `TB_AMOUNT_INVALID`
- `TB_EMPTY_OR_NO_VALID_ROWS`

Review warnings:
- `TB_NEGATIVE_AMOUNT_REVIEW`
- `TB_DUPLICATE_LEDGER_CODE`
- `TB_DUPLICATE_LEDGER_NAME`
- `TB_ROW_ROLLFORWARD_MISMATCH`
- `TB_OPENING_CONTROL_UNBALANCED`
- `TB_PERIOD_CONTROL_UNBALANCED`
- `TB_CLOSING_CONTROL_UNBALANCED`

Statuses:
- `ready`: no findings
- `review`: warnings exist, no blocking errors
- `incomplete`: one or more blocking errors

Duplicate accounts are never merged. Invalid or missing-name rows are excluded from totals and counted in `excluded_row_count`. A blank-only or empty TB is not accepted as a valid zero-balance TB.

## Provenance

Each normalised row retains source sheet, source row, source values, ledger code/name, and source group labels. The snapshot can retain the source workbook SHA-256 supplied by the importer. The normaliser does not infer currency, accounting framework, legal entity type or presentation profile.

## Automated tests

- `tests/test_tb_normalizer.py` covers arithmetic, blank-versus-zero preservation, invalid values, negative values, duplicate accounts, missing names, empty TB, provenance, comparative snapshots and tolerance.
- `tests/test_client_workbook_tb_integration.py` covers separate current/comparative snapshots, source provenance, source hash preservation and the absence of an invented comparative snapshot.
- The GitHub Actions `Python tests` workflow compiles the project, runs the full unittest suite, generates the v1.3 workbook and runs workbook QA.

## Deliberate non-goals

- No account classification or mapping approval.
- No financial statement generation.
- No automatic balancing, journal creation or value correction.
- No database persistence or client-data upload.
- No inference of missing comparative data, currency, accounting framework or reporting profile.
