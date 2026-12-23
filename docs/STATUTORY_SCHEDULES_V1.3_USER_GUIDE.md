# MIS Studio v1.3 — GST, PF, ESIC and PT schedules

The v1.3 client workbook adds 13 conditional statutory schedules. The core financial schedules are unchanged.

## Before filling the schedules

1. Open the Instructions sheet.
2. Enter the matching tolerance in C4 (default: 10).
3. For each statutory schedule listed in A8:C20, select Yes or No under Applicable?.
4. In Data_Availability, mark each applicable schedule Available and each non-applicable schedule Not applicable.
5. Enter source information only in yellow columns. Grey columns contain formulas/checks. The final three columns are for auditor observation, auditee comment and status.

A Review result is an examination prompt. It is not, by itself, proof of an error, ineligible credit, short payment or statutory violation.

## Row layout

- Row 1: title
- Row 2: instructions and legend
- Row 4: example marker (ignore; never imported)
- Row 6: headings
- Rows 7–306: data
- Last three columns: Auditor's Observation, Auditee's Comment, Status (Pending/Solved)

The importer reads only yellow client-input columns as source data. Grey check columns are recalculated independently in Python. Auditor/auditee notes and status are preserved separately.

## GST schedules

| Schedule | Purpose / check |
|---|---|
| GST_Books_Not_2B | Invoices in books but absent from GSTR-2B; GSTIN length review |
| GST_2B_Not_Books | Invoices in GSTR-2B but absent from books; GSTIN length review |
| GST_1_vs_3B | Difference between total GSTR-1 and GSTR-3B IGST/CGST/SGST; Review when absolute difference exceeds C4 |
| GST_Credit_Ledger | Closing credit = opening + addition - utilisation; Books closing less Portal closing for matching month and tax head |
| GST_2B_Amount_Mismatch | Books tax less portal tax; Review when absolute difference exceeds C4 |
| GST_RCM_Invoice | Reverse-charge invoice list and GSTIN length review |
| GST_RCM_Pending | Reverse-charge items pending accounting |
| GST_GSTIN_Master | GSTIN length, missing master GSTIN and PAN portion comparison |

The GSTIN check validates length and selected PAN consistency only. It does not verify registration status or confirm that a GSTIN is active.

## PF and ESIC schedules

- PF_Contribution and ESIC_Contribution compare challan amount with the contribution components.
- The due-date column shows the 15th of the month following the entered Wage Month.
- Payment status is shown as On time, Late or Not paid by comparing the entered payment date with that indicative date.
- Enter Wage Month as an actual Excel date; the cell displays MMM-YYYY.
- Due-date results are indicative. Verify current law, notifications, extensions, holidays and case-specific applicability before concluding that a payment was late.

PF_Short_NonDeduction and ESIC_Short_NonDeduction record employee-wise gross amount and whether the observation is non-deduction or short deduction.

## Professional Tax

PT_NonDeduction records employee-wise salary month, employee name and PT amount not deducted. It does not calculate state-specific PT liability. Confirm the applicable State rules and slab separately.

## Import and validation

- Blank and zero are distinct; negative amounts are preserved.
- Invalid numeric values and invalid Excel dates produce row-level errors.
- Differences beyond the configured tolerance are warnings for review, not automatic violations.
- The importer does not trust cached Excel formula values; it independently recomputes supported checks.
- The original workbook is read-only and is not modified during import.
