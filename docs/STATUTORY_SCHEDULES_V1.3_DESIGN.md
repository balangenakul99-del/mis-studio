# MIS Studio v1.3 — GST, PF, ESIC and PT Schedule Design

Status: implementation contract for the v1.3 development branch  
Base schema: `MIS_CLIENT_INPUT_V1`  
Target template version: `1.3`

## 1. Scope

Add 13 optional/conditional statutory schedules without changing the existing 24 schedules or their row layouts:

- GST: `GST_Books_Not_2B`, `GST_2B_Not_Books`, `GST_1_vs_3B`, `GST_Credit_Ledger`, `GST_2B_Amount_Mismatch`, `GST_RCM_Invoice`, `GST_RCM_Pending`, `GST_GSTIN_Master`
- PF: `PF_Contribution`, `PF_Short_NonDeduction`
- ESIC: `ESIC_Contribution`, `ESIC_Short_NonDeduction`
- PT: `PT_NonDeduction`

## 2. Statutory schedule layout

For each of the 13 schedules:

- Row 1: title.
- Row 2: legend / instructions.
- Row 4: illustrative example; never import.
- Row 6: exact column headings.
- Rows 7–306: client data.
- Client input columns are yellow.
- Formula/check columns are grey and must not be treated as client-entered source inputs.
- Final three columns are `Auditor's Observation`, `Auditee's Comment`, and `Status`.
- Status is restricted to `Pending` or `Solved`.
- A check result of `Review` is a review prompt, not a finding of statutory non-compliance.

## 3. Exact column contract

### GST

| Sheet | Client input columns | Check columns |
|---|---|---|
| GST_Books_Not_2B | Invoice Date, Party Name, GSTIN, Invoice No., Taxable Value, IGST, CGST, SGST | GSTIN check: length is 15 |
| GST_2B_Not_Books | Invoice Date, Party Name, GSTIN, Invoice No., Taxable Value, IGST, CGST, SGST | GSTIN check: length is 15 |
| GST_1_vs_3B | Month, GSTR-1 IGST, GSTR-1 CGST, GSTR-1 SGST, GSTR-3B IGST, GSTR-3B CGST, GSTR-3B SGST | Difference: total GSTR-1 less total GSTR-3B; Check: Review if above tolerance |
| GST_Credit_Ledger | Month, Source (Portal/Books), Tax Head (IGST/CGST/SGST), Opening, Addition, Utilisation | Closing = Opening + Addition - Utilisation; Books less Portal closing (on Books rows) |
| GST_2B_Amount_Mismatch | Invoice Date, Party Name, GSTIN, Invoice No., Books Invoice Value, Books CGST, Books SGST, Books IGST, Portal Invoice Value, Portal CGST, Portal SGST, Portal IGST | GST difference: books tax less portal tax; Check: Review if above tolerance |
| GST_RCM_Invoice | Invoice Date, Party Name, GSTIN, Invoice No., Invoice Value | GSTIN check: length is 15 |
| GST_RCM_Pending | Invoice Date, Party / Ledger Name, Invoice No., Gross Total | None |
| GST_GSTIN_Master | Party Name, Wrong GSTIN (blank if missing), Correct GSTIN | Check: length, missing in master, or PAN (characters 3–12) differs |

### PF / ESIC / PT

| Sheet | Client input columns | Check columns |
|---|---|---|
| PF_Contribution | Wage Month, Employee Contribution, Employer Contribution, Admin Charges, Challan Amount, Date of Payment | Due Date: 15th of following month; Challan difference; Payment check: on time/late/not paid |
| ESIC_Contribution | Wage Month, Employee Contribution, Employer Contribution, Challan Amount, Date of Payment | Due Date: 15th of following month; Challan difference; Payment check: on time/late/not paid |
| ESIC_Short_NonDeduction | Salary Month, Employee Name, Gross Amount, Type (Non-deduction/Short deduction) | None |
| PF_Short_NonDeduction | Salary Month, Employee Name, Gross Amount, Type (Non-deduction/Short deduction) | None |
| PT_NonDeduction | Salary Month, Employee Name, PT Amount Not Deducted | None |

All sheets append the audit columns in this exact order: `Auditor's Observation`, `Auditee's Comment`, `Status`.

## 4. Import contract

- Existing registers retain row 4 headers, row 5 example, and data from row 6.
- Statutory schedules use row 6 headers, ignore row 4, and import data from row 7 through row 306.
- The importer must split each statutory row into:
  - `client_inputs`: yellow client-input fields only.
  - `audit_fields`: the three final audit columns.
  - `checks`: formula/check columns; these are recomputed or independently validated and are not imported as client inputs.
- Preserve source sheet and Excel row number.
- Blank and zero remain distinct; negative numeric values are preserved.
- Invalid dates/numbers produce row-level errors without mutating raw input.
- The three audit columns are retained separately so auditor notes and auditee responses survive round-tripping.

## 5. Validation and calculation principles

- GSTIN checks should flag invalid length and malformed identifiers for review; they must not infer registration status.
- GST 1 vs 3B and 2B amount differences use the workbook's matching tolerance (default 10) and produce `Review` when the absolute difference exceeds tolerance.
- Credit ledger closing is Opening + Addition - Utilisation. Books-vs-Portal differences are reconciliation indicators only.
- PF/ESIC challan differences compare challan amount with the sum of the applicable contribution components.
- PF/ESIC due-date and payment-timing outputs are review indicators. The workbook must label them as indicative and must not treat a formula result as a legal conclusion.
- No schedule mismatch is automatically labelled a statutory violation.
- All formula/check results are independently recomputed by Python; importer must not rely on cached Excel formula values.

## 6. Workbook Instructions

- Matching tolerance is entered in `Instructions!C4`, default 10.
- The applicability register lists all 13 schedules with `Yes` / `No` status.
- Applicability is client-provided; do not infer it from entity type or name.
- Keep the existing core workbook instructions and add the statutory schedule guidance without overwriting existing instructions.

## 7. Acceptance criteria

1. Universal workbook retains the original 24 client-facing sheets and adds the 13 statutory schedules.
2. Existing sheets retain their exact headings, formulas, and row offsets.
3. Statutory sheets have headers at row 6 and import only rows 7–306.
4. Row 4 example and grey check columns are never imported as client inputs.
5. Audit observation, auditee comment, and status are preserved separately.
6. Status validation accepts only Pending or Solved.
7. Existing v1.2 importer and calculation tests continue to pass.
8. New tests cover statutory headers, row offsets, formula/check exclusion, audit-field retention, tolerance boundaries, GSTIN checks, PF/ESIC amount checks, and blank-vs-zero.
9. No real client data or credentials are added to the repository.
