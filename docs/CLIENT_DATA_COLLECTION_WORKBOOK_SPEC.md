# MIS Studio — Client Data Collection Workbook Specification v1.3

Status: **Locked product specification**  
Workbook size: **37 client-facing sheets plus hidden metadata**  
Schema identifier: `MIS_CLIENT_INPUT_V1`  
Template version: `1.3`

This document is authoritative for the 24 core workbook sheets. Preserve sheet names and headings exactly. v1.3 adds 13 conditional statutory schedules for GST, PF, ESIC and PT. Their complete columns, formulas and importer behaviour are defined in `docs/STATUTORY_SCHEDULES_V1.3_DESIGN.md` and `docs/STATUTORY_SCHEDULES_V1.3_USER_GUIDE.md`.

## 1. Workbook modes

### Universal mode
Includes all 37 client-facing sheets for every client.

### Customised mode
Generated from the universal schema according to entity type, industry and schedule applicability. It may omit irrelevant conditional/optional sheets, but must preserve exact names, headers and semantics for every included sheet. Include a metadata/configuration record listing included and intentionally excluded sheets. The importer must not infer Not Applicable from an unexplained missing sheet. Instructions!C4 stores the matching tolerance (default 10), and Instructions!A8:C20 records statutory schedule applicability as Yes/No.

## 2. Sheet classification

| # | Sheet name | Status | Layout |
|---:|---|---|---|
| 1 | Instructions | Guide | Guide sheet |
| 2 | Entity_Profile | Mandatory | Form |
| 3 | Data_Availability | Mandatory | Form |
| 4 | TB_Current | Mandatory | Register |
| 5 | TB_Comparative | Conditional | Register |
| 6 | Salary_Register | Conditional | Register |
| 7 | Salary_Components | Conditional | Register |
| 8 | Debtor_Ageing | Conditional | Register |
| 9 | Creditor_Ageing | Conditional | Register |
| 10 | Inventory | Conditional | Register |
| 11 | Fixed_Assets | Conditional | Register |
| 12 | Borrowings | Conditional | Register |
| 13 | Cash_Bank | Mandatory | Register |
| 14 | Sales | Conditional | Register |
| 15 | Purchases | Conditional | Register |
| 16 | Budget_Forecast | Optional | Register |
| 17 | Cash_Flow_Support | Optional | Register |
| 18 | Segments | Optional | Register |
| 19 | GST | Conditional | Register |
| 20 | TDS_TCS_Income_Tax | Conditional | Register |
| 21 | Related_Parties | Conditional | Register |
| 22 | Contingencies | Conditional | Register |
| 23 | Operational_KPIs | Optional | Register |
| 24 | GST_Books_Not_2B | Conditional | Statutory register |
| 25 | GST_2B_Not_Books | Conditional | Statutory register |
| 26 | GST_1_vs_3B | Conditional | Statutory register |
| 27 | GST_Credit_Ledger | Conditional | Statutory register |
| 28 | GST_2B_Amount_Mismatch | Conditional | Statutory register |
| 29 | GST_RCM_Invoice | Conditional | Statutory register |
| 30 | GST_RCM_Pending | Conditional | Statutory register |
| 31 | GST_GSTIN_Master | Conditional | Statutory register |
| 32 | PF_Contribution | Conditional | Statutory register |
| 33 | PF_Short_NonDeduction | Conditional | Statutory register |
| 34 | ESIC_Contribution | Conditional | Statutory register |
| 35 | ESIC_Short_NonDeduction | Conditional | Statutory register |
| 36 | PT_NonDeduction | Conditional | Statutory register |
| 37 | Control_Totals | Automatic | Form / calculated controls |

Counts: 4 Mandatory + 27 Conditional + 4 Optional + 1 Automatic + 1 Guide = 37.

## 3. Layout and import contract

The 13 statutory schedules use a separate row layout: row 1 title, row 2 note, row 4 example marker, row 6 exact headings and rows 7–306 for client data. Yellow columns are client inputs, grey columns are calculated checks, and the last three columns are Auditor's Observation, Auditee's Comment and Status (Pending/Solved). The importer ignores row 4, excludes grey checks from source inputs and preserves audit fields separately. See the statutory schedule design and user guide for exact field-level definitions.

### Register sheets
- Row 1: title.
- Row 2: instruction/note.
- Row 4: exact column headings.
- Row 5: illustrative example row. **Always ignore row 5 during import.**
- Row 6 onward: client data.
- Importer should preserve source sheet and Excel row number for every imported record.

### Form sheets
- Entity_Profile, Data_Availability and Control_Totals.
- Row 4: headings.
- Row 5 onward: data.
- Entity_Profile field values are in column B (field labels in column A).

### Metadata
Workbook generator must include schema identifier and template version in a hidden metadata sheet or defined workbook metadata that can be reliably read by openpyxl. For this v1.3 contract, an implementation may use a hidden `_MIS_METADATA` sheet with fields `Schema_ID`, `Template_Version`, `Workbook_Mode`, `Included_Sheets`, `Excluded_Sheets`, `Generated_At`. The metadata sheet is technical and is not counted among the 37 client-facing sheets. If exact 24 physical sheets is required by a client, metadata can instead be stored in custom document properties, but the importer must have a reliable fallback.

## 4. Exact sheet columns

### 1. Instructions [Guide]
How to fill the workbook, schedule status meanings, reporting cut-off, units/currency, source-document expectations, confidentiality and formula-cell guidance.

### 2. Entity_Profile [Mandatory]
Entity name | Entity type | Industry | PAN | GSTIN | CIN / LLPIN / Registration no. | Accounting framework | Financial year | Period start date | Period end date | Comparative period end date | Currency | Contact person | Contact email

Form layout. Labels in column A, client responses in column B. Entity type and accounting framework use controlled dropdowns, but applicability is not auto-determined by the workbook.

### 3. Data_Availability [Mandatory]
Schedule | Requirement | Status (Available / Not applicable / Not available) | Remarks

Form layout. One row per schedule/data requirement. Status must use exactly: `Available`, `Not applicable`, `Not available`.

### 4. TB_Current [Mandatory]
Ledger Code | Ledger Name | Primary Group | MIS Group | Opening Debit | Opening Credit | Period Debit | Period Credit | Closing Debit | Closing Credit

### 5. TB_Comparative [Conditional]
Ledger Code | Ledger Name | Primary Group | MIS Group | Opening Debit | Opening Credit | Period Debit | Period Credit | Closing Debit | Closing Credit

### 6. Salary_Register [Conditional]
Month | Year | ID | Name | Department | Location | Designation | Bank Name | Bank A/c No. | IFSC Code | PF A/c No. | UAN No | ESI No. | Present Days | Week off | PH | PL | CL | SL | Actual Basic | Actual DA | Actual HRA | Actual CONV | Actual TA | Actual SP.ALL | Actual OTHER.ALL | Actual BONUS | Actual SITE.ALLOW. | Actual ARREARS | Actual FUEL ALLOW. | Actual Gross | Basic | DA | HRA | CONV | TA | SP.ALL | OTHER.ALL | BONUS | SITE.ALLOW. | ARREARS | FUEL ALLOW. | OT HRS | Overtime/Pib | Diff.Basic | Gross Income | PF | ESI | PT | IT | LWF | Other Deduction | Food | Loan | Advance | Deduction 1 | Gross Deduction | Net Amount

Formula semantics:
- Actual Gross = sum of Actual Basic, Actual DA, Actual HRA, Actual CONV, Actual TA, Actual SP.ALL, Actual OTHER.ALL, Actual BONUS, Actual SITE.ALLOW., Actual ARREARS and Actual FUEL ALLOW.
- Gross Income = sum of Basic, DA, HRA, CONV, TA, SP.ALL, OTHER.ALL, BONUS, SITE.ALLOW., ARREARS, FUEL ALLOW., Overtime/Pib and Diff.Basic. OT HRS is a quantity and is not added to monetary income.
- Gross Deduction = PF + ESI + PT + IT + LWF + Other Deduction + Food + Loan + Advance + Deduction 1.
- Net Amount = Gross Income - Gross Deduction.
- Formula outputs remain blank when all contributing inputs are blank. Zero is preserved as a supplied value. If Gross Income or Gross Deduction is missing, Net Amount remains blank.
- Bank A/c No., IFSC Code, PF A/c No., UAN No. and ESI No. are sensitive employee identifiers; use an approved confidential channel and restrict access to the workbook.

### 7. Salary_Components [Conditional]
Component Name | Type | Fixed or Variable | TB Ledger Name | Remarks

Controlled values should be offered for Type and Fixed or Variable, while allowing extension via documented values.

### 8. Debtor_Ageing [Conditional]
Name of the Party | Closing Balance | 0-45 | 46-90 | 91-180 | 181-365 | Remaining (Oldest)

### 9. Creditor_Ageing [Conditional]
Name of the Party | Closing Balance | 0-45 | 46-90 | 91-180 | 181-365 | Remaining (Oldest)

Ageing semantics:
- One row per customer in Debtor_Ageing and one row per supplier in Creditor_Ageing.
- The client supplies the closing balance and its ageing breakup as at the reporting date. The five ageing buckets are client-prepared amounts, not formulas.
- The five ageing buckets must add exactly to Closing Balance. The importer performs only this total check; a mismatch is an Error and a blank bucket where Closing Balance is supplied is a Warning (enter zero for an empty bucket).
- No invoice-level fields, due-date calculation, ageing bucket allocation, days-overdue calculation or other recalculations are performed.
- Preserve negative/credit balances and include their signed values in the appropriate client-prepared ageing bucket.

### 10. Inventory [Conditional]
Item Code | Item Name | Category | Location | Unit | Quantity | Unit Cost | Stock Value (auto) | Net Realisable Value (total) | Last Movement Date | Age in Days (auto)

Formula semantics:
- Stock Value = Quantity × Unit Cost.
- Age in Days = max(0, Period end date - Last Movement Date).
- Net Realisable Value (total) is client-entered total NRV for the line/item; do not assume it is per-unit. If blank, do not treat it as zero or infer impairment. Flag where valuation comparison cannot be performed.

### 11. Fixed_Assets [Conditional]
Asset ID | Asset Description | Asset Class | Location | Put to Use Date | Opening Cost | Additions | Disposals (cost) | Closing Cost (auto) | Opening Acc. Depreciation | Depreciation for Period | Acc. Depreciation on Disposals | Closing Acc. Depreciation (auto) | Net Block (auto) | Method

Formula semantics:
- Closing Cost = Opening Cost + Additions - Disposals (cost).
- Closing Acc. Depreciation = Opening Acc. Depreciation + Depreciation for Period - Acc. Depreciation on Disposals.
- Net Block = Closing Cost - Closing Acc. Depreciation.
- Flag negative closing cost, negative accumulated depreciation, accumulated depreciation greater than cost and unusual disposal/depreciation combinations for review; do not auto-correct.
- Method is descriptive input (e.g., SLM/WDV/units of production/other); detailed depreciation computation is outside this workbook v1.

### 12. Borrowings [Conditional]
Lender | Loan Type | Secured | Sanctioned Amount | Opening Balance | Drawn | Repaid | Closing Balance (auto) | Interest Rate % p.a. | Interest for Period | EMI / Instalment | Maturity Date | Due within 12 Months | Security Details

Formula semantics:
- Closing Balance = Opening Balance + Drawn - Repaid.
- Due within 12 Months is client-provided maturity/current portion information; do not infer the amount from EMI or maturity date alone. Reconcile to the TB and flag missing split information if current/non-current reporting is needed.

### 13. Cash_Bank [Mandatory]
Account Type | Bank / Location | Account (last 4 digits) | Balance as per Books | Balance as per Statement | Cheques Issued not Presented | Deposits not Credited | Other Items (+/-) | Unreconciled Difference (auto)

Formula semantics:
- Unreconciled Difference = Books balance - adjusted statement balance.
- Adjusted statement balance = Statement balance - Cheques Issued not Presented + Deposits not Credited + Other Items (+/-).
- Cheques issued but not presented are deducted from the statement balance; deposits recorded in books but not yet credited by the bank are added to the statement balance.
- Enter Other Items as a signed adjustment to the statement balance: positive if it increases the adjusted statement balance, negative if it decreases it. If the source uses a different convention, document and normalize it before entry.
- Unreconciled Difference = Balance as per Books - Adjusted statement balance. Do not silently force the difference to zero.

### 14. Sales [Conditional]
Invoice Date | Invoice No | Customer Name | GSTIN | Product / Service | HSN/SAC | Branch | Quantity | Rate | Taxable Value | CGST | SGST | IGST | Invoice Total (auto)

Formula semantics:
- Invoice Total = Taxable Value + CGST + SGST + IGST.
- This is an invoice-line input schedule; credit notes, advances, export/SEZ and non-GST revenue may need separate treatment or notes. Do not assume all revenue appears here.

### 15. Purchases [Conditional]
Invoice Date | Invoice No | Supplier Name | GSTIN | Product / Service | HSN/SAC | Branch | Quantity | Rate | Taxable Value | CGST | SGST | IGST | Invoice Total (auto)

Formula semantics:
- Invoice Total = Taxable Value + CGST + SGST + IGST.
- Purchases may include inventory, services, capital goods and expenses; use the product/service description and TB mapping to distinguish them.

### 16. Budget_Forecast [Optional]
Type | Ledger / Head | Branch / Department | Apr | May | Jun | Jul | Aug | Sep | Oct | Nov | Dec | Jan | Feb | Mar | Total (auto)

Formula semantics:
- Total = sum of Apr through Mar.
- Type uses Actual, Budget, Forecast or Revised Forecast. Period / financial year must be consistent with Entity_Profile.

### 17. Cash_Flow_Support [Optional]
Item | Activity | Current Period | Previous Period | Remarks

Activity controlled values: Operating, Investing, Financing, Non-cash, Reclassification, Other. This schedule supports analysis; it is not automatically a compliant cash flow statement.

### 18. Segments [Optional]
Month | Segment Type | Segment Name | Revenue | Direct Cost | Allocated Cost | Result (auto) | Headcount

Formula semantics:
- Result = Revenue - Direct Cost - Allocated Cost.
- Clarify allocation basis in Remarks or accompanying notes where needed; do not imply causation or comparability where allocation methods differ.

### 19. GST [Conditional]
Month | GSTIN | Outward Taxable as per Books | Outward Taxable as per GSTR-1 | Difference (auto) | Output Tax | ITC as per Books | ITC as per GSTR-2B | ITC Difference (auto) | Tax Paid in Cash | Filing Date

Formula semantics:
- Difference = Outward Taxable as per Books - Outward Taxable as per GSTR-1.
- ITC Difference = ITC as per Books - ITC as per GSTR-2B.
- Differences are flags for reconciliation, not automatic conclusions about eligibility or liability.

### 20. TDS_TCS_Income_Tax [Conditional]
Tax Type | Section / Nature | Period | Amount as per Books | Amount Paid / Credited | Difference (auto) | Payment Date | Challan / Reference

Formula semantics:
- Difference = Amount as per Books - Amount Paid / Credited.
- Tax type, section applicability and due dates require professional review.

### 21. Related_Parties [Conditional]
Party Name | Relationship | Nature of Transaction | Transaction Value | Closing Balance | Balance Type | Terms

Do not infer relationship from matching names. Capture only client-confirmed relationship information.

### 22. Contingencies [Conditional]
Nature | Description | Counterparty / Authority | Amount | Likelihood | Expected Date | Remarks

Likelihood is a management-provided assessment, not a legal conclusion. Distinguish unknown exposures from nil amounts.

### 23. Operational_KPIs [Optional]
KPI Name | Unit | Branch / Department | Apr | May | Jun | Jul | Aug | Sep | Oct | Nov | Dec | Jan | Feb | Mar

KPI definitions and calculation/source notes should be provided in Remarks or a linked KPI dictionary. Do not compare inconsistent units or definitions.

### 37. Control_Totals [Automatic]
Controls:
- TB Current: debit vs credit
- TB Comparative: debit vs credit
- Debtor ageing vs TB
- Creditor ageing vs TB
- Inventory vs TB
- Fixed asset net block vs TB
- Borrowings vs TB
- Cash and bank vs TB
- Sales register vs TB revenue
- Purchase register vs TB
- Salary cost vs TB

Control_Totals is a reconciliation/control page, not a substitute for independent validation. The workbook may show client-entered comparison totals, but the importer must independently recalculate schedule totals and compare them to mapped TB balances. Define the exact mapping basis for each control; if a control cannot be computed because of missing mappings or schedules, show Not Available / Not Applicable rather than zero or pass.

## 5. Importer requirements

- Detect schema ID and version.
- Recognise universal vs customised mode.
- Verify required sheet set according to metadata and Data_Availability.
- Enforce exact expected headers and layout offsets.
- Ignore register row 5; import rows 6 onward.
- Read form rows from row 5 onward; Entity_Profile values are in column B.
- Validate required fields, data types, dates, numeric values and duplicate keys without deleting records.
- Preserve blank vs zero and negative values.
- Recompute every auto field independently. Compare workbook formula values where available, but do not rely solely on cached formula results.
- For Debtor_Ageing and Creditor_Ageing, validate only that the five client-entered ageing buckets total Closing Balance. Do not calculate bucket allocations or days overdue.
- Validate formula arithmetic and reconciliation differences.
- Maintain source workbook name/hash, sheet, row number and import timestamp.
- Return row-level Errors and Warnings with no silent data correction.
- Import all accepted schedules into one reporting-period data snapshot.
- A failed or partial import must not silently replace a previously accepted snapshot.

## 6. Formula implementation and Excel compatibility

- Use standard Excel formulas supported by common desktop Excel versions.
- Do not use volatile formulas or external workbook links.
- Avoid formula design that requires macros/VBA.
- Use date cells with actual Excel date values and clear number formats.
- Formula columns should be visually distinguished and protected where practical.
- Provide a note explaining the sign convention for cash/bank reconciliation.
- Workbook generator should prefill formulas for a practical number of input rows and extend them in a predictable way.
- Because openpyxl does not calculate formulas, importer must recompute formula outputs in Python and should not depend on Excel recalculation having occurred.

## 7. Acceptance tests

1. Workbook has all 37 client-facing sheets in the specified order.
2. Sheet names and column headings match this spec exactly.
3. Register data import begins at row 6; row 5 example is always ignored.
4. Form data begins at row 5; Entity_Profile values are read from column B.
5. Universal workbook includes all sheets; customised workbook records intentionally excluded sheets in metadata.
6. Missing required sheets/columns produce clear errors.
7. Blank values remain distinct from numeric zero.
8. Negative balances and amounts are preserved.
9. Salary formulas match the v1.1 payroll definitions and leave incomplete rows blank.
10. Debtor and creditor ageing use the seven-column party-wise format; the five client-entered buckets must total Closing Balance, with no date-based or bucket recalculations.
11. Inventory, fixed asset, borrowing, cash/bank, invoice, budget, segment and tax formula fields are recomputed and checked.
12. Control totals expose differences and do not auto-adjust source data.
13. No actual client data or secrets are included in repository fixtures.
14. Workbook can be generated and parsed using the supported Python/openpyxl/pandas environment.
