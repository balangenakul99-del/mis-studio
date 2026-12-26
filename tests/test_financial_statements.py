from __future__ import annotations

import unittest
from decimal import Decimal

from mis.financial.statements import account_key, build_financial_statements
from mis.financial.tb_normalizer import normalize_trial_balance


def record(row, code, name, debit="0", credit="0"):
    return {"source_sheet": "TB_Current", "source_row": row, "values": {
        "Ledger Code": code, "Ledger Name": name,
        "Closing Debit": debit, "Closing Credit": credit,
    }}


class FinancialStatementTests(unittest.TestCase):
    def setUp(self):
        self.snapshot = normalize_trial_balance([
            record(7, "100", "Cash", "1500", "0"),
            record(8, "200", "Trade Payables", "0", "500"),
            record(9, "300", "Share Capital", "0", "500"),
            record(10, "400", "Sales", "0", "1000"),
            record(11, "500", "Salaries", "300", "0"),
            record(12, "600", "Opening Balance Suspense", "0", "0"),
        ])

    def mapping(self, code, status="Approved"):
        return {"mapping_status": status, "economic_nature_code": code}

    def test_only_approved_mappings_enter_statements_and_totals(self):
        mappings = {
            account_key("100", "Cash"): self.mapping("cash_and_bank"),
            account_key("200", "Trade Payables"): self.mapping("trade_payables"),
            account_key("300", "Share Capital"): self.mapping("share_capital"),
            account_key("400", "Sales"): self.mapping("revenue_from_operations"),
            account_key("500", "Salaries"): self.mapping("employee_benefits"),
        }
        result = build_financial_statements(self.snapshot, mappings,
            reporting_profile="CUSTOM_CONFIRMED", profile_confirmed=True)
        self.assertEqual(result.total_assets, Decimal("1500"))
        self.assertEqual(result.total_liabilities, Decimal("500"))
        self.assertEqual(result.total_equity, Decimal("500"))
        self.assertEqual(result.total_income, Decimal("1000"))
        self.assertEqual(result.total_expenses, Decimal("300"))
        self.assertEqual(result.profit_or_loss, Decimal("700"))
        self.assertEqual(result.balance_sheet_difference, Decimal("-200"))
        self.assertEqual(len(result.exceptions), 1)
        self.assertFalse(result.final_ready)
        cash_line = next(line for line in result.balance_sheet if line.classification_code == "cash_and_bank")
        self.assertEqual(cash_line.source_refs, ("TB_Current:7",))

    def test_suggested_mapping_is_not_used(self):
        mappings = {account_key("100", "Cash"): self.mapping("cash_and_bank", "Suggested")}
        result = build_financial_statements(self.snapshot, mappings,
            reporting_profile="CUSTOM_CONFIRMED", profile_confirmed=True)
        self.assertEqual(result.total_assets, Decimal("0"))
        self.assertEqual(result.exceptions[0].reason, "Mapping is not Approved; suggestions are not used in statements.")

    def test_credit_balances_present_positive_for_liabilities_and_income(self):
        mappings = {
            account_key("200", "Trade Payables"): self.mapping("trade_payables"),
            account_key("400", "Sales"): self.mapping("revenue_from_operations"),
        }
        result = build_financial_statements(self.snapshot, mappings,
            reporting_profile="CUSTOM_CONFIRMED", profile_confirmed=True)
        self.assertEqual(result.total_liabilities, Decimal("500"))
        self.assertEqual(result.total_income, Decimal("1000"))

    def test_unconfirmed_profile_is_rejected(self):
        with self.assertRaises(ValueError):
            build_financial_statements(self.snapshot, {},
                reporting_profile="SCHEDULE_III_DIVISION_II", profile_confirmed=False)

    def test_suspense_mapping_is_excluded_even_if_marked_approved(self):
        mappings = {account_key("600", "Opening Balance Suspense"): self.mapping("suspense_unidentified")}
        result = build_financial_statements(self.snapshot, mappings,
            reporting_profile="CUSTOM_CONFIRMED", profile_confirmed=True)
        self.assertEqual(result.total_assets, Decimal("0"))
        self.assertTrue(any("mandatory-review" in item.reason for item in result.exceptions))
        self.assertEqual(result.total_assets, Decimal("0"))


if __name__ == "__main__":
    unittest.main()
