# Phase 3.1 — Trial Balance Normaliser

Status: Implemented on `feature/phase3-financial-mis-engine`
Default tolerance: INR 0.01
Blank amount policy: blank debit/credit cells are zero for arithmetic; source values remain unchanged.

## Purpose

The normaliser is a pure Python domain layer between the v1.3 client workbook importer and future account mapping / statement generation. It does not change the workbook, importer, Streamlit UI, source records, or database.

## Public API

```python
from mis.financial import normalize_trial_balance

snapshot = normalize_trial_balance(
    import_result.schedules["TB_Current"],
    schedule_name="TB_Current",
    source_file_sha256=import_result.source_file_sha256,
)
```

For a comparative snapshot, pass `TB_Comparative` records and `schedule_name="TB_Comparative"`.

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

## Tests

`tests/test_tb_normalizer.py` covers balanced control totals, blank-as-zero with source preservation, explicit zero, row roll-forward mismatch, balanced grand totals hiding row errors, malformed amounts, negative values, duplicate accounts, missing names, empty TB, provenance, comparative snapshots, no profile inference and invalid tolerance.

## Deliberate non-goals

- No account classification or mapping approval.
- No financial statement generation.
- No automatic balancing, journal creation or value correction.
- No database persistence or client-data upload.
- No Streamlit UI integration in this slice.

Run the complete project suite from the repository root:

```powershell
python -m compileall -q mis tools tests app.py
python -m unittest discover -s tests -v
```
