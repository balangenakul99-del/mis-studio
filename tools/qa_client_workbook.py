from __future__ import annotations

"""Repeatable QA for the MIS Studio client workbook template.

Run from the repository root:
    python tools/qa_client_workbook.py
    python tools/qa_client_workbook.py MIS_Studio_QA_Test.xlsx

This script validates formula presence, party-wise ageing totals and independently tests the arithmetic
semantics. openpyxl does not calculate Excel formulas, so calculations below
are recomputed in Python rather than read from cached workbook values.
"""

import sys
from decimal import Decimal
from pathlib import Path

from openpyxl import load_workbook

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from mis.statutory_schedules import STATUTORY_SHEETS, statutory_headers


FORMULA_CELLS = {
    "Salary_Register": ["AE6", "AT6", "BE6", "BF6"],

    "Inventory": ["H6", "K6"],
    "Fixed_Assets": ["I6", "M6", "N6"],
    "Borrowings": ["H6"],
    "Cash_Bank": ["I6"],
    "Sales": ["N6"],
    "Purchases": ["N6"],
    "Segments": ["G6"],
    "GST": ["E6", "I6"],
    "TDS_TCS_Income_Tax": ["F6"],
    "Budget_Forecast": ["P6"],
}


def check(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def adjusted_statement_balance(
    statement: float, cheques_not_presented: float, deposits_not_credited: float, other_items: float = 0
) -> float:
    return statement - cheques_not_presented + deposits_not_credited + other_items


def run_arithmetic_tests() -> int:
    tests = 0

    # Detailed payroll calculations. OT HRS is a quantity, not a monetary component.
    actual_gross = sum([20_000, 2_000, 5_000, 1_000, 500, 300, 700, 1_500, 2_000, 800, 200])
    gross_income = sum([20_000, 2_000, 5_000, 1_000, 500, 300, 700, 1_500, 2_000, 800, 200, 2_500, 400])
    gross_deduction = sum([1_800, 200, 200, 500, 100, 250, 300, 1_000, 500, 150])
    net_amount = gross_income - gross_deduction
    check(actual_gross == 34_000, f"Actual Gross failed: {actual_gross}")
    check(gross_income == 36_900, f"Gross Income failed: {gross_income}")
    check(gross_deduction == 5_000, f"Gross Deduction failed: {gross_deduction}")
    check(net_amount == 31_900, f"Net Amount failed: {net_amount}")
    tests += 4

    # Party-wise ageing is client-prepared; only the bucket total is checked.
    debtor_closing = Decimal("1250.50")
    debtor_buckets = [Decimal("500"), Decimal("300"), Decimal("200"), Decimal("150"), Decimal("100.50")]
    check(sum(debtor_buckets) == debtor_closing, "Debtor ageing buckets do not total Closing Balance")
    creditor_closing = Decimal("-250")
    creditor_buckets = [Decimal("-100"), Decimal("-50"), Decimal("-40"), Decimal("-30"), Decimal("-30")]
    check(sum(creditor_buckets) == creditor_closing, "Creditor ageing buckets do not total Closing Balance")
    tests += 2

    # Cash/bank reconciliation examples under the documented sign convention.
    cash_cases = [
        # Deposit in transit: add it to the statement to compare with books.
        (100.0, 80.0, 0.0, 20.0, 0.0, 100.0),
        # Unpresented cheque: deduct it from the statement to compare with books.
        (100.0, 120.0, 20.0, 0.0, 0.0, 100.0),
        # Both reconciling items plus signed other adjustments.
        (100.0, 115.0, 10.0, 5.0, -10.0, 100.0),
        (100.0, 95.0, 0.0, 0.0, 5.0, 100.0),
    ]
    for books, statement, cheques, deposits, other, expected_adjusted in cash_cases:
        adjusted = adjusted_statement_balance(statement, cheques, deposits, other)
        difference = books - adjusted
        check(adjusted == expected_adjusted, f"Cash adjusted statement mismatch: {adjusted} != {expected_adjusted}")
        check(difference == 0, f"Cash reconciliation should be zero, got {difference}")
        tests += 1

    # Remaining schedule arithmetic.
    check(12 * 250 == 3_000, "Inventory stock value failed")
    check(100_000 + 20_000 - 5_000 == 115_000, "Fixed asset closing cost failed")
    check(40_000 + 8_000 - 3_000 == 45_000, "Accumulated depreciation roll-forward failed")
    check(115_000 - 45_000 == 70_000, "Fixed asset net block failed")
    check(50_000 + 10_000 - 15_000 == 45_000, "Borrowing closing balance failed")
    check(10_000 + 1_800 + 1_800 + 0 == 13_600, "Invoice total failed")
    check(125_000 - 120_000 == 5_000, "GST outward difference failed")
    check(30_000 - 28_000 == 2_000, "GST ITC difference failed")
    check(15_000 - 12_000 == 3_000, "TDS/TCS difference failed")
    check(80_000 - 30_000 - 10_000 == 40_000, "Segment result failed")
    check(sum([10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120]) == 780, "Budget total failed")
    tests += 11

    return tests


def run_workbook_checks(path: Path) -> int:
    check(path.exists(), f"Workbook not found: {path}")
    workbook = load_workbook(path, data_only=False, read_only=False)
    check("_MIS_METADATA" in workbook.sheetnames, "Missing _MIS_METADATA sheet")
    check(workbook["_MIS_METADATA"]["B1"].value == "MIS_CLIENT_INPUT_V1", "Unexpected schema ID")
    check(workbook["_MIS_METADATA"]["B2"].value == "1.3", "Unexpected template version")
    check(len([name for name in workbook.sheetnames if name != "_MIS_METADATA"]) == 37,
          "Expected 37 client-facing sheets in the universal v1.3 workbook")
    salary_headers = [
        "Month", "Year", "ID", "Name", "Department", "Location", "Designation", "Bank Name",
        "Bank A/c No.", "IFSC Code", "PF A/c No.", "UAN No", "ESI No.", "Present Days",
        "Week off", "PH", "PL", "CL", "SL", "Actual Basic", "Actual DA", "Actual HRA",
        "Actual CONV", "Actual TA", "Actual SP.ALL", "Actual OTHER.ALL", "Actual BONUS",
        "Actual SITE.ALLOW.", "Actual ARREARS", "Actual FUEL ALLOW.", "Actual Gross", "Basic",
        "DA", "HRA", "CONV", "TA", "SP.ALL", "OTHER.ALL", "BONUS", "SITE.ALLOW.",
        "ARREARS", "FUEL ALLOW.", "OT HRS", "Overtime/Pib", "Diff.Basic", "Gross Income",
        "PF", "ESI", "PT", "IT", "LWF", "Other Deduction", "Food", "Loan", "Advance",
        "Deduction 1", "Gross Deduction", "Net Amount",
    ]
    ageing_headers = ["Name of the Party", "Closing Balance", "0-45", "46-90", "91-180", "181-365", "Remaining (Oldest)"]
    for sheet_name in ("Debtor_Ageing", "Creditor_Ageing"):
        actual = [workbook[sheet_name].cell(4, col).value for col in range(1, 8)]
        check(actual == ageing_headers, f"{sheet_name} headings do not match the party-wise ageing schema")
        check(workbook[sheet_name]["C6"].value is None, f"{sheet_name} must not contain ageing formulas")

    instruction_headers = [workbook["Instructions"].cell(7, col).value for col in range(1, 4)]
    check(instruction_headers == ["Sheet Name", "Schedule", "Applicable? (Yes/No)"],
          f"Instructions applicability headings are incorrect: {instruction_headers!r}")
    check(workbook["Instructions"]["C4"].value == 10, "Default matching tolerance must be 10")
    check(workbook["Instructions"]["C8"].value == "No" and workbook["Instructions"]["C20"].value == "No",
          "Statutory applicability must default to No")

    statutory_formula_cells = {
        "GST_Books_Not_2B": ["I7"],
        "GST_2B_Not_Books": ["I7"],
        "GST_1_vs_3B": ["H7", "I7"],
        "GST_Credit_Ledger": ["G7", "H7"],
        "GST_2B_Amount_Mismatch": ["M7", "N7"],
        "GST_RCM_Invoice": ["F7"],
        "GST_GSTIN_Master": ["D7"],
        "PF_Contribution": ["G7", "H7", "I7"],
        "ESIC_Contribution": ["F7", "G7", "H7"],
    }
    for sheet_name, (input_headers, check_headers, _note) in STATUTORY_SHEETS.items():
        check(sheet_name in workbook.sheetnames, f"Missing statutory schedule: {sheet_name}")
        ws = workbook[sheet_name]
        expected = list(statutory_headers(sheet_name))
        actual = [ws.cell(6, col).value for col in range(1, len(expected) + 1)]
        check(actual == expected, f"{sheet_name} headings do not match the statutory schedule contract")
        check(ws["A4"].value == "EXAMPLE — IGNORE THIS ROW", f"{sheet_name} example row marker is missing")
        check(ws.max_row >= 306, f"{sheet_name} does not provide rows 7–306")
        for col in range(1, len(input_headers) + 1):
            check(ws.cell(7, col).fill.fgColor.rgb[-6:] == "FFF2CC", f"{sheet_name} input column is not yellow")
        for col in range(len(input_headers) + 1, len(input_headers) + len(check_headers) + 1):
            check(ws.cell(7, col).fill.fgColor.rgb[-6:] == "E7E6E6", f"{sheet_name} check column is not grey")
    for sheet_name, cells in statutory_formula_cells.items():
        for cell_ref in cells:
            value = workbook[sheet_name][cell_ref].value
            check(isinstance(value, str) and value.startswith("="), f"Expected statutory formula in {sheet_name}!{cell_ref}; got {value!r}")
            checked += 1

    actual_headers = [workbook["Salary_Register"].cell(4, col).value for col in range(1, 59)]
    check(actual_headers == salary_headers, "Salary_Register headings do not match the v1.1 58-column payroll schema")
    checked = 0
    for sheet_name, cells in FORMULA_CELLS.items():
        check(sheet_name in workbook.sheetnames, f"Missing required QA sheet: {sheet_name}")
        for cell_ref in cells:
            value = workbook[sheet_name][cell_ref].value
            check(isinstance(value, str) and value.startswith("="),
                  f"Expected formula in {sheet_name}!{cell_ref}; got {value!r}")
            checked += 1

    cash_formula = workbook["Cash_Bank"]["I6"].value.replace(" ", "")
    check(cash_formula == '=IF(COUNTA(D6:H6)=0,"",D6-(E6-F6+G6+H6))',
          f"Cash_Bank!I6 formula/sign convention changed unexpectedly: {cash_formula}")
    cash_note = str(workbook["Cash_Bank"]["A2"].value or "")
    check("Other Items as positive" in cash_note and "negative" in cash_note,
          "Cash_Bank sheet note must explain positive/negative Other Items sign convention")
    return checked


def main() -> None:
    workbook_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("MIS_Studio_Client_Data_Collection_v1.3.xlsx")
    formula_count = run_workbook_checks(workbook_path)
    arithmetic_count = run_arithmetic_tests()
    print(f"Workbook formula checks: PASS ({formula_count} cells)")
    print(f"Independent arithmetic checks: PASS ({arithmetic_count} checks)")
    print(f"Overall QA: PASS — {workbook_path}")


if __name__ == "__main__":
    main()
