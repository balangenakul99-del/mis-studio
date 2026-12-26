from __future__ import annotations

import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

import pandas as pd

from mis.financial.commentary import generate_commentary
from mis.financial.comparative import build_comparative_statements
from mis.financial.ratios import analyse_ratios
from mis.financial.reporting import build_report_frames, export_excel, export_pdf, _pdf_column_widths
from mis.financial.schedule_iii import (
    build_face_rows, get_layout, lines_for_classification,
)
from mis.financial.statements import build_financial_statements, account_key
from mis.financial.tb_normalizer import normalize_trial_balance
from mis.financial.streamlit_mapping import _division


def make_snapshot(schedule, amounts):
    records = []
    for row_number, (code, name, opening_dr, opening_cr, period_dr, period_cr, closing_dr, closing_cr, group) in enumerate(amounts, start=7):
        records.append({
            "source_sheet": schedule,
            "source_row": row_number,
            "values": {
                "Ledger Code": code, "Ledger Name": name, "Primary Group": group,
                "Opening Debit": str(opening_dr), "Opening Credit": str(opening_cr),
                "Period Debit": str(period_dr), "Period Credit": str(period_cr),
                "Closing Debit": str(closing_dr), "Closing Credit": str(closing_cr),
            },
        })
    return normalize_trial_balance(records, schedule_name=schedule)


class ReportingEngineTests(unittest.TestCase):
    def setUp(self):
        self.current = make_snapshot("TB_Current", [
            ("100", "Cash", 500, 0, 200, 0, 700, 0, "Current Assets"),
            ("110", "Inventory", 400, 0, 0, 0, 400, 0, "Current Assets"),
            ("120", "Trade Receivables", 600, 0, 0, 0, 600, 0, "Current Assets"),
            ("200", "Trade Payables", 0, 300, 0, 0, 0, 300, "Current Liabilities"),
            ("210", "Bank Loan", 0, 200, 0, 0, 0, 200, "Borrowings"),
            ("300", "Share Capital", 0, 1000, 0, 0, 0, 1000, "Equity"),
            ("400", "Sales", 0, 0, 0, 1000, 0, 1000, "Income"),
            ("500", "Materials", 0, 0, 400, 0, 400, 0, "Expenses"),
            ("510", "Finance Costs", 0, 0, 50, 0, 50, 0, "Expenses"),
            ("520", "Salary", 0, 0, 200, 0, 200, 0, "Expenses"),
            ("530", "Other Expenses", 0, 0, 150, 0, 150, 0, "Expenses"),
            ("540", "Income Tax Expense", 0, 0, 0, 0, 0, 0, "Expenses"),
        ])
        self.prior = make_snapshot("TB_Comparative", [
            ("100", "Cash", 300, 0, 150, 0, 450, 0, "Current Assets"),
            ("110", "Inventory", 400, 0, 0, 0, 400, 0, "Current Assets"),
            ("120", "Trade Receivables", 600, 0, 0, 0, 600, 0, "Current Assets"),
            ("200", "Trade Payables", 0, 300, 0, 0, 0, 300, "Current Liabilities"),
            ("210", "Bank Loan", 0, 200, 0, 0, 0, 200, "Borrowings"),
            ("300", "Share Capital", 0, 800, 0, 0, 0, 800, "Equity"),
            ("400", "Sales", 0, 0, 0, 900, 0, 900, "Income"),
            ("500", "Materials", 0, 0, 375, 0, 375, 0, "Expenses"),
            ("510", "Finance Costs", 0, 0, 50, 0, 50, 0, "Expenses"),
            ("520", "Salary", 0, 0, 200, 0, 200, 0, "Expenses"),
            ("530", "Other Expenses", 0, 0, 125, 0, 125, 0, "Expenses"),
            ("540", "Income Tax Expense", 0, 0, 0, 0, 0, 0, "Expenses"),
        ])
        self.mappings = {
            account_key("100", "Cash"): {"mapping_status": "Approved", "economic_nature_code": "cash_and_bank", "presentation_line": "cash_equivalents", "current_noncurrent": "Current"},
            account_key("110", "Inventory"): {"mapping_status": "Approved", "economic_nature_code": "inventory", "presentation_line": "inventory", "current_noncurrent": "Current"},
            account_key("120", "Trade Receivables"): {"mapping_status": "Approved", "economic_nature_code": "trade_receivables", "presentation_line": "trade_receivables", "current_noncurrent": "Current"},
            account_key("200", "Trade Payables"): {"mapping_status": "Approved", "economic_nature_code": "trade_payables", "presentation_line": "trade_payables", "current_noncurrent": "Current"},
            account_key("210", "Bank Loan"): {"mapping_status": "Approved", "economic_nature_code": "borrowings", "presentation_line": "short_borrowings", "current_noncurrent": "Current"},
            account_key("300", "Share Capital"): {"mapping_status": "Approved", "economic_nature_code": "share_capital", "presentation_line": "share_capital"},
            account_key("400", "Sales"): {"mapping_status": "Approved", "economic_nature_code": "revenue_from_operations", "presentation_line": "revenue_operations"},
            account_key("500", "Materials"): {"mapping_status": "Approved", "economic_nature_code": "cost_of_materials", "presentation_line": "cost_materials"},
            account_key("510", "Finance Costs"): {"mapping_status": "Approved", "economic_nature_code": "finance_costs", "presentation_line": "finance_costs"},
            account_key("520", "Salary"): {"mapping_status": "Approved", "economic_nature_code": "employee_benefits", "presentation_line": "employee_benefits"},
            account_key("530", "Other Expenses"): {"mapping_status": "Approved", "economic_nature_code": "other_expenses", "presentation_line": "other_expenses"},
            account_key("540", "Income Tax Expense"): {"mapping_status": "Approved", "economic_nature_code": "income_tax_expense", "presentation_line": "tax_expense"},
        }

    def test_both_periods_are_ready_and_balance(self):
        self.assertEqual(self.current.status, "ready")
        self.assertEqual(self.prior.status, "ready")
        current = build_financial_statements(self.current, self.mappings, reporting_profile="Schedule III Division II", profile_confirmed=True)
        prior = build_financial_statements(self.prior, self.mappings, reporting_profile="Schedule III Division II", profile_confirmed=True)
        self.assertEqual(current.balance_sheet_difference, Decimal("0"))
        self.assertEqual(prior.balance_sheet_difference, Decimal("0"))
        self.assertTrue(current.final_ready)
        self.assertTrue(prior.final_ready)

    def test_comparative_lines_and_variances(self):
        result = build_comparative_statements(
            self.current, self.prior, self.mappings,
            reporting_profile="Schedule III Division II", profile_confirmed=True,
        )
        revenue = next(x for x in result.lines if x.classification_code == "revenue_from_operations")
        self.assertEqual(revenue.current_amount, Decimal("1000"))
        self.assertEqual(revenue.comparative_amount, Decimal("900"))
        self.assertEqual(revenue.variance, Decimal("100"))
        self.assertEqual(revenue.variance_percent, Decimal("100") / Decimal("9"))

    def test_comparative_requires_both_periods_ready(self):
        incomplete = make_snapshot("TB_Comparative", [])
        with self.assertRaisesRegex(ValueError, "Both current and comparative"):
            build_comparative_statements(
                self.current, incomplete, self.mappings,
                reporting_profile="Schedule III Division II", profile_confirmed=True,
            )

    def test_schedule_iii_divisions_have_distinct_scope(self):
        self.assertTrue(any(x.code == "ppe" for x in get_layout("I")))
        self.assertTrue(any(x.code == "ppe" for x in get_layout("II")))
        self.assertTrue(any(x.code == "nbfc_loans" for x in get_layout("III")))
        self.assertEqual([x.code for x in lines_for_classification("II", "cash_and_bank")],
                         ["cash_equivalents", "bank_balances"])
        self.assertEqual([x.code for x in lines_for_classification("III", "cash_and_bank")],
                         ["nbfc_cash", "nbfc_bank"])

    def test_face_rows_include_current_result_and_control_totals(self):
        comparative = build_comparative_statements(
            self.current, self.prior, self.mappings,
            reporting_profile="Schedule III Division II", profile_confirmed=True,
        )
        rows, warnings = build_face_rows(comparative.current, "II", comparative)
        result = next(x for x in rows if x["Particulars"] == "Current-period profit / (loss) — presentation only")
        self.assertEqual(result["Current Period"], Decimal("200"))
        self.assertEqual(result["Previous Period"], Decimal("150"))
        self.assertEqual(warnings, ())

    def test_ratios_are_calculated_only_from_available_data(self):
        comparative = build_comparative_statements(
            self.current, self.prior, self.mappings,
            reporting_profile="Schedule III Division II", profile_confirmed=True,
        )
        ratios = {x.code: x for x in analyse_ratios(comparative.current, comparative.comparative, self.mappings)}
        self.assertEqual(ratios["net_profit_margin"].current_value, Decimal("20"))
        self.assertEqual(ratios["debt_equity"].current_value, Decimal("1") / Decimal("6"))
        self.assertEqual(ratios["current_ratio"].current_value, Decimal("3.4"))
        self.assertEqual(ratios["working_capital"].current_value, Decimal("1200"))
        self.assertEqual(ratios["interest_coverage"].current_value, Decimal("5"))
        incomplete_map = dict(self.mappings)
        incomplete_map.pop(account_key("100", "Cash"))
        incomplete_statement = build_financial_statements(
            self.current, incomplete_map, reporting_profile="Schedule III Division II", profile_confirmed=True,
        )
        incomplete_ratios = {x.code: x for x in analyse_ratios(incomplete_statement, None, incomplete_map)}
        self.assertIsNone(incomplete_ratios["net_profit_margin"].current_value)
        self.assertIsNone(incomplete_ratios["debt_equity"].current_value)
        self.assertIsNone(ratios["return_on_assets"].comparative_value)

    def test_pdf_table_columns_fit_landscape_page(self):
        available_width = 297 / 25.4 * 72 - 24 * 72 / 25.4
        for count in (1, 8, 12, 16):
            widths = _pdf_column_widths(count)
            self.assertEqual(len(widths), count)
            self.assertAlmostEqual(sum(widths), available_width, places=6)

    def test_commentary_and_exports_are_generated(self):
        comparative = build_comparative_statements(
            self.current, self.prior, self.mappings,
            reporting_profile="Schedule III Division II", profile_confirmed=True,
        )
        ratios = analyse_ratios(comparative.current, comparative.comparative, self.mappings)
        commentary = generate_commentary(comparative, ratios)
        self.assertTrue(commentary)
        frames = build_report_frames(comparative.current, comparative=comparative, ratios=ratios, commentary=commentary)
        face_rows, _ = build_face_rows(comparative.current, "II", comparative)
        frames["Schedule III Face"] = pd.DataFrame(face_rows)
        excel = export_excel(frames, entity="Synthetic & Co", period="FY 2026-27", profile="Schedule III Division II")
        pdf = export_pdf(frames, entity="Synthetic & Co", period="FY 2026-27", profile="Schedule III Division II")
        self.assertTrue(excel.startswith(b"PK"))
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertIn("Comparatives", frames)
        self.assertIn("Ratios", frames)
        self.assertIn("Commentary", frames)
        self.assertIn("Evidence & Review", frames)
        self.assertIn("Report Scope & Availability", frames)
        scope = frames["Report Scope & Availability"].set_index("Report Area")
        self.assertEqual(scope.loc["Comparative analysis", "Status"], "Available")
        self.assertEqual(scope.loc["Statutory and tax exposure", "Status"], "Not included")
        self.assertEqual(scope.loc["Cash flow", "Status"], "Not included")
        evidence = frames["Evidence & Review"]
        self.assertIn("Formula / Rule", evidence.columns)
        self.assertIn("Source References", evidence.columns)
        self.assertIn("Reviewer Status", evidence.columns)
        self.assertTrue(evidence["Reviewer Status"].eq("Pending").all())
        self.assertTrue(evidence["Source References"].astype(str).str.contains("TB_Current:").any())


    def test_division_i_and_ii_face_order_is_distinct(self):
        statements = build_financial_statements(
            self.current, self.mappings,
            reporting_profile="Schedule III Division II", profile_confirmed=True,
        )
        division_i, warnings_i = build_face_rows(statements, "I")
        division_ii, warnings_ii = build_face_rows(statements, "II")
        i_codes = [row["Line Code"] for row in division_i]
        ii_codes = [row["Line Code"] for row in division_ii]
        self.assertLess(i_codes.index("derived_total_equity_and_liabilities"), i_codes.index("derived_total_assets"))
        self.assertLess(ii_codes.index("derived_total_assets"), ii_codes.index("share_capital"))
        self.assertEqual(warnings_i, ())
        self.assertEqual(warnings_ii, ())
        self.assertIn("derived_tax_expense", ii_codes)


    def test_streamlit_division_selection_does_not_confuse_prefixes(self):
        self.assertEqual(_division("Schedule III — Division I"), "I")
        self.assertEqual(_division("Schedule III — Division II"), "II")
        self.assertEqual(_division("Schedule III — Division III"), "III")
        self.assertIsNone(_division("Management MIS — not a statutory format"))


if __name__ == "__main__":
    unittest.main()
