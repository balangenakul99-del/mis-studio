"""Strict typed validation and deterministic formula recomputation for client workbooks."""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from openpyxl.utils.datetime import from_excel

FORMULA_VERSION = "1.3"


def parse_decimal(value: Any) -> Decimal | None:
    """Return Decimal, None for blank; reject booleans, non-finite and malformed values."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, bool):
        raise ValueError("Boolean is not a numeric amount.")
    if isinstance(value, Decimal):
        result = value
    elif isinstance(value, (int, float)):
        result = Decimal(str(value))
    elif isinstance(value, str):
        text = value.strip().replace(",", "").replace("₹", "").replace(" ", "")
        if text.startswith("(") and text.endswith(")"):
            text = "-" + text[1:-1]
        try:
            result = Decimal(text)
        except InvalidOperation as exc:
            raise ValueError("Invalid numeric value.") from exc
    else:
        raise ValueError("Invalid numeric value.")
    if not result.is_finite():
        raise ValueError("Numeric value must be finite.")
    return result


def parse_date(value: Any) -> date | None:
    """Accept native dates and valid Excel serial dates; reject ambiguous text."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, bool):
        raise ValueError("Date must be stored as an Excel date.")
    if isinstance(value, (int, float, Decimal)):
        try:
            serial = Decimal(str(value))
            if not serial.is_finite() or serial < 1 or serial > 2958465:
                raise ValueError
            converted = from_excel(float(serial))
            if isinstance(converted, datetime):
                return converted.date()
            if isinstance(converted, date):
                return converted
        except (TypeError, ValueError, OverflowError):
            pass
    raise ValueError("Date must be stored as an Excel date or valid Excel serial.")


NUMERIC_FIELDS = {
    "TB_Current": {"Opening Debit", "Opening Credit", "Period Debit", "Period Credit", "Closing Debit", "Closing Credit"},
    "TB_Comparative": {"Opening Debit", "Opening Credit", "Period Debit", "Period Credit", "Closing Debit", "Closing Credit"},
    "Salary_Register": {"Present Days", "Week off", "PH", "PL", "CL", "SL", "Actual Basic", "Actual DA", "Actual HRA", "Actual CONV", "Actual TA", "Actual SP.ALL", "Actual OTHER.ALL", "Actual BONUS", "Actual SITE.ALLOW.", "Actual ARREARS", "Actual FUEL ALLOW.", "Basic", "DA", "HRA", "CONV", "TA", "SP.ALL", "OTHER.ALL", "BONUS", "SITE.ALLOW.", "ARREARS", "FUEL ALLOW.", "OT HRS", "Overtime/Pib", "Diff.Basic", "PF", "ESI", "PT", "IT", "LWF", "Other Deduction", "Food", "Loan", "Advance", "Deduction 1"},
    "Debtor_Ageing": {"Closing Balance", "0-45", "46-90", "91-180", "181-365", "Remaining (Oldest)"},
    "Creditor_Ageing": {"Closing Balance", "0-45", "46-90", "91-180", "181-365", "Remaining (Oldest)"},
    "Inventory": {"Quantity", "Unit Cost", "Net Realisable Value (total)"},
    "Fixed_Assets": {"Opening Cost", "Additions", "Disposals (cost)", "Opening Acc. Depreciation", "Depreciation for Period", "Acc. Depreciation on Disposals"},
    "Borrowings": {"Sanctioned Amount", "Opening Balance", "Drawn", "Repaid", "Interest Rate % p.a.", "Interest for Period", "EMI / Instalment", "Due within 12 Months"},
    "Cash_Bank": {"Balance as per Books", "Balance as per Statement", "Cheques Issued not Presented", "Deposits not Credited", "Other Items (+/-)"},
    "Sales": {"Quantity", "Rate", "Taxable Value", "CGST", "SGST", "IGST"},
    "Purchases": {"Quantity", "Rate", "Taxable Value", "CGST", "SGST", "IGST"},
    "Budget_Forecast": {"Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec", "Jan", "Feb", "Mar"},
    "Segments": {"Revenue", "Direct Cost", "Allocated Cost", "Headcount"},
    "GST": {"Outward Taxable as per Books", "Outward Taxable as per GSTR-1", "Output Tax", "ITC as per Books", "ITC as per GSTR-2B", "Tax Paid in Cash"},
    "TDS_TCS_Income_Tax": {"Amount as per Books", "Amount Paid / Credited"},
    "Related_Parties": {"Transaction Value", "Closing Balance"},
    "Contingencies": {"Amount"},
    "Operational_KPIs": {"Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec", "Jan", "Feb", "Mar"},
    "Control_Totals": {"Schedule Total", "TB / Source Total"},
    "GST_Books_Not_2B": {"Taxable Value", "IGST", "CGST", "SGST"},
    "GST_2B_Not_Books": {"Taxable Value", "IGST", "CGST", "SGST"},
    "GST_1_vs_3B": {"GSTR-1 IGST", "GSTR-1 CGST", "GSTR-1 SGST", "GSTR-3B IGST", "GSTR-3B CGST", "GSTR-3B SGST"},
    "GST_Credit_Ledger": {"Opening", "Addition", "Utilisation"},
    "GST_2B_Amount_Mismatch": {"Books Invoice Value", "Books CGST", "Books SGST", "Books IGST", "Portal Invoice Value", "Portal CGST", "Portal SGST", "Portal IGST"},
    "GST_RCM_Invoice": {"Invoice Value"},
    "GST_RCM_Pending": {"Gross Total"},
    "PF_Contribution": {"Employee Contribution", "Employer Contribution", "Admin Charges", "Challan Amount"},
    "ESIC_Contribution": {"Employee Contribution", "Employer Contribution", "Challan Amount"},
    "ESIC_Short_NonDeduction": {"Gross Amount"},
    "PF_Short_NonDeduction": {"Gross Amount"},
    "PT_NonDeduction": {"PT Amount Not Deducted"},
}

DATE_FIELDS = {

    "Inventory": {"Last Movement Date"},
    "Fixed_Assets": {"Put to Use Date"},
    "Borrowings": {"Maturity Date"},
    "Sales": {"Invoice Date"},
    "Purchases": {"Invoice Date"},
    "GST": {"Filing Date"},
    "TDS_TCS_Income_Tax": {"Payment Date"},
    "Contingencies": {"Expected Date"},
    "GST_Books_Not_2B": {"Invoice Date"},
    "GST_2B_Not_Books": {"Invoice Date"},
    "GST_2B_Amount_Mismatch": {"Invoice Date"},
    "GST_RCM_Invoice": {"Invoice Date"},
    "GST_RCM_Pending": {"Invoice Date"},
    "PF_Contribution": {"Wage Month", "Date of Payment"},
    "ESIC_Contribution": {"Wage Month", "Date of Payment"},
}

FORMULA_FIELDS = {
    "Salary_Register": {"Actual Gross", "Gross Income", "Gross Deduction", "Net Amount"},

    "Inventory": {"Stock Value (auto)", "Age in Days (auto)"},
    "Fixed_Assets": {"Closing Cost (auto)", "Closing Acc. Depreciation (auto)", "Net Block (auto)"},
    "Borrowings": {"Closing Balance (auto)"},
    "Cash_Bank": {"Unreconciled Difference (auto)"},
    "Sales": {"Invoice Total (auto)"},
    "Purchases": {"Invoice Total (auto)"},
    "Budget_Forecast": {"Total (auto)"},
    "Segments": {"Result (auto)"},
    "GST": {"Difference (auto)", "ITC Difference (auto)"},
    "TDS_TCS_Income_Tax": {"Difference (auto)"},
    "Control_Totals": {"Difference"},
}


def _sum_if_any(values: list[Decimal | None]) -> Decimal | None:
    if all(value is None for value in values):
        return None
    return sum((value or Decimal(0) for value in values), Decimal(0))


def _number(values: dict[str, Any], key: str) -> Decimal | None:
    return parse_decimal(values.get(key))


def _sum_fields(values: dict[str, Any], fields: tuple[str, ...]) -> Decimal | None:
    return _sum_if_any([_number(values, field) for field in fields])


def _difference(values: dict[str, Any], left: str, right: str) -> Decimal | None:
    result = _sum_fields(values, (left, right))
    if result is None:
        return None
    return (_number(values, left) or Decimal(0)) - (_number(values, right) or Decimal(0))


def _formula_values(sheet: str, values: dict[str, Any], period_end: date | None) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if sheet == "Salary_Register":
        actual_components = (
            "Actual Basic", "Actual DA", "Actual HRA", "Actual CONV", "Actual TA",
            "Actual SP.ALL", "Actual OTHER.ALL", "Actual BONUS", "Actual SITE.ALLOW.",
            "Actual ARREARS", "Actual FUEL ALLOW.",
        )
        income_components = (
            "Basic", "DA", "HRA", "CONV", "TA", "SP.ALL", "OTHER.ALL", "BONUS",
            "SITE.ALLOW.", "ARREARS", "FUEL ALLOW.", "Overtime/Pib", "Diff.Basic",
        )
        deduction_components = (
            "PF", "ESI", "PT", "IT", "LWF", "Other Deduction", "Food", "Loan",
            "Advance", "Deduction 1",
        )
        out["Actual Gross"] = _sum_fields(values, actual_components)
        out["Gross Income"] = _sum_fields(values, income_components)
        out["Gross Deduction"] = _sum_fields(values, deduction_components)
        income = out["Gross Income"]
        deductions = out["Gross Deduction"]
        out["Net Amount"] = None if income is None or deductions is None else income - deductions

    elif sheet == "Inventory":
        qty, cost = _number(values, "Quantity"), _number(values, "Unit Cost")
        out["Stock Value (auto)"] = None if qty is None or cost is None else qty * cost
        movement = parse_date(values.get("Last Movement Date"))
        out["Age in Days (auto)"] = None if movement is None or period_end is None else max(0, (period_end - movement).days)

    elif sheet == "Fixed_Assets":
        cost = _sum_fields(values, ("Opening Cost", "Additions", "Disposals (cost)"))
        dep = _sum_fields(values, ("Opening Acc. Depreciation", "Depreciation for Period", "Acc. Depreciation on Disposals"))
        out["Closing Cost (auto)"] = None if cost is None else (_number(values, "Opening Cost") or Decimal(0)) + (_number(values, "Additions") or Decimal(0)) - (_number(values, "Disposals (cost)") or Decimal(0))
        out["Closing Acc. Depreciation (auto)"] = None if dep is None else (_number(values, "Opening Acc. Depreciation") or Decimal(0)) + (_number(values, "Depreciation for Period") or Decimal(0)) - (_number(values, "Acc. Depreciation on Disposals") or Decimal(0))
        out["Net Block (auto)"] = None if out["Closing Cost (auto)"] is None or out["Closing Acc. Depreciation (auto)"] is None else out["Closing Cost (auto)"] - out["Closing Acc. Depreciation (auto)"]

    elif sheet == "Borrowings":
        opening = _sum_fields(values, ("Opening Balance", "Drawn", "Repaid"))
        out["Closing Balance (auto)"] = None if opening is None else (_number(values, "Opening Balance") or Decimal(0)) + (_number(values, "Drawn") or Decimal(0)) - (_number(values, "Repaid") or Decimal(0))

    elif sheet == "Cash_Bank":
        nums = [_number(values, key) for key in ("Balance as per Books", "Balance as per Statement", "Cheques Issued not Presented", "Deposits not Credited", "Other Items (+/-)")]
        out["Unreconciled Difference (auto)"] = None if all(value is None for value in nums) else (nums[0] or Decimal(0)) - ((nums[1] or Decimal(0)) - (nums[2] or Decimal(0)) + (nums[3] or Decimal(0)) + (nums[4] or Decimal(0)))

    elif sheet in {"Sales", "Purchases"}:
        out["Invoice Total (auto)"] = _sum_fields(values, ("Taxable Value", "CGST", "SGST", "IGST"))

    elif sheet == "Budget_Forecast":
        out["Total (auto)"] = _sum_fields(values, ("Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec", "Jan", "Feb", "Mar"))

    elif sheet == "Segments":
        components = _sum_fields(values, ("Revenue", "Direct Cost", "Allocated Cost"))
        out["Result (auto)"] = None if components is None else (_number(values, "Revenue") or Decimal(0)) - (_number(values, "Direct Cost") or Decimal(0)) - (_number(values, "Allocated Cost") or Decimal(0))

    elif sheet == "GST":
        out["Difference (auto)"] = _difference(values, "Outward Taxable as per Books", "Outward Taxable as per GSTR-1")
        out["ITC Difference (auto)"] = _difference(values, "ITC as per Books", "ITC as per GSTR-2B")

    elif sheet == "TDS_TCS_Income_Tax":
        out["Difference (auto)"] = _difference(values, "Amount as per Books", "Amount Paid / Credited")

    elif sheet == "Control_Totals":
        left = _number(values, "Schedule Total")
        right = _number(values, "TB / Source Total")
        out["Difference"] = None if left is None or right is None else left - right

    return out


def _expected_salary_formulas(row: int) -> dict[str, str]:
    """Canonical v1.3 salary formulas; used to detect altered gross/net calculations."""
    return {
        "Actual Gross": f'=IF(COUNTA(T{row}:AD{row})=0,"",SUM(T{row}:AD{row}))',
        "Gross Income": f'=IF(COUNTA(AF{row}:AS{row})=0,"",SUM(AF{row}:AP{row},AR{row}:AS{row}))',
        "Gross Deduction": f'=IF(COUNTA(AU{row}:BD{row})=0,"",SUM(AU{row}:BD{row}))',
        "Net Amount": f'=IF(OR(AT{row}="",BE{row}=""),"",AT{row}-BE{row})',
    }


def validate_and_calculate(schedules: dict[str, list[dict[str, Any]]], period_end_value: Any, matching_tolerance: Any = Decimal("10")):
    """Return calculated rows and safe findings; raw schedule values are never modified."""
    findings: list[dict[str, Any]] = []
    calculated: dict[str, list[dict[str, Any]]] = {}
    try:
        period_end = parse_date(period_end_value)
    except ValueError:
        period_end = None

    try:
        tolerance = parse_decimal(matching_tolerance)
    except ValueError:
        tolerance = Decimal("10")
    if tolerance is None or tolerance < 0:
        tolerance = Decimal("10")
    portal_credit_closings: dict[tuple[str, str, str], Decimal] = {}
    for record in schedules.get("GST_Credit_Ledger", []):
        values = record["values"]
        if str(values.get("Source (Portal/Books)", "")).strip() != "Portal":
            continue
        month_key = str(values.get("Month", "")).strip()
        tax_key = str(values.get("Tax Head (IGST/CGST/SGST)", "")).strip()
        try:
            opening, addition, utilisation = (_number(values, key) for key in ("Opening", "Addition", "Utilisation"))
        except ValueError:
            continue
        if month_key and tax_key:
            key = (month_key, tax_key, "Portal")
            closing = (opening or Decimal(0)) + (addition or Decimal(0)) - (utilisation or Decimal(0))
            portal_credit_closings[key] = portal_credit_closings.get(key, Decimal(0)) + closing

    for sheet, records in schedules.items():
        numeric_fields = NUMERIC_FIELDS.get(sheet, set())
        date_fields = DATE_FIELDS.get(sheet, set())
        formula_fields = FORMULA_FIELDS.get(sheet, set())
        output_rows = []
        for record in records:
            values = record["values"]
            invalid_fields: set[str] = set()
            for field in numeric_fields:
                raw = values.get(field)
                if raw is None or (isinstance(raw, str) and not raw.strip()):
                    continue
                try:
                    parse_decimal(raw)
                except ValueError:
                    invalid_fields.add(field)
                    findings.append({"severity": "Error", "code": "NUMERIC_INVALID", "message": "A numeric field contains an invalid value.", "sheet": sheet, "row": record["source_row"]})
            for field in date_fields:
                raw = values.get(field)
                if raw is None or (isinstance(raw, str) and not raw.strip()):
                    continue
                try:
                    parse_date(raw)
                except ValueError:
                    invalid_fields.add(field)
                    findings.append({"severity": "Error", "code": "DATE_INVALID", "message": "A date field is not stored as a valid Excel date.", "sheet": sheet, "row": record["source_row"]})
            for field in formula_fields:
                raw = values.get(field)
                if raw is not None and not (isinstance(raw, str) and raw.startswith("=")):
                    findings.append({"severity": "Error", "code": "FORMULA_FIELD_OVERWRITTEN", "message": "A calculated field was overwritten; the supplied value was not used.", "sheet": sheet, "row": record["source_row"]})
                    invalid_fields.add(field)

            row_calculated = {} if invalid_fields else _formula_values(sheet, values, period_end)

            if sheet == "Sales" and not invalid_fields:
                customer = values.get("Customer Name")
                if customer is None or (isinstance(customer, str) and not customer.strip()):
                    findings.append({"severity": "Error", "code": "SALES_CUSTOMER_NAME_MISSING", "message": "Customer Name is required for each populated sales register row.", "sheet": sheet, "row": record["source_row"]})

            if sheet == "Salary_Register" and not invalid_fields:
                has_salary_inputs = any(
                    value is not None and not (isinstance(value, str) and not value.strip())
                    for key, value in values.items() if key not in formula_fields
                )
                if has_salary_inputs:
                    employee_id = values.get("ID")
                    if employee_id is None or (isinstance(employee_id, str) and not employee_id.strip()):
                        findings.append({"severity": "Error", "code": "PAYROLL_EMPLOYEE_ID_MISSING", "message": "Employee ID is required for each populated salary register row.", "sheet": sheet, "row": record["source_row"]})
                    # Row 5 is the replaceable example slot and has no prefilled formulas.
                    if record["source_row"] >= 6:
                        for field_name, expected_formula in _expected_salary_formulas(record["source_row"]).items():
                            supplied_formula = values.get(field_name)
                            if supplied_formula is None:
                                findings.append({"severity": "Error", "code": "PAYROLL_GROSS_NET_FORMULA_MISMATCH", "message": f"{field_name} formula is missing; restore the standard gross/net calculation.", "sheet": sheet, "row": record["source_row"]})
                            elif isinstance(supplied_formula, str) and supplied_formula.startswith("="):
                                if "".join(supplied_formula.upper().split()) != "".join(expected_formula.upper().split()):
                                    findings.append({"severity": "Error", "code": "PAYROLL_GROSS_NET_FORMULA_MISMATCH", "message": f"{field_name} formula differs from the standard payroll calculation.", "sheet": sheet, "row": record["source_row"]})

                    pf_account = values.get("PF A/c No.")
                    uan = values.get("UAN No")
                    has_pf_identifier = any(
                        item is not None and str(item).strip()
                        for item in (pf_account, uan)
                    )
                    pf_wages = (_number(values, "Basic") or Decimal(0)) + (_number(values, "DA") or Decimal(0))
                    pf_deduction = _number(values, "PF")
                    if has_pf_identifier and pf_wages > 0 and (pf_deduction is None or pf_deduction == 0):
                        findings.append({"severity": "Warning", "code": "PAYROLL_PF_DEDUCTION_MISSING", "message": "PF account/UAN details and positive Basic plus DA are present, but employee PF deduction is blank or zero; verify PF coverage and deduction.", "sheet": sheet, "row": record["source_row"]})
            if sheet in {"GST_Books_Not_2B", "GST_2B_Not_Books", "GST_RCM_Invoice"}:
                gstin = values.get("GSTIN")
                if gstin is not None and str(gstin).strip() and len(str(gstin).strip()) != 15:
                    findings.append({"severity": "Warning", "code": "GSTIN_LENGTH_REVIEW", "message": "GSTIN is not 15 characters; review the identifier.", "sheet": sheet, "row": record["source_row"]})
            if sheet == "GST_GSTIN_Master":
                wrong = values.get("Wrong GSTIN (blank if missing)")
                correct = values.get("Correct GSTIN")
                for gstin in (wrong, correct):
                    if gstin is not None and str(gstin).strip() and len(str(gstin).strip()) != 15:
                        findings.append({"severity": "Warning", "code": "GSTIN_LENGTH_REVIEW", "message": "GSTIN is not 15 characters; review the identifier.", "sheet": sheet, "row": record["source_row"]})
                if wrong and correct and len(str(wrong).strip()) >= 12 and len(str(correct).strip()) >= 12 and str(wrong).strip()[2:12] != str(correct).strip()[2:12]:
                    findings.append({"severity": "Warning", "code": "GSTIN_PAN_REVIEW", "message": "The PAN portion of the GSTIN values differs; review the master data.", "sheet": sheet, "row": record["source_row"]})
            if sheet == "GST_1_vs_3B" and not invalid_fields:
                g1 = _sum_fields(values, ("GSTR-1 IGST", "GSTR-1 CGST", "GSTR-1 SGST"))
                g3 = _sum_fields(values, ("GSTR-3B IGST", "GSTR-3B CGST", "GSTR-3B SGST"))
                if g1 is not None and g3 is not None and abs(g1 - g3) > tolerance:
                    findings.append({"severity": "Warning", "code": "GST_RETURN_DIFFERENCE_REVIEW", "message": "GSTR-1 and GSTR-3B totals differ; review the difference against the workbook tolerance.", "sheet": sheet, "row": record["source_row"]})
            if sheet == "GST_2B_Amount_Mismatch" and not invalid_fields:
                books = _sum_fields(values, ("Books CGST", "Books SGST", "Books IGST"))
                portal = _sum_fields(values, ("Portal CGST", "Portal SGST", "Portal IGST"))
                if books is not None and portal is not None and abs(books - portal) > tolerance:
                    findings.append({"severity": "Warning", "code": "GST_2B_TAX_DIFFERENCE_REVIEW", "message": "Books and portal tax amounts differ; review the invoice against the workbook tolerance.", "sheet": sheet, "row": record["source_row"]})
            if sheet in {"PF_Contribution", "ESIC_Contribution"} and not invalid_fields:
                fields = ("Employee Contribution", "Employer Contribution", "Admin Charges") if sheet == "PF_Contribution" else ("Employee Contribution", "Employer Contribution")
                expected = _sum_fields(values, fields)
                challan = _number(values, "Challan Amount")
                if expected is not None and challan is not None:
                    row_calculated["Challan difference"] = expected - challan
                if expected is not None and challan is not None and abs(expected - challan) > tolerance:
                    findings.append({"severity": "Warning", "code": "STATUTORY_CHALLAN_DIFFERENCE_REVIEW", "message": "Challan amount differs from contribution components; review the difference.", "sheet": sheet, "row": record["source_row"]})
            if sheet in {"GST_Books_Not_2B", "GST_2B_Not_Books", "GST_RCM_Invoice"} and not invalid_fields:
                gstin = str(values.get("GSTIN") or "").strip()
                if gstin:
                    row_calculated["GSTIN check: length is 15"] = "OK" if len(gstin) == 15 else "Review"
            if sheet == "GST_GSTIN_Master" and not invalid_fields:
                wrong = str(values.get("Wrong GSTIN (blank if missing)") or "").strip()
                correct = str(values.get("Correct GSTIN") or "").strip()
                if wrong or correct:
                    if not correct:
                        check_value = "Missing in master"
                    elif len(correct) != 15 or (wrong and len(wrong) != 15):
                        check_value = "Review length"
                    elif wrong and wrong[2:12] != correct[2:12]:
                        check_value = "PAN differs"
                    else:
                        check_value = "OK"
                    row_calculated["Check: length, missing in master, or PAN (characters 3-12) differs"] = check_value
            if sheet == "GST_Credit_Ledger" and not invalid_fields:
                opening, addition, utilisation = (_number(values, key) for key in ("Opening", "Addition", "Utilisation"))
                if any(value is not None for value in (opening, addition, utilisation)):
                    closing = (opening or Decimal(0)) + (addition or Decimal(0)) - (utilisation or Decimal(0))
                    row_calculated["Closing = Opening + Addition - Utilisation"] = closing
                    if str(values.get("Source (Portal/Books)", "")).strip() == "Books":
                        key = (str(values.get("Month", "")).strip(), str(values.get("Tax Head (IGST/CGST/SGST)", "")).strip(), "Portal")
                        portal_closing = portal_credit_closings.get(key)
                        if portal_closing is not None:
                            row_calculated["Books less Portal closing (on Books rows)"] = closing - portal_closing
            if sheet in {"PF_Contribution", "ESIC_Contribution"} and not invalid_fields:
                wage_month = parse_date(values.get("Wage Month"))
                payment_date = parse_date(values.get("Date of Payment"))
                if wage_month is not None:
                    due_date = date(wage_month.year + (1 if wage_month.month == 12 else 0), 1 if wage_month.month == 12 else wage_month.month + 1, 15)
                    row_calculated.update({"Due Date: 15th of following month": due_date, "Payment check: on time/late/not paid": "Not paid" if payment_date is None else "On time" if payment_date <= due_date else "Late"})
            if sheet == "GST_1_vs_3B" and not invalid_fields:
                g1 = _sum_fields(values, ("GSTR-1 IGST", "GSTR-1 CGST", "GSTR-1 SGST"))
                g3 = _sum_fields(values, ("GSTR-3B IGST", "GSTR-3B CGST", "GSTR-3B SGST"))
                if g1 is not None and g3 is not None:
                    diff = g1 - g3
                    row_calculated.update({"Difference: total GSTR-1 less total GSTR-3B": diff, "Check: Review if above tolerance": "Review" if abs(diff) > tolerance else "OK"})
            if sheet == "GST_2B_Amount_Mismatch" and not invalid_fields:
                books = _sum_fields(values, ("Books CGST", "Books SGST", "Books IGST"))
                portal = _sum_fields(values, ("Portal CGST", "Portal SGST", "Portal IGST"))
                if books is not None and portal is not None:
                    diff = books - portal
                    row_calculated.update({"GST difference: books tax less portal tax": diff, "Check: Review if above tolerance": "Review" if abs(diff) > tolerance else "OK"})
            # Party-wise ageing is client-prepared. Check only that the five buckets add to Closing Balance.
            if sheet in {"Debtor_Ageing", "Creditor_Ageing"} and not invalid_fields:
                bucket_names = ("0-45", "46-90", "91-180", "181-365", "Remaining (Oldest)")
                closing = _number(values, "Closing Balance")
                bucket_values = [_number(values, name) for name in bucket_names]
                if closing is not None:
                    if any(value is None for value in bucket_values):
                        findings.append({"severity": "Warning", "code": "AGEING_TOTAL_INCOMPLETE", "message": "Closing Balance is supplied, but one or more ageing buckets are blank; enter zero where a bucket has no balance.", "sheet": sheet, "row": record["source_row"]})
                    elif sum(bucket_values, Decimal(0)).quantize(Decimal("0.01")) != closing.quantize(Decimal("0.01")):
                        findings.append({"severity": "Error", "code": "AGEING_TOTAL_MISMATCH", "message": "The five ageing buckets do not add up to Closing Balance (rounded to two decimal places).", "sheet": sheet, "row": record["source_row"]})

            # Do not calculate a row from malformed inputs. Raw values remain available for correction.
            output_rows.append({
                "source_sheet": sheet,
                "source_row": record["source_row"],
                "formula_version": FORMULA_VERSION,
                "values": row_calculated,
            })
        if output_rows:
            calculated[sheet] = output_rows
    return calculated, findings
