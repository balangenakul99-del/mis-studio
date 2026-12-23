from __future__ import annotations

"""Generate MIS Studio Client Data Collection Workbook v1.2.

Examples:
  python tools/generate_client_workbook.py
  python tools/generate_client_workbook.py --mode custom --include-sheets Salary_Register,Debtor_Ageing,GST
"""

import argparse
from datetime import datetime
from pathlib import Path
import sys

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.utils import get_column_letter
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from mis.statutory_schedules import STATUTORY_SHEETS, statutory_headers

SCHEMA_ID = "MIS_CLIENT_INPUT_V1"
TEMPLATE_VERSION = "1.3"
FORMULA_ROWS = 500

# (sheet name, status, exact headers, column widths, note)
REGISTERS = [
    ("TB_Current", "Mandatory",
     ["Ledger Code", "Ledger Name", "Primary Group", "MIS Group", "Opening Debit", "Opening Credit", "Period Debit", "Period Credit", "Closing Debit", "Closing Credit"],
     [18, 32, 24, 24, 18, 18, 18, 18, 18, 18],
     "Enter one row per ledger. Preserve source names, codes and debit/credit signs. Do not insert a balancing figure."),
    ("TB_Comparative", "Conditional",
     ["Ledger Code", "Ledger Name", "Primary Group", "MIS Group", "Opening Debit", "Opening Credit", "Period Debit", "Period Credit", "Closing Debit", "Closing Credit"],
     [18, 32, 24, 24, 18, 18, 18, 18, 18, 18],
     "Enter comparative-period ledger balances using the same account structure where possible."),
    ("Salary_Register", "Conditional",
     ["Month","Year","ID","Name","Department","Location","Designation","Bank Name","Bank A/c No.","IFSC Code","PF A/c No.","UAN No","ESI No.","Present Days","Week off","PH","PL","CL","SL","Actual Basic","Actual DA","Actual HRA","Actual CONV","Actual TA","Actual SP.ALL","Actual OTHER.ALL","Actual BONUS","Actual SITE.ALLOW.","Actual ARREARS","Actual FUEL ALLOW.","Actual Gross","Basic","DA","HRA","CONV","TA","SP.ALL","OTHER.ALL","BONUS","SITE.ALLOW.","ARREARS","FUEL ALLOW.","OT HRS","Overtime/Pib","Diff.Basic","Gross Income","PF","ESI","PT","IT","LWF","Other Deduction","Food","Loan","Advance","Deduction 1","Gross Deduction","Net Amount"],
     [14,10,16,24,20,20,20,22,22,18,20,20,18,14,12,10,10,10,10,18,18,18,18,18,18,18,18,18,18,18,18,18,18,18,18,18,18,18,18,18,18,18,18,18,18,18,18,18,18,18,18,18,18,18,18,18,18,18],
     "One row per employee per month. Treat bank, PF, UAN and ESI identifiers as confidential personal data. Enter actual pay components in Actual columns and payable/processed components in the standard columns. Green totals are calculated."),
    ("Salary_Components", "Conditional",
     ["Component Name", "Type", "Fixed or Variable", "TB Ledger Name", "Remarks"],
     [28, 20, 22, 30, 40],
     "List salary components and how they map to payroll/TB ledger heads."),
    ("Debtor_Ageing", "Conditional",
     ["Name of the Party", "Closing Balance", "0-45", "46-90", "91-180", "181-365", "Remaining (Oldest)"],
     [34, 22, 20, 20, 20, 20, 24],
     "Enter one row per customer. Provide the closing balance and client-prepared ageing split. The five ageing buckets must total the closing balance; no invoice-level or date-based recalculation is performed."),
    ("Creditor_Ageing", "Conditional",
     ["Name of the Party", "Closing Balance", "0-45", "46-90", "91-180", "181-365", "Remaining (Oldest)"],
     [34, 22, 20, 20, 20, 20, 24],
     "Enter one row per supplier. Provide the closing balance and client-prepared ageing split. The five ageing buckets must total the closing balance; no invoice-level or date-based recalculation is performed."),
    ("Inventory", "Conditional",
     ["Item Code", "Item Name", "Category", "Location", "Unit", "Quantity", "Unit Cost", "Stock Value (auto)", "Net Realisable Value (total)", "Last Movement Date", "Age in Days (auto)"],
     [18, 30, 22, 22, 14, 16, 18, 22, 28, 20, 18],
     "NRV is entered as a total amount for the line/item. Blank NRV is not treated as zero."),
    ("Fixed_Assets", "Conditional",
     ["Asset ID", "Asset Description", "Asset Class", "Location", "Put to Use Date", "Opening Cost", "Additions", "Disposals (cost)", "Closing Cost (auto)", "Opening Acc. Depreciation", "Depreciation for Period", "Acc. Depreciation on Disposals", "Closing Acc. Depreciation (auto)", "Net Block (auto)", "Method"],
     [18, 30, 22, 22, 18, 20, 18, 20, 22, 28, 24, 30, 32, 22, 20],
     "Formula fields roll forward cost and accumulated depreciation. Method is descriptive; depreciation is not computed by this template."),
    ("Borrowings", "Conditional",
     ["Lender", "Loan Type", "Secured", "Sanctioned Amount", "Opening Balance", "Drawn", "Repaid", "Closing Balance (auto)", "Interest Rate % p.a.", "Interest for Period", "EMI / Instalment", "Maturity Date", "Due within 12 Months", "Security Details"],
     [28, 22, 16, 22, 20, 18, 18, 22, 20, 22, 22, 18, 24, 34],
     "Closing balance = opening + drawn - repaid. Due within 12 Months is client-provided, not inferred from EMI."),
    ("Cash_Bank", "Mandatory",
     ["Account Type", "Bank / Location", "Account (last 4 digits)", "Balance as per Books", "Balance as per Statement", "Cheques Issued not Presented", "Deposits not Credited", "Other Items (+/-)", "Unreconciled Difference (auto)"],
     [20, 28, 26, 24, 26, 30, 26, 22, 30],
     "Unreconciled Difference = Books - adjusted statement balance. Adjusted statement = Statement - cheques issued not presented + deposits not credited + Other Items. Enter Other Items as positive when it increases the adjusted statement balance and negative when it decreases it."),
    ("Sales", "Conditional",
     ["Invoice Date", "Invoice No", "Customer Name", "GSTIN", "Product / Service", "HSN/SAC", "Branch", "Quantity", "Rate", "Taxable Value", "CGST", "SGST", "IGST", "Invoice Total (auto)"],
     [18, 20, 28, 20, 30, 18, 20, 16, 18, 20, 16, 16, 16, 22],
     "Invoice total = taxable value + CGST + SGST + IGST. Add notes for credit notes, exports, advances and non-GST revenue."),
    ("Purchases", "Conditional",
     ["Invoice Date", "Invoice No", "Supplier Name", "GSTIN", "Product / Service", "HSN/SAC", "Branch", "Quantity", "Rate", "Taxable Value", "CGST", "SGST", "IGST", "Invoice Total (auto)"],
     [18, 20, 28, 20, 30, 18, 20, 16, 18, 20, 16, 16, 16, 22],
     "Invoice total = taxable value + CGST + SGST + IGST. Distinguish inventory, services, capital goods and expenses."),
    ("Budget_Forecast", "Optional",
     ["Type", "Ledger / Head", "Branch / Department", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec", "Jan", "Feb", "Mar", "Total (auto)"],
     [20, 30, 26] + [15] * 13,
     "Type: Actual, Budget, Forecast or Revised Forecast. Annual total sums April to March."),
    ("Cash_Flow_Support", "Optional",
     ["Item", "Activity", "Current Period", "Previous Period", "Remarks"],
     [32, 24, 22, 22, 42],
     "Supporting information only; this is not automatically a compliant cash flow statement."),
    ("Segments", "Optional",
     ["Month", "Segment Type", "Segment Name", "Revenue", "Direct Cost", "Allocated Cost", "Result (auto)", "Headcount"],
     [16, 22, 30, 20, 20, 22, 22, 18],
     "Result = revenue - direct cost - allocated cost. Explain allocation basis separately."),
    ("GST", "Conditional",
     ["Month", "GSTIN", "Outward Taxable as per Books", "Outward Taxable as per GSTR-1", "Difference (auto)", "Output Tax", "ITC as per Books", "ITC as per GSTR-2B", "ITC Difference (auto)", "Tax Paid in Cash", "Filing Date"],
     [16, 20, 30, 34, 22, 20, 22, 24, 24, 22, 18],
     "Differences are reconciliation flags, not automatic conclusions on eligibility or liability."),
    ("TDS_TCS_Income_Tax", "Conditional",
     ["Tax Type", "Section / Nature", "Period", "Amount as per Books", "Amount Paid / Credited", "Difference (auto)", "Payment Date", "Challan / Reference"],
     [22, 24, 18, 24, 28, 22, 18, 30],
     "Applicability, section and due-date conclusions require professional review."),
    ("Related_Parties", "Conditional",
     ["Party Name", "Relationship", "Nature of Transaction", "Transaction Value", "Closing Balance", "Balance Type", "Terms"],
     [30, 28, 30, 22, 22, 20, 34],
     "Only record relationships confirmed by the client; do not infer from names."),
    ("Contingencies", "Conditional",
     ["Nature", "Description", "Counterparty / Authority", "Amount", "Likelihood", "Expected Date", "Remarks"],
     [24, 40, 32, 20, 22, 20, 40],
     "Distinguish unknown exposures from nil amounts. Likelihood is management input, not a legal conclusion."),
    ("Operational_KPIs", "Optional",
     ["KPI Name", "Unit", "Branch / Department", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec", "Jan", "Feb", "Mar"],
     [28, 16, 28] + [15] * 12,
     "Use consistent KPI definitions, units, periods and sources."),
]

for _name, (_inputs, _checks, _note) in STATUTORY_SHEETS.items():
    REGISTERS.append((_name, "Conditional", list(statutory_headers(_name)), [22] * len(statutory_headers(_name)), _note))

MANDATORY = {"TB_Current", "Cash_Bank"}
ALWAYS_INCLUDED = {"Instructions", "Entity_Profile", "Data_Availability", "TB_Current", "Cash_Bank", "Control_Totals"}
SHEET_ORDER = [
    "Instructions", "Entity_Profile", "Data_Availability", "TB_Current", "TB_Comparative",
    "Salary_Register", "Salary_Components", "Debtor_Ageing", "Creditor_Ageing", "Inventory",
    "Fixed_Assets", "Borrowings", "Cash_Bank", "Sales", "Purchases", "Budget_Forecast",
    "Cash_Flow_Support", "Segments", "GST", "TDS_TCS_Income_Tax", "Related_Parties",
    "Contingencies", "Operational_KPIs", "GST_Books_Not_2B", "GST_2B_Not_Books", "GST_1_vs_3B", "GST_Credit_Ledger", "GST_2B_Amount_Mismatch", "GST_RCM_Invoice", "GST_RCM_Pending", "GST_GSTIN_Master", "PF_Contribution", "PF_Short_NonDeduction", "ESIC_Contribution", "ESIC_Short_NonDeduction", "PT_NonDeduction", "Control_Totals"
]

NAVY = "17365D"
BLUE = "1F4E78"
PALE_BLUE = "DDEBF7"
LIGHT_GREY = "E7E6E6"
INPUT_YELLOW = "FFF2CC"
FORMULA_GREEN = "E2F0D9"
WHITE = "FFFFFF"
THIN = Side(style="thin", color="D9E1F2")


def _title(ws, title, note, last_col):
    ws.sheet_view.showGridLines = False
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=last_col)
    c = ws.cell(1, 1, title)
    c.font = Font(name="Aptos Display", size=16, bold=True, color=WHITE)
    c.fill = PatternFill("solid", fgColor=NAVY)
    c.alignment = Alignment(vertical="center")
    ws.row_dimensions[1].height = 30
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=last_col)
    c = ws.cell(2, 1, note)
    c.font = Font(italic=True, color="555555", size=10)
    c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.row_dimensions[2].height = 38


def _headers(ws, headers, widths, row=4):
    for idx, header in enumerate(headers, 1):
        c = ws.cell(row, idx, header)
        c.font = Font(bold=True, color=WHITE)
        c.fill = PatternFill("solid", fgColor=BLUE)
        c.alignment = Alignment(wrap_text=True, vertical="center")
        c.border = Border(bottom=Side(style="medium", color=NAVY))
        c.comment = Comment("Use this exact heading. Do not rename or delete columns.", "MIS Studio")
        ws.column_dimensions[get_column_letter(idx)].width = widths[idx - 1] if idx <= len(widths) else 18
    ws.row_dimensions[row].height = 38
    ws.freeze_panes = f"A{row + 2}"


def _list_validation(ws, cell_range, values):
    quoted = '"' + ",".join(values) + '"'
    dv = DataValidation(type="list", formula1=quoted, allow_blank=True)
    dv.error = "Choose a value from the dropdown list."
    dv.errorTitle = "Invalid selection"
    ws.add_data_validation(dv)
    dv.add(cell_range)


def _formula(ws, col, row, expression):
    cell = ws[f"{col}{row}"]
    cell.value = expression
    cell.fill = PatternFill("solid", fgColor=FORMULA_GREEN)
    cell.number_format = '#,##0.00;[Red](#,##0.00);-'


def _make_register(wb, name, status, headers, widths, note, example=True):
    if name in STATUTORY_SHEETS:
        return _make_statutory_register(wb, name, status, headers, widths, note)
    ws = wb.create_sheet(name)
    _title(ws, f"MIS STUDIO | {name}", f"[{status}] {note}", len(headers))
    _headers(ws, headers, widths)
    if example:
        ws.cell(5, 1, "EXAMPLE — DELETE/REPLACE THIS ROW")
        ws.cell(5, 1).font = Font(italic=True, color="666666")
        ws.cell(5, 1).fill = PatternFill("solid", fgColor=LIGHT_GREY)
        for c in range(2, len(headers) + 1):
            ws.cell(5, c).fill = PatternFill("solid", fgColor=LIGHT_GREY)
    for r in range(6, FORMULA_ROWS + 6):
        for c in range(1, len(headers) + 1):
            ws.cell(r, c).fill = PatternFill("solid", fgColor=INPUT_YELLOW)
            ws.cell(r, c).alignment = Alignment(vertical="top")
    ws.auto_filter.ref = f"A4:{get_column_letter(len(headers))}{FORMULA_ROWS + 5}"
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.sheet_view.zoomScale = 80
    return ws



def _make_statutory_register(wb, name, status, headers, widths, note):
    ws = wb.create_sheet(name)
    inputs, checks, _note = STATUTORY_SHEETS[name]
    _title(ws, f"MIS STUDIO | {name}", f"[{status}] {note} A Review result is a prompt for examination, not an automatic violation.", len(headers))
    ws.cell(4, 1, "EXAMPLE — IGNORE THIS ROW")
    for cell in ws[4][:len(headers)]:
        cell.fill = PatternFill("solid", fgColor=LIGHT_GREY)
        cell.font = Font(italic=True, color="666666")
    _headers(ws, headers, widths, row=6)
    input_end, check_end = len(inputs), len(inputs) + len(checks)
    check_col = {heading: input_end + index + 1 for index, heading in enumerate(checks)}
    input_col = {heading: index + 1 for index, heading in enumerate(inputs)}
    for r in range(7, 307):
        for col in range(1, len(headers) + 1):
            cell = ws.cell(r, col)
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            cell.fill = PatternFill("solid", fgColor=INPUT_YELLOW if col <= input_end else LIGHT_GREY if col <= check_end else PALE_BLUE)
        for heading in inputs:
            input_cell = ws.cell(r, input_col[heading])
            if heading in {"GSTIN", "Wrong GSTIN (blank if missing)", "Correct GSTIN"}:
                input_cell.number_format = "@"
            elif heading == "Invoice Date":
                input_cell.number_format = "dd-mmm-yyyy"
            elif heading == "Wage Month":
                input_cell.number_format = "mmm-yyyy"
            elif heading == "Date of Payment":
                input_cell.number_format = "dd-mmm-yyyy"

        def ref(heading):
            return f"{get_column_letter(input_col[heading])}{r}"

        def formula(heading, expression):
            cell = ws.cell(r, check_col[heading])
            cell.value = expression
            cell.fill = PatternFill("solid", fgColor=LIGHT_GREY)
            cell.number_format = '#,##0.00;[Red](#,##0.00);-'

        if name in {"GST_Books_Not_2B", "GST_2B_Not_Books", "GST_RCM_Invoice"}:
            formula("GSTIN check: length is 15", f'=IF({ref("GSTIN")}="","",IF(LEN(TRIM({ref("GSTIN")}))=15,"OK","Review"))')
        elif name == "GST_1_vs_3B":
            a = "+".join(ref(f"GSTR-1 {tax}") for tax in ("IGST", "CGST", "SGST"))
            b = "+".join(ref(f"GSTR-3B {tax}") for tax in ("IGST", "CGST", "SGST"))
            diff = get_column_letter(check_col["Difference: total GSTR-1 less total GSTR-3B"])
            formula("Difference: total GSTR-1 less total GSTR-3B", f'=IF(OR(COUNTA(B{r}:D{r})=0,COUNTA(E{r}:G{r})=0),"",({a})-({b}))')
            formula("Check: Review if above tolerance", f'=IF({diff}{r}="","",IF(ABS({diff}{r})>Instructions!$C$4,"Review","OK"))')
        elif name == "GST_Credit_Ledger":
            closing = get_column_letter(check_col["Closing = Opening + Addition - Utilisation"])
            month, source, tax = ref("Month"), ref("Source (Portal/Books)"), ref("Tax Head (IGST/CGST/SGST)")
            formula("Closing = Opening + Addition - Utilisation", f'=IF(COUNTA({ref("Opening")},{ref("Addition")},{ref("Utilisation")})=0,"",{ref("Opening")}+{ref("Addition")}-{ref("Utilisation")})')
            formula("Books less Portal closing (on Books rows)", f'=IF({source}<>"Books","",IF(COUNTIFS($A$7:$A$306,{month},$B$7:$B$306,"Portal",$C$7:$C$306,{tax})=0,"",{closing}{r}-SUMIFS($G$7:$G$306,$A$7:$A$306,{month},$B$7:$B$306,"Portal",$C$7:$C$306,{tax})))')
        elif name == "GST_2B_Amount_Mismatch":
            diff = get_column_letter(check_col["GST difference: books tax less portal tax"])
            books = "+".join(ref(f"Books {tax}") for tax in ("CGST", "SGST", "IGST"))
            portal = "+".join(ref(f"Portal {tax}") for tax in ("CGST", "SGST", "IGST"))
            formula("GST difference: books tax less portal tax", f'=IF(OR(COUNTA(F{r}:H{r})=0,COUNTA(J{r}:L{r})=0),"",({books})-({portal}))')
            formula("Check: Review if above tolerance", f'=IF({diff}{r}="","",IF(ABS({diff}{r})>Instructions!$C$4,"Review","OK"))')
        elif name == "GST_GSTIN_Master":
            wrong, correct = ref("Wrong GSTIN (blank if missing)"), ref("Correct GSTIN")
            formula("Check: length, missing in master, or PAN (characters 3-12) differs", f'=IF(AND({wrong}="",{correct}=""),"",IF({correct}="","Missing in master",IF(OR(LEN(TRIM({correct}))<>15,AND({wrong}<>"",LEN(TRIM({wrong}))<>15)),"Review length",IF(AND({wrong}<>"",MID(TRIM({wrong}),3,10)<>MID(TRIM({correct}),3,10)),"PAN differs","OK"))))')
        elif name in {"PF_Contribution", "ESIC_Contribution"}:
            due_col = get_column_letter(check_col["Due Date: 15th of following month"])
            challan_col = get_column_letter(check_col["Challan difference"])
            wage_month = ref("Wage Month")
            formula("Due Date: 15th of following month", f'=IF({wage_month}="","",DATE(YEAR({wage_month}),MONTH({wage_month})+1,15))')
            component_names = ("Employee Contribution", "Employer Contribution", "Admin Charges") if name == "PF_Contribution" else ("Employee Contribution", "Employer Contribution")
            expected = "+".join(ref(item) for item in component_names)
            formula("Challan difference", f'=IF(OR(COUNTA({",".join(ref(item) for item in component_names)})=0,{ref("Challan Amount")}=""),"",({expected})-{ref("Challan Amount")})')
            formula("Payment check: on time/late/not paid", f'=IF({wage_month}="","",IF({ref("Date of Payment")}="","Not paid",IF({ref("Date of Payment")}<={due_col}{r},"On time","Late")))')
            ws.cell(r, check_col["Due Date: 15th of following month"]).number_format = "dd-mmm-yyyy"
            ws.cell(r, input_col["Wage Month"]).number_format = "mmm-yyyy"
            ws.cell(r, input_col["Date of Payment"]).number_format = "dd-mmm-yyyy"
    if name == "GST_Credit_Ledger":
        _list_validation(ws, "B7:B306", ["Portal", "Books"])
        _list_validation(ws, "C7:C306", ["IGST", "CGST", "SGST"])
    if name in {"PF_Short_NonDeduction", "ESIC_Short_NonDeduction"}:
        type_col = get_column_letter(input_col["Type (Non-deduction/Short deduction)"])
        _list_validation(ws, f"{type_col}7:{type_col}306", ["Non-deduction", "Short deduction"])
    status_col = get_column_letter(len(headers))
    _list_validation(ws, f"{status_col}7:{status_col}306", ["Pending", "Solved"])
    ws.auto_filter.ref = f"A6:{status_col}306"
    ws.freeze_panes = "A7"
    ws.sheet_view.zoomScale = 75
    return ws


def _make_entity_profile(wb):
    ws = wb.create_sheet("Entity_Profile")
    _title(ws, "MIS STUDIO | ENTITY PROFILE", "Complete the response in column B. Use the reporting period end date as the cut-off for ageing and period-based calculations.", 3)
    _headers(ws, ["Field", "Client Response", "Guidance"], [34, 38, 90])
    fields = [
        ("Entity name", "", "Full legal name of the reporting entity."),
        ("Entity type", "", "Company / LLP / Partnership Firm / Sole Proprietorship / Trust / Society / NPO / Co-operative / Statutory Body / Other."),
        ("Industry", "", "Principal business activity and relevant sub-sector."),
        ("PAN", "", "Provide only through an approved confidential channel."),
        ("GSTIN", "", "If registered/applicable; avoid unnecessary disclosure in public copies."),
        ("CIN / LLPIN / Registration no.", "", "As applicable."),
        ("Accounting framework", "", "Ind AS / Accounting Standards (AS) / Other applicable basis / To be confirmed. Applicability requires professional confirmation."),
        ("Financial year", "", "Example: FY 2026-27."),
        ("Period start date", "", "Enter a valid Excel date."),
        ("Period end date", "", "Enter a valid Excel date; used as the ageing cut-off."),
        ("Comparative period end date", "", "Enter a valid Excel date if comparative schedules are supplied."),
        ("Currency", "INR", "Use ISO currency code, e.g. INR."),
        ("Contact person", "", "Name or role as appropriate."),
        ("Contact email", "", "Engagement contact email."),
    ]
    for r, row in enumerate(fields, 5):
        for c, value in enumerate(row, 1):
            ws.cell(r, c, value)
            ws.cell(r, c).alignment = Alignment(wrap_text=True, vertical="top")
        ws.cell(r, 2).fill = PatternFill("solid", fgColor=INPUT_YELLOW)
        ws.cell(r, 3).font = Font(italic=True, color="666666")
    for r in (13, 14, 15):
        ws.cell(r, 2).number_format = "dd-mmm-yyyy"
    _list_validation(ws, "B6", ["Company", "LLP", "Partnership Firm", "Sole Proprietorship", "Trust / Society / NPO", "Co-operative", "Statutory Body", "Other"])
    _list_validation(ws, "B11", ["Ind AS", "Accounting Standards (AS)", "Other applicable basis", "To Be Confirmed"])
    return ws


def _make_availability(wb):
    ws = wb.create_sheet("Data_Availability")
    _title(ws, "MIS STUDIO | DATA AVAILABILITY", "Complete before entering schedules. Not available is different from Not applicable.", 4)
    headers = ["Schedule", "Requirement", "Status (Available / Not applicable / Not available)", "Remarks"]
    _headers(ws, headers, [30, 58, 46, 54])
    entries = [
        ("TB_Current", "Current-period Trial Balance", "Available", ""),
        ("TB_Comparative", "Comparative Trial Balance", "Not available", ""),
        ("Salary_Register", "Monthly employee-wise payroll register", "Not applicable", ""),
        ("Salary_Components", "Salary component definitions", "Not applicable", ""),
        ("Debtor_Ageing", "Party-wise closing balance with client-prepared ageing buckets", "Not applicable", ""),
        ("Creditor_Ageing", "Party-wise closing balance with client-prepared ageing buckets", "Not applicable", ""),
        ("Inventory", "Item-wise inventory and valuation", "Not applicable", ""),
        ("Fixed_Assets", "Fixed asset register", "Not applicable", ""),
        ("Borrowings", "Loan-wise schedule", "Not applicable", ""),
        ("Cash_Bank", "Cash and bank balances / reconciliation", "Available", ""),
        ("Sales", "Invoice-wise sales", "Not applicable", ""),
        ("Purchases", "Invoice-wise purchases", "Not applicable", ""),
        ("Budget_Forecast", "Budget and forecast", "Not available", ""),
        ("Cash_Flow_Support", "Cash flow supporting information", "Not available", ""),
        ("Segments", "Branch / segment / cost centre data", "Not applicable", ""),
        ("GST", "GST reconciliation", "Not applicable", ""),
        ("TDS_TCS_Income_Tax", "TDS / TCS / income tax schedule", "Not applicable", ""),
        ("Related_Parties", "Related-party information", "Not available", ""),
        ("Contingencies", "Contingencies and commitments", "Not available", ""),
        ("Operational_KPIs", "Operational KPIs", "Not available", ""),
        *[(name, note, "Not applicable", "") for name, (_inputs, _checks, note) in STATUTORY_SHEETS.items()],
    ]
    for r, entry in enumerate(entries, 5):
        for c, value in enumerate(entry, 1):
            ws.cell(r, c, value)
            ws.cell(r, c).fill = PatternFill("solid", fgColor=INPUT_YELLOW if c in (3, 4) else "FFFFFF")
            ws.cell(r, c).alignment = Alignment(wrap_text=True, vertical="top")
    _list_validation(ws, f"C5:C{len(entries)+4}", ["Available", "Not applicable", "Not available"])
    ws.auto_filter.ref = f"A4:D{len(entries)+4}"
    return ws


def _make_control_totals(wb):
    ws = wb.create_sheet("Control_Totals")
    _title(ws, "MIS STUDIO | CONTROL TOTALS", "Control results are indicative until account-group mapping is approved. No differences are automatically adjusted.", 5)
    headers = ["Control / Reconciliation", "Schedule Total", "TB / Source Total", "Difference", "Status / Explanation"]
    _headers(ws, headers, [42, 24, 24, 22, 60])
    controls = [
        "TB Current: debit vs credit",
        "TB Comparative: debit vs credit",
        "Debtor ageing vs TB",
        "Creditor ageing vs TB",
        "Inventory vs TB",
        "Fixed asset net block vs TB",
        "Borrowings vs TB",
        "Cash and bank vs TB",
        "Sales register vs TB revenue",
        "Purchase register vs TB",
        "Salary cost vs TB",
    ]
    for r, label in enumerate(controls, 5):
        ws.cell(r, 1, label)
        for c in range(2, 6):
            ws.cell(r, c).fill = PatternFill("solid", fgColor=INPUT_YELLOW)
        ws.cell(r, 4, f'=IF(OR(B{r}="",C{r}=""),"",B{r}-C{r})')
        ws.cell(r, 4).fill = PatternFill("solid", fgColor=FORMULA_GREEN)
        ws.cell(r, 4).number_format = '#,##0.00;[Red](#,##0.00);-'
    ws.auto_filter.ref = "A4:E15"
    return ws


def _apply_formulas(wb):
    for name in ("Salary_Register",):
        if name not in wb.sheetnames:
            continue
        ws = wb[name]
        for r in range(6, FORMULA_ROWS + 6):
            _formula(ws, "AE", r, f'=IF(COUNTA(T{r}:AD{r})=0,"",SUM(T{r}:AD{r}))')
            _formula(ws, "AT", r, f'=IF(COUNTA(AF{r}:AS{r})=0,"",SUM(AF{r}:AP{r},AR{r}:AS{r}))')
            _formula(ws, "BE", r, f'=IF(COUNTA(AU{r}:BD{r})=0,"",SUM(AU{r}:BD{r}))')
            _formula(ws, "BF", r, f'=IF(OR(AT{r}="",BE{r}=""),"",AT{r}-BE{r})')

    if "Inventory" in wb.sheetnames:
        ws = wb["Inventory"]
        for r in range(6, FORMULA_ROWS + 6):
            _formula(ws, "H", r, f'=IF(OR(F{r}="",G{r}=""),"",F{r}*G{r})')
            _formula(ws, "K", r, f'=IF(OR(J{r}="",Entity_Profile!$B$14=""),"",MAX(0,Entity_Profile!$B$14-J{r}))')

    if "Fixed_Assets" in wb.sheetnames:
        ws = wb["Fixed_Assets"]
        for r in range(6, FORMULA_ROWS + 6):
            _formula(ws, "I", r, f'=IF(COUNTA(F{r}:H{r})=0,"",F{r}+G{r}-H{r})')
            _formula(ws, "M", r, f'=IF(COUNTA(J{r}:L{r})=0,"",J{r}+K{r}-L{r})')
            _formula(ws, "N", r, f'=IF(OR(I{r}="",M{r}=""),"",I{r}-M{r})')

    if "Borrowings" in wb.sheetnames:
        ws = wb["Borrowings"]
        for r in range(6, FORMULA_ROWS + 6):
            _formula(ws, "H", r, f'=IF(COUNTA(E{r}:G{r})=0,"",E{r}+F{r}-G{r})')

    if "Cash_Bank" in wb.sheetnames:
        ws = wb["Cash_Bank"]
        for r in range(6, FORMULA_ROWS + 6):
            _formula(ws, "I", r, f'=IF(COUNTA(D{r}:H{r})=0,"",D{r}-(E{r}-F{r}+G{r}+H{r}))')

    for name in ("Sales", "Purchases"):
        if name not in wb.sheetnames:
            continue
        ws = wb[name]
        for r in range(6, FORMULA_ROWS + 6):
            _formula(ws, "N", r, f'=IF(COUNTA(J{r}:M{r})=0,"",SUM(J{r}:M{r}))')

    if "Budget_Forecast" in wb.sheetnames:
        ws = wb["Budget_Forecast"]
        for r in range(6, FORMULA_ROWS + 6):
            _formula(ws, "P", r, f'=IF(COUNTA(D{r}:O{r})=0,"",SUM(D{r}:O{r}))')

    if "Segments" in wb.sheetnames:
        ws = wb["Segments"]
        for r in range(6, FORMULA_ROWS + 6):
            _formula(ws, "G", r, f'=IF(COUNTA(D{r}:F{r})=0,"",D{r}-E{r}-F{r})')

    if "GST" in wb.sheetnames:
        ws = wb["GST"]
        for r in range(6, FORMULA_ROWS + 6):
            _formula(ws, "E", r, f'=IF(COUNTA(C{r}:D{r})=0,"",C{r}-D{r})')
            _formula(ws, "I", r, f'=IF(COUNTA(G{r}:H{r})=0,"",G{r}-H{r})')

    if "TDS_TCS_Income_Tax" in wb.sheetnames:
        ws = wb["TDS_TCS_Income_Tax"]
        for r in range(6, FORMULA_ROWS + 6):
            _formula(ws, "F", r, f'=IF(COUNTA(D{r}:E{r})=0,"",D{r}-E{r})')


def _make_instructions(wb):
    ws = wb.create_sheet("Instructions")
    _title(ws, "MIS STUDIO | CLIENT DATA COLLECTION WORKBOOK", "Template v1.3 | Schema MIS_CLIENT_INPUT_V1 | Confidential client input", 2)
    ws.column_dimensions["A"].width = 28
    ws.column_dimensions["B"].width = 112
    ws.column_dimensions["C"].width = 22
    ws["A4"] = "Matching tolerance"
    ws["C4"] = 10
    ws["A4"].font = Font(bold=True, color=NAVY)
    ws["C4"].fill = PatternFill("solid", fgColor=INPUT_YELLOW)
    ws["A7"], ws["B7"], ws["C7"] = "Sheet Name", "Schedule", "Applicable? (Yes/No)"
    for cell in ws[7][:3]:
        cell.font = Font(bold=True, color=WHITE)
        cell.fill = PatternFill("solid", fgColor=BLUE)
    for r, (name, (_inputs, _checks, note)) in enumerate(STATUTORY_SHEETS.items(), 8):
        ws.cell(r, 1, name)
        ws.cell(r, 2, note)
        ws.cell(r, 3, "No")
        ws.cell(r, 3).fill = PatternFill("solid", fgColor=INPUT_YELLOW)
    _list_validation(ws, "C8:C20", ["Yes", "No"])
    rows = [
        ("Purpose", "Collect standardised financial and operational data for management reporting."),
        ("Start here", "Complete Entity_Profile and Data_Availability first. Then fill applicable schedules."),
        ("Register layout", "Core registers: row 1 title; row 2 note; row 4 headings; row 5 example; data from row 6. Statutory schedules: row 1 title; row 2 note; row 4 example; row 6 headings; data from row 7 to 306. Examples are never imported."),
        ("Statutory schedules", "GST, PF, ESIC and PT schedules are conditional. Mark each applicable schedule Yes in the Instructions register and Available in Data_Availability. Yellow columns are client inputs, grey columns are calculated checks, and the last three columns are auditor observation, auditee comment and Pending/Solved status."),
        ("Matching tolerance", "Instructions!C4 defaults to 10. GST return and 2B tax difference checks use this amount. A Review result is a prompt to examine the difference, not an automatic statutory violation."),
        ("PF / ESIC timing", "Enter Wage Month as an Excel date (displayed as MMM-YYYY). The 15th-of-following-month check is indicative only; verify applicable rules, extensions and due-date notifications before concluding late payment."),
        ("Form layout", "Entity_Profile, Data_Availability and Control_Totals use headings in row 4 and data from row 5. Entity_Profile responses are in column B."),
        ("Mandatory schedules", "Entity_Profile, Data_Availability, TB_Current and Cash_Bank."),
        ("Conditional / optional", "Complete only where applicable. Mark schedule status honestly; Not available is not Not applicable."),
        ("Reporting date", "Period end date in Entity_Profile is the ageing cut-off and reporting as-at date."),
        ("Formula cells", "Core-register formula cells are green; statutory check columns are grey. Do not overwrite formulas. Yellow cells are client inputs."),
        ("Trial Balance", "Preserve ledger codes, names and debit/credit values. Never insert a balancing figure to force agreement."),
        ("Ageing", "Enter party-wise closing balance and the five client-prepared ageing buckets. The buckets must total the closing balance; no invoice-level or date-based recalculation is performed."),
        ("Blank vs zero", "A blank means not supplied or not applicable; zero is an actual zero. Do not use zero to represent missing data."),
        ("Reconciliation", "Differences are visible for review and are never automatically adjusted. Cash_Bank: adjusted statement = statement balance - cheques issued not presented + deposits not credited + Other Items; enter Other Items positive when it increases the adjusted statement and negative when it decreases it."),
        ("Privacy", "Use secure approved channels. Do not send passwords or unnecessary personal identifiers. Do not upload real client data to public repositories."),
        ("Professional review", "Framework applicability, tax positions, legal obligations and accounting judgements require professional confirmation."),
    ]
    for r, (k, v) in enumerate(rows, 22):
        ws.cell(r, 1, k).font = Font(bold=True, color=NAVY)
        ws.cell(r, 1).fill = PatternFill("solid", fgColor=PALE_BLUE)
        ws.cell(r, 2, v).alignment = Alignment(wrap_text=True, vertical="top")
        ws.cell(r, 1).border = Border(bottom=THIN)
        ws.cell(r, 2).border = Border(bottom=THIN)
        ws.row_dimensions[r].height = 32


def generate(output: Path, mode: str = "universal", include_sheets: set[str] | None = None):
    valid = {item[0] for item in REGISTERS}
    if mode not in {"universal", "custom"}:
        raise ValueError("mode must be 'universal' or 'custom'")
    if mode == "custom":
        include_sheets = set(include_sheets or set()) | ALWAYS_INCLUDED
        unknown = include_sheets - (valid | ALWAYS_INCLUDED)
        if unknown:
            raise ValueError(f"Unknown sheet names: {', '.join(sorted(unknown))}")
    else:
        include_sheets = set(valid) | ALWAYS_INCLUDED

    wb = Workbook()
    wb.remove(wb.active)
    _make_instructions(wb)

    # Form sheets are created in their defined order.
    _make_entity_profile(wb)
    _make_availability(wb)

    for name, status, headers, widths, note in REGISTERS:
        if name in include_sheets:
            _make_register(wb, name, status, headers, widths, note)

    _make_control_totals(wb)
    _apply_formulas(wb)

    # Reorder client-facing sheets; technical metadata is hidden and excluded from client sheet count.
    ordered = [wb[name] for name in SHEET_ORDER if name in wb.sheetnames]
    wb._sheets = ordered

    meta = wb.create_sheet("_MIS_METADATA")
    metadata = [
        ("Schema_ID", SCHEMA_ID),
        ("Template_Version", TEMPLATE_VERSION),
        ("Workbook_Mode", mode),
        ("Included_Sheets", ",".join(name for name in SHEET_ORDER if name in wb.sheetnames)),
        ("Excluded_Sheets", ",".join(sorted(valid - include_sheets))),
        ("Generated_At", datetime.now().isoformat(timespec="seconds")),
    ]
    for row in metadata:
        meta.append(list(row))
    meta.sheet_state = "veryHidden"

    for ws in wb.worksheets:
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.sheet_view.zoomScale = 85
        ws.oddFooter.center.text = "MIS Studio | Confidential Client Information"
        ws.oddFooter.right.text = "Page &P of &N"

    output.parent.mkdir(parents=True, exist_ok=True)
    wb.save(output)
    return output


def main():
    parser = argparse.ArgumentParser(description="Generate MIS Studio client data collection workbook.")
    parser.add_argument("--mode", choices=("universal", "custom"), default="universal")
    parser.add_argument("--include-sheets", default="", help="Comma-separated schedule sheet names for custom mode.")
    parser.add_argument("--output", default="", help="Output .xlsx path.")
    args = parser.parse_args()

    included = {name.strip() for name in args.include_sheets.split(",") if name.strip()}
    filename = args.output or (
        "MIS_Studio_Client_Data_Collection_v1.3.xlsx" if args.mode == "universal"
        else "MIS_Studio_Client_Data_Collection_Custom_v1.3.xlsx"
    )
    path = generate(Path(filename), args.mode, included)
    print(f"Created: {path.resolve()}")
    print(f"Schema: {SCHEMA_ID} | Version: {TEMPLATE_VERSION} | Mode: {args.mode}")


if __name__ == "__main__":
    main()
