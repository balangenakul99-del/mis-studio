from datetime import date, datetime
from decimal import Decimal
import unittest

from mis.importer.calculations import parse_decimal, parse_date, validate_and_calculate


def record(sheet, row, values):
    return {"source_sheet": sheet, "source_row": row, "values": values}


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
            parse_date(46022)


class FormulaEngineTests(unittest.TestCase):
    def test_salary_formulas_and_blank_vs_zero(self):
        schedules = {
            "Salary_Register": [
                record("Salary_Register", 6, {
                    "Actual Basic": 20000, "Actual DA": 2000,
                    "Basic": 20000, "DA": 2000, "Overtime/Pib": 2500, "Diff.Basic": 400,
                    "PF": 1800, "ESI": 0, "PT": 200, "IT": 500, "LWF": 100,
                    "Other Deduction": 0, "Food": 300, "Loan": 1000,
                    "Advance": 500, "Deduction 1": 150,
                }),
                record("Salary_Register", 7, {"Basic": 0}),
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

    def test_ageing_boundaries_and_signed_single_bucket(self):
        period_end = date(2026, 12, 31)
        schedules = {
            "Debtor_Ageing": [
                record("Debtor_Ageing", 6, {"Due Date": date(2026, 12, 31), "Outstanding Amount": -50}),
                record("Debtor_Ageing", 7, {"Due Date": date(2026, 12, 1), "Outstanding Amount": 100}),
                record("Debtor_Ageing", 8, {"Due Date": date(2026, 11, 30), "Outstanding Amount": 200}),
                record("Debtor_Ageing", 9, {"Due Date": date(2026, 10, 2), "Outstanding Amount": 300}),
                record("Debtor_Ageing", 10, {"Due Date": date(2026, 7, 4), "Outstanding Amount": 400}),
                record("Debtor_Ageing", 11, {"Due Date": date(2026, 7, 3), "Outstanding Amount": 500}),
            ]
        }
        calculated, findings = validate_and_calculate(schedules, period_end)
        self.assertEqual(findings, [])
        rows = calculated["Debtor_Ageing"]
        self.assertEqual(rows[0]["values"]["Not Due (auto)"], Decimal("-50"))
        self.assertEqual(rows[1]["values"]["1-30 Days (auto)"], Decimal("100"))
        self.assertEqual(rows[2]["values"]["31-60 Days (auto)"], Decimal("200"))
        self.assertEqual(rows[3]["values"]["61-90 Days (auto)"], Decimal("300"))
        self.assertEqual(rows[4]["values"]["91-180 Days (auto)"], Decimal("400"))
        self.assertEqual(rows[5]["values"]["Over 180 Days (auto)"], Decimal("500"))
        expected_totals = [Decimal("-50"), Decimal("100"), Decimal("200"), Decimal("300"), Decimal("400"), Decimal("500")]
        for row, expected in zip(rows, expected_totals):
            buckets = [row["values"][name] for name in (
                "Not Due (auto)", "1-30 Days (auto)", "31-60 Days (auto)",
                "61-90 Days (auto)", "91-180 Days (auto)", "Over 180 Days (auto)",
            )]
            self.assertEqual(sum(v or Decimal(0) for v in buckets), expected)
            self.assertEqual(sum(v is not None and v != 0 for v in buckets), 1)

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
                "Taxable Value": 1000, "CGST": 90, "SGST": 90, "IGST": 0,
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
