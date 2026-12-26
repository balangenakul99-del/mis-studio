from datetime import date, datetime
from decimal import Decimal
import unittest

from mis.importer.calculations import parse_decimal, parse_date, validate_and_calculate


def record(sheet, row, values):
    return {"source_sheet": sheet, "source_row": row, "values": values}


def salary_formulas(row):
    return {
        "Actual Gross": f'=IF(COUNTA(T{row}:AD{row})=0,"",SUM(T{row}:AD{row}))',
        "Gross Income": f'=IF(COUNTA(AF{row}:AS{row})=0,"",SUM(AF{row}:AP{row},AR{row}:AS{row}))',
        "Gross Deduction": f'=IF(COUNTA(AU{row}:BD{row})=0,"",SUM(AU{row}:BD{row}))',
        "Net Amount": f'=IF(OR(AT{row}="",BE{row}=""),"",AT{row}-BE{row})',
    }


class TypedValueTests(unittest.TestCase):
    def test_decimal_parsing_preserves_zero_and_negative_parentheses(self):
        self.assertEqual(parse_decimal(0), Decimal("0"))
        self.assertEqual(parse_decimal("(1,250.50)"), Decimal("-1250.50"))
        self.assertIsNone(parse_decimal(" "))
        with self.assertRaises(ValueError):
            parse_decimal("not an amount")
        with self.assertRaises(ValueError):
            parse_decimal(True)

    def test_dates_accept_excel_values_only(self):
        self.assertEqual(parse_date(datetime(2026, 12, 31, 12, 0)), date(2026, 12, 31))
        self.assertEqual(parse_date(date(2026, 12, 31)), date(2026, 12, 31))
        self.assertIsNone(parse_date(None))
        with self.assertRaises(ValueError):
            parse_date("31-12-2026")
        with self.assertRaises(ValueError):
            parse_date("31-12-2026")
        self.assertEqual(parse_date(46113), date(2026, 4, 1))
        self.assertEqual(parse_date(46113.5), date(2026, 4, 1))
        with self.assertRaises(ValueError):
            parse_date(0)


class FormulaEngineTests(unittest.TestCase):
    def test_salary_formulas_and_blank_vs_zero(self):
        schedules = {
            "Salary_Register": [
                record("Salary_Register", 6, {
                    **salary_formulas(6), "ID": "EMP-001",
                    "Actual Basic": 20000, "Actual DA": 2000,
                    "Basic": 20000, "DA": 2000, "Overtime/Pib": 2500, "Diff.Basic": 400,
                    "PF": 1800, "ESI": 0, "PT": 200, "IT": 500, "LWF": 100,
                    "Other Deduction": 0, "Food": 300, "Loan": 1000,
                    "Advance": 500, "Deduction 1": 150,
                }),
                record("Salary_Register", 7, {**salary_formulas(7), "ID": "EMP-002", "Basic": 0}),
                record("Salary_Register", 8, {}),
            ]
        }
        calculated, findings = validate_and_calculate(schedules, date(2026, 12, 31))
        self.assertEqual(findings, [])
        rows = calculated["Salary_Register"]
        self.assertEqual(rows[0]["values"]["Actual Gross"], Decimal("22000"))
        self.assertEqual(rows[0]["values"]["Gross Income"], Decimal("24900"))
        self.assertEqual(rows[0]["values"]["Gross Deduction"], Decimal("4550"))
        self.assertEqual(rows[0]["values"]["Net Amount"], Decimal("20350"))
        self.assertEqual(rows[1]["values"]["Gross Income"], Decimal("0"))
        self.assertIsNone(rows[1]["values"]["Net Amount"])
        self.assertIsNone(rows[2]["values"]["Actual Gross"])
        self.assertIsNone(rows[2]["values"]["Gross Income"])

    def test_targeted_sales_and_payroll_findings(self):
        schedules = {
            "Sales": [record("Sales", 12, {
                "Invoice No": "INV-12", "Customer Name": " ", "Taxable Value": 100,
            })],
            "Salary_Register": [record("Salary_Register", 18, {
                **salary_formulas(18),
                "ID": "", "Name": "Employee A", "PF A/c No.": "PF-001", "UAN No": "UAN-001",
                "Basic": 15000, "DA": 0, "PF": 0,
                "Net Amount": '=IF(OR(AT18="",BE18=""),"",AT18-BE18+100)',
            })],
        }
        _calculated, findings = validate_and_calculate(schedules, None)
        self.assertEqual(
            [item["code"] for item in findings],
            [
                "SALES_CUSTOMER_NAME_MISSING",
                "PAYROLL_EMPLOYEE_ID_MISSING",
                "PAYROLL_GROSS_NET_FORMULA_MISMATCH",
                "PAYROLL_PF_DEDUCTION_MISSING",
            ],
        )
        self.assertEqual([item["row"] for item in findings], [12, 18, 18, 18])

    def test_salary_pf_is_not_flagged_when_deduction_is_present(self):
        schedules = {"Salary_Register": [record("Salary_Register", 19, {
            **salary_formulas(19), "ID": "EMP-019", "Name": "Employee B",
            "PF A/c No.": "PF-019", "Basic": 15000, "DA": 0, "PF": 1800,
        })]}
        _calculated, findings = validate_and_calculate(schedules, None)
        self.assertEqual(findings, [])

    def test_party_ageing_only_checks_bucket_total(self):
        buckets = {"0-45": 100, "46-90": 50, "91-180": 25, "181-365": 10, "Remaining (Oldest)": 15}
        schedules = {
            "Debtor_Ageing": [
                record("Debtor_Ageing", 6, {"Name of the Party": "Customer A", "Closing Balance": 200, **buckets}),
                record("Debtor_Ageing", 7, {"Name of the Party": "Customer B", "Closing Balance": 100,
                    "0-45": 100, "46-90": 0, "91-180": 0, "181-365": 0, "Remaining (Oldest)": 0}),
                record("Debtor_Ageing", 8, {"Name of the Party": "Customer C", "Closing Balance": 100,
                    "0-45": 90, "46-90": 0, "91-180": 0, "181-365": 0, "Remaining (Oldest)": 0}),
            ],
            "Creditor_Ageing": [
                record("Creditor_Ageing", 6, {"Name of the Party": "Supplier A", "Closing Balance": -50,
                    "0-45": -20, "46-90": -10, "91-180": -10, "181-365": -5, "Remaining (Oldest)": -5}),
                record("Creditor_Ageing", 7, {"Name of the Party": "Supplier B", "Closing Balance": 100,
                    "0-45": 90, "46-90": 0, "91-180": 0, "181-365": 0, "Remaining (Oldest)": 0}),
            ],
        }
        calculated, findings = validate_and_calculate(schedules, None)
        self.assertEqual(calculated["Debtor_Ageing"][0]["values"], {})
        self.assertEqual(calculated["Creditor_Ageing"][0]["values"], {})
        self.assertEqual([f["code"] for f in findings], ["AGEING_TOTAL_MISMATCH", "AGEING_TOTAL_MISMATCH"])
        self.assertEqual([(f["sheet"], f["row"]) for f in findings], [("Debtor_Ageing", 8), ("Creditor_Ageing", 7)])

    def test_party_ageing_ignores_sub_paise_float_noise(self):
        schedules = {"Debtor_Ageing": [record("Debtor_Ageing", 7, {
            "Closing Balance": 957962.52, "0-45": 0, "46-90": 0,
            "91-180": 36818.070000000065, "181-365": 921144.45,
            "Remaining (Oldest)": 0,
        })]}
        _calculated, findings = validate_and_calculate(schedules, None)
        self.assertEqual(findings, [])

    def test_party_ageing_warns_when_bucket_is_blank(self):
        schedules = {"Debtor_Ageing": [record("Debtor_Ageing", 6, {
            "Closing Balance": 100, "0-45": 100, "46-90": 0, "91-180": None,
            "181-365": 0, "Remaining (Oldest)": 0,
        })]}
        calculated, findings = validate_and_calculate(schedules, None)
        self.assertEqual(findings[0]["code"], "AGEING_TOTAL_INCOMPLETE")
        self.assertEqual(findings[0]["severity"], "Warning")


    def test_gst_return_and_2b_checks_use_configured_tolerance(self):
        schedules = {
            "GST_1_vs_3B": [record("GST_1_vs_3B", 7, {"GSTR-1 IGST": 100, "GSTR-1 CGST": 20, "GSTR-1 SGST": 20, "GSTR-3B IGST": 100, "GSTR-3B CGST": 10, "GSTR-3B SGST": 10})],
            "GST_2B_Amount_Mismatch": [record("GST_2B_Amount_Mismatch", 7, {"Books CGST": 20, "Books SGST": 20, "Books IGST": 10, "Portal CGST": 10, "Portal SGST": 10, "Portal IGST": 10})],
        }
        calculated, findings = validate_and_calculate(schedules, None, Decimal("10"))
        self.assertEqual([item["code"] for item in findings], ["GST_RETURN_DIFFERENCE_REVIEW", "GST_2B_TAX_DIFFERENCE_REVIEW"])
        self.assertEqual(calculated["GST_1_vs_3B"][0]["values"]["Difference: total GSTR-1 less total GSTR-3B"], Decimal("20"))
        self.assertEqual(calculated["GST_1_vs_3B"][0]["values"]["Check: Review if above tolerance"], "Review")
        self.assertEqual(calculated["GST_2B_Amount_Mismatch"][0]["values"]["Check: Review if above tolerance"], "Review")

    def test_credit_ledger_recomputes_books_portal_closing_difference(self):
        schedules = {"GST_Credit_Ledger": [
            record("GST_Credit_Ledger", 7, {"Month": "Apr-26", "Source (Portal/Books)": "Portal", "Tax Head (IGST/CGST/SGST)": "IGST", "Opening": 100, "Addition": 50, "Utilisation": 20}),
            record("GST_Credit_Ledger", 8, {"Month": "Apr-26", "Source (Portal/Books)": "Books", "Tax Head (IGST/CGST/SGST)": "IGST", "Opening": 110, "Addition": 50, "Utilisation": 20}),
        ]}
        calculated, findings = validate_and_calculate(schedules, None)
        self.assertEqual(findings, [])
        self.assertEqual(calculated["GST_Credit_Ledger"][1]["values"]["Closing = Opening + Addition - Utilisation"], Decimal("140"))
        self.assertEqual(calculated["GST_Credit_Ledger"][1]["values"]["Books less Portal closing (on Books rows)"], Decimal("10"))

    def test_pf_payment_timing_is_indicative_and_challan_is_reconciled(self):
        schedules = {"PF_Contribution": [record("PF_Contribution", 7, {
            "Wage Month": date(2026, 11, 1), "Employee Contribution": 50, "Employer Contribution": 50,
            "Admin Charges": 5, "Challan Amount": 105, "Date of Payment": date(2026, 12, 16),
        })]}
        calculated, findings = validate_and_calculate(schedules, None)
        self.assertEqual(findings, [])
        values = calculated["PF_Contribution"][0]["values"]
        self.assertEqual(values["Due Date: 15th of following month"], date(2026, 12, 15))
        self.assertEqual(values["Payment check: on time/late/not paid"], "Late")

    def test_gstin_length_is_a_review_warning_not_an_error(self):
        schedules = {"GST_RCM_Invoice": [record("GST_RCM_Invoice", 7, {"GSTIN": "12345"})]}
        _calculated, findings = validate_and_calculate(schedules, None)
        self.assertEqual([item["code"] for item in findings], ["GSTIN_LENGTH_REVIEW"])
        self.assertEqual(findings[0]["severity"], "Warning")

    def test_cash_bank_sign_convention(self):
        schedules = {
            "Cash_Bank": [record("Cash_Bank", 6, {
                "Balance as per Books": 1000, "Balance as per Statement": 900,
                "Cheques Issued not Presented": 100, "Deposits not Credited": 50,
                "Other Items (+/-)": -10,
            })]
        }
        calculated, findings = validate_and_calculate(schedules, date(2026, 12, 31))
        self.assertEqual(findings, [])
        self.assertEqual(
            calculated["Cash_Bank"][0]["values"]["Unreconciled Difference (auto)"],
            Decimal("160"),
        )

    def test_fixed_assets_and_invoice_total(self):
        schedules = {
            "Fixed_Assets": [record("Fixed_Assets", 6, {
                "Opening Cost": 1000, "Additions": 200, "Disposals (cost)": 50,
                "Opening Acc. Depreciation": 300, "Depreciation for Period": 100,
                "Acc. Depreciation on Disposals": 20,
            })],
            "Sales": [record("Sales", 6, {
                "Customer Name": "Customer A", "Taxable Value": 1000, "CGST": 90, "SGST": 90, "IGST": 0,
            })],
        }
        calculated, findings = validate_and_calculate(schedules, date(2026, 12, 31))
        self.assertEqual(findings, [])
        fixed = calculated["Fixed_Assets"][0]["values"]
        self.assertEqual(fixed["Closing Cost (auto)"], Decimal("1150"))
        self.assertEqual(fixed["Closing Acc. Depreciation (auto)"], Decimal("380"))
        self.assertEqual(fixed["Net Block (auto)"], Decimal("770"))
        self.assertEqual(calculated["Sales"][0]["values"]["Invoice Total (auto)"], Decimal("1180"))

    def test_invalid_numeric_and_overwritten_formula_block_calculation(self):
        schedules = {
            "Cash_Bank": [record("Cash_Bank", 9, {
                "Balance as per Books": "unknown",
                "Balance as per Statement": 100,
                "Unreconciled Difference (auto)": 0,
            })]
        }
        calculated, findings = validate_and_calculate(schedules, date(2026, 12, 31))
        self.assertEqual(calculated["Cash_Bank"][0]["values"], {})
        self.assertEqual({f["code"] for f in findings}, {"NUMERIC_INVALID", "FORMULA_FIELD_OVERWRITTEN"})
        self.assertEqual(findings[0]["row"], 9)

    def test_control_total_difference(self):
        schedules = {"Control_Totals": [record("Control_Totals", 5, {
            "Schedule Total": 1250, "TB / Source Total": 1200,
            "Difference": "=IF(OR(B5=\"\",C5=\"\"),\"\",B5-C5)",
        })]}
        calculated, findings = validate_and_calculate(schedules, date(2026, 12, 31))
        self.assertEqual(findings, [])
        self.assertEqual(calculated["Control_Totals"][0]["values"]["Difference"], Decimal("50"))

    def test_gst_and_budget_formulas(self):
        schedules = {
            "GST": [record("GST", 6, {
                "Outward Taxable as per Books": 1000, "Outward Taxable as per GSTR-1": 900,
                "ITC as per Books": 300, "ITC as per GSTR-2B": 250,
            })],
            "Budget_Forecast": [record("Budget_Forecast", 6, {"Apr": 10, "May": 0, "Jun": 5})],
        }
        calculated, findings = validate_and_calculate(schedules, date(2026, 12, 31))
        self.assertEqual(findings, [])
        gst = calculated["GST"][0]["values"]
        self.assertEqual(gst["Difference (auto)"], Decimal("100"))
        self.assertEqual(gst["ITC Difference (auto)"], Decimal("50"))
        self.assertEqual(calculated["Budget_Forecast"][0]["values"]["Total (auto)"], Decimal("15"))


if __name__ == "__main__":
    unittest.main()
