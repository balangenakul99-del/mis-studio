# MIS Studio — Client Workbook Import Engine Design

Status: **Phase 2 design baseline**  
Applies to: `MIS_CLIENT_INPUT_V1`, template version `1.0`  
Implementation approach: local-first, read-only ingestion, deterministic validation

## 1. Objective

Import the standardised Client Data Collection Workbook into a canonical in-memory snapshot without modifying the source workbook or silently changing client data. The first importer release validates and extracts; it does not yet persist client records to SQLite or generate management reports.

## 2. Non-negotiable safeguards

- Open the uploaded workbook from immutable bytes in read-only mode.
- Never save changes back to the uploaded workbook.
- Preserve original values, blank-vs-zero distinctions, signs, sheet names and Excel row numbers.
- Ignore register row 5 (illustrative example); register data starts at row 6.
- Read form data from row 5 onward; Entity_Profile values are in column B.
- Do not trust cached formula results. Recompute supported calculated fields in Python from source inputs in a later calculation step.
- Do not coerce invalid numeric/date values to zero or an empty valid value. Preserve the raw value and emit an error.
- Do not balance, merge, classify, reconcile or discard rows.
- Do not infer that a missing schedule is Not Applicable. Require an explicit Data_Availability status or metadata exclusion.
- Never store or log PAN, GSTIN, employee details, bank account details, contact details or client workbook contents in diagnostics.
- No client workbook or extracted client data may be committed to public GitHub.

## 3. Input contract and structural checks

### Workbook metadata

Read the very-hidden `_MIS_METADATA` sheet and validate:
- `Schema_ID` equals `MIS_CLIENT_INPUT_V1`.
- `Template_Version` is supported (initially `1.0`).
- `Workbook_Mode` is `universal` or `custom`.
- `Included_Sheets` and `Excluded_Sheets` are parsed as explicit lists.
- A sheet cannot be both included and excluded.
- Every included sheet exists; every excluded sheet is absent.
- Mandatory sheets always exist: `Instructions`, `Entity_Profile`, `Data_Availability`, `TB_Current`, `Cash_Bank`, `Control_Totals`.

Missing, unreadable or contradictory metadata is a blocking error. Do not silently fall back to guessing a template version.

### Layout

| Sheet class | Header row | First data row | Import rule |
|---|---:|---:|---|
| Register schedules | 4 | 6 | Ignore title, note and example rows |
| Entity_Profile | 4 | 5 | Read response values from column B |
| Data_Availability | 4 | 5 | Read one schedule-status record per row |
| Control_Totals | 4 | 5 | Treat as client-entered controls; independently verify later |

Validate exact expected headings and order for each included sheet. Unknown extra visible sheets are warnings; they are not imported automatically. A missing expected column, duplicate heading or reordered heading is a blocking schema error until explicitly supported by a migration.

## 4. Data extraction model

Every imported register row carries:
- `source_file_name` (display metadata only)
- `source_file_sha256`
- `source_sheet`
- `source_row` (1-based Excel row)
- `template_version`
- `values` (raw cell values keyed by exact workbook heading)

Completely blank rows are skipped. A row containing any value, including zero, is retained. Formula cells are identified as formulas and are never treated as authoritative calculated values. Original cell values are not rewritten.

Entity profile fields are read by matching the exact field label in column A to the response in column B. Date fields are validated as dates; no date is guessed from text.

Data availability accepts only:
- `Available`
- `Not applicable`
- `Not available`

Blank or unknown statuses are errors. A schedule marked Available but absent/empty is a warning or error depending on whether the schedule is mandatory. A schedule marked Not applicable while populated is a contradiction requiring review. A schedule marked Not available while populated is also a contradiction requiring review.

## 5. Validation categories

### Blocking errors
- Unsupported schema ID or template version.
- Missing or contradictory metadata.
- Missing mandatory sheet.
- Incorrect/duplicate/missing expected headings.
- Invalid required entity profile fields or invalid reporting period dates.
- Invalid controlled Data_Availability status.
- Mandatory TB_Current or Cash_Bank schedule marked unavailable/not applicable.
- Invalid typed values in fields needed for calculation.
- A formula field overwritten with a non-formula value where the template contract requires a formula.

### Review warnings
- Unknown extra visible worksheet.
- Optional/conditional schedule marked Available but containing no data.
- Populated schedule marked Not applicable or Not available.
- Blank optional values, missing supporting schedules or unreconciled differences.
- Formula results unavailable in Excel cache (expected; Python recomputation is authoritative).
- Duplicate business keys such as invoice numbers; retain rows and flag, never auto-delete.

Warnings do not automatically become errors unless a downstream calculation requires the missing information.

## 6. Formula recomputation boundary

The importer must not depend on Excel recalculation or cached formula values. Supported formulas are recomputed from input cells using Python Decimal/date arithmetic. Initial formula catalogue:

- Salary: gross pay, net pay, employer cost.
- Debtor/creditor ageing: days overdue and exclusive signed ageing bucket allocation.
- Inventory: stock value and age in days.
- Fixed assets: closing cost, closing accumulated depreciation and net block.
- Borrowings: closing balance.
- Cash/bank: adjusted statement balance and unreconciled difference using the documented sign convention.
- Sales/purchases: invoice total.
- Budget: April–March total.
- Segments: segment result.
- GST and TDS/TCS/income-tax: difference fields.
- Control_Totals: difference field.

The Python calculation engine must preserve blank-vs-zero semantics and signed amounts. Each recomputed result records its formula/rule version and source cells. A mismatch with a nonblank client-visible formula result is a review finding, not an instruction to overwrite the workbook.

## 7. Canonical import result

The first importer returns an in-memory result with:
- workbook metadata and source hash;
- entity profile;
- schedule availability statuses;
- extracted rows grouped by canonical sheet name;
- validation findings with severity, code, sheet, row and safe message;
- import readiness status.

It does not persist data, mutate the workbook, approve account mappings or create report metrics. Persistence to SQLite is a later milestone after the extraction contract is tested.

## 8. Implementation milestones and acceptance

### M2.1 — Structural validator
- Detect schema/version/mode.
- Validate metadata and mandatory sheets.
- Validate exact headings and row offsets.
- Report missing/extra/inconsistent sheets.

### M2.2 — Read-only extraction
- Extract Entity_Profile, Data_Availability and all included registers.
- Ignore register row 5 and skip only fully blank rows.
- Preserve raw values and source row provenance.
- Retain blank and zero distinctly.

### M2.3 — Typed validation and formula recomputation
- Parse Decimal/date values without silent coercion.
- Recompute formula fields independently.
- Validate ageing bucket exclusivity and signs.
- Validate roll-forward formulas and control totals.

### M2.4 — UI integration
- Add a separate Client Workbook upload workflow.
- Show metadata, included schedules, row counts and findings before import approval.
- Keep existing Trial Balance upload workflow intact.

### M2.5 — Persistence
- Persist only after explicit user approval.
- Use SQLite transactions and idempotent import IDs.
- Preserve original file hash and row-level provenance.
- Provide backup/restore and deletion/retention controls before production use.

### Acceptance criteria for the first usable importer

1. Valid universal v1.0 workbook is recognised.
2. Valid custom v1.0 workbook imports only explicitly included schedules.
3. Register row 5 never appears in extracted records.
4. First actual register row is reported as Excel row 6.
5. Form rows start at row 5; Entity_Profile values come from column B.
6. Blank and numeric zero remain distinct.
7. Invalid numeric/date data is retained as raw input and reported, never replaced with zero.
8. Missing schedule is never silently treated as Not applicable.
9. Source sheet and source row are preserved for every record.
10. Original workbook bytes remain unchanged.
11. Formula results are recomputed in Python and are not trusted from cached workbook values.
12. No client data is written to logs, test fixtures or GitHub.
