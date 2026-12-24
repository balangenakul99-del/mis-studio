from decimal import Decimal
import unittest

from mis.financial.tb_normalizer import normalize_trial_balance


def row(number=6, **values):
    base = {
        "Ledger Code": "1000",
        "Ledger Name": "Bank",
        "Primary Group": "Current Assets",
        "MIS Group": "Cash and Bank",
        "Opening Debit": 100,
        "Opening Credit": 0,
        "Period Debit": 50,
        "Period Credit": 25,
        "Closing Debit": 125,
        "Closing Credit": 0,
    }
    base.update(values)
    return {"source_sheet": "TB_Current", "source_row": number, "values": base}


class TrialBalanceNormaliserTests(unittest.TestCase):
    def test_balanced_tb_normalises_and_calculates_control_totals(self):
        second = row(7, **{
            "Ledger Code": "2000", "Ledger Name": "Capital",
            "Opening Debit": 0, "Opening Credit": 100,
            "Period Debit": 0, "Period Credit": 25,
            "Closing Debit": 0, "Closing Credit": 125,
        })
        result = normalize_trial_balance([row(), second])
        self.assertEqual(result.status, "ready")
        self.assertEqual(result.totals["opening"].debit, Decimal("100"))
        self.assertEqual(result.totals["opening"].credit, Decimal("100"))
        self.assertEqual(result.totals["period"].debit, Decimal("50"))
        self.assertEqual(result.totals["period"].credit, Decimal("50"))
        self.assertEqual(result.totals["closing"].debit, Decimal("125"))
        self.assertEqual(result.totals["closing"].credit, Decimal("125"))
        self.assertEqual(result.rows[0].closing_net, Decimal("125"))

    def test_blank_amounts_are_zero_but_source_blank_is_preserved(self):
        result = normalize_trial_balance([row(**{
            "Opening Debit": None, "Opening Credit": "",
            "Period Debit": 0, "Period Credit": None,
            "Closing Debit": None, "Closing Credit": "",
        })])
        item = result.rows[0]
        self.assertEqual(item.opening_debit, Decimal("0"))
        self.assertEqual(item.opening_credit, Decimal("0"))
        self.assertEqual(item.period_debit, Decimal("0"))
        self.assertEqual(item.source_values["Opening Debit"], None)
        self.assertEqual(item.source_values["Opening Credit"], "")

    def test_explicit_zero_remains_distinguishable_from_blank(self):
        result = normalize_trial_balance([row(**{"Opening Debit": 0, "Opening Credit": None})])
        source = result.rows[0].source_values
        self.assertEqual(source["Opening Debit"], 0)
        self.assertIsNone(source["Opening Credit"])
        self.assertEqual(result.rows[0].opening_debit, Decimal("0"))

    def test_row_rollforward_mismatch_is_reported_without_adjustment(self):
        result = normalize_trial_balance([row(**{"Closing Debit": 130})])
        self.assertEqual(result.rows[0].closing_debit, Decimal("130"))
        self.assertEqual(result.rows[0].rollforward_difference, Decimal("5"))
        self.assertIn("TB_ROW_ROLLFORWARD_MISMATCH", {f.code for f in result.findings})
        self.assertEqual(result.status, "review")

    def test_balanced_grand_totals_do_not_hide_individual_row_mismatch(self):
        first = row(6, **{"Ledger Code": "A", "Ledger Name": "Account A", "Closing Debit": 130})
        second = row(7, **{"Ledger Code": "B", "Ledger Name": "Account B", "Opening Debit": 0, "Opening Credit": 0, "Period Debit": 0, "Period Credit": 0, "Closing Debit": 0, "Closing Credit": 130})
        result = normalize_trial_balance([first, second])
        self.assertTrue(result.totals["closing"].balanced)
        self.assertIn("TB_ROW_ROLLFORWARD_MISMATCH", {f.code for f in result.findings})

    def test_invalid_amount_excludes_row_from_totals(self):
        result = normalize_trial_balance([row(**{"Period Debit": "not-a-number"})])
        self.assertEqual(result.rows, ())
        self.assertEqual(result.excluded_row_count, 1)
        self.assertEqual(result.totals["opening"].row_count, 0)
        self.assertIn("TB_AMOUNT_INVALID", {f.code for f in result.findings})
        self.assertEqual(result.status, "incomplete")

    def test_negative_debit_credit_is_retained_and_flagged(self):
        result = normalize_trial_balance([row(**{"Period Debit": -5})])
        self.assertEqual(result.rows[0].period_debit, Decimal("-5"))
        self.assertIn("TB_NEGATIVE_AMOUNT_REVIEW", {f.code for f in result.findings})

    def test_duplicate_ledger_code_is_flagged_without_merging(self):
        result = normalize_trial_balance([
            row(6, **{"Ledger Name": "Bank A"}),
            row(7, **{"Ledger Name": "Bank B"}),
        ])
        self.assertEqual(len(result.rows), 2)
        self.assertIn("TB_DUPLICATE_LEDGER_CODE", {f.code for f in result.findings})

    def test_duplicate_normalised_name_is_flagged_without_merging(self):
        result = normalize_trial_balance([
            row(6, **{"Ledger Code": "A", "Ledger Name": " Trade Debtors "}),
            row(7, **{"Ledger Code": "B", "Ledger Name": "trade   debtors"}),
        ])
        self.assertEqual(len(result.rows), 2)
        self.assertIn("TB_DUPLICATE_LEDGER_NAME", {f.code for f in result.findings})

    def test_missing_ledger_name_is_blocking(self):
        result = normalize_trial_balance([row(**{"Ledger Name": ""})])
        self.assertEqual(result.rows, ())
        self.assertIn("TB_LEDGER_NAME_MISSING", {f.code for f in result.findings})
        self.assertEqual(result.status, "incomplete")

    def test_empty_tb_is_not_a_valid_zero_balance_tb(self):
        result = normalize_trial_balance([])
        self.assertEqual(result.status, "incomplete")
        self.assertIn("TB_EMPTY_OR_NO_VALID_ROWS", {f.code for f in result.findings})

    def test_source_provenance_and_hash_are_preserved(self):
        result = normalize_trial_balance(
            [row(12)], source_file_sha256="abc123"
        )
        item = result.rows[0]
        self.assertEqual(item.source_sheet, "TB_Current")
        self.assertEqual(item.source_row, 12)
        self.assertEqual(result.source_file_sha256, "abc123")
        self.assertEqual(item.source_values["Ledger Code"], "1000")

    def test_comparative_tb_is_a_separate_snapshot(self):
        comparative = row()
        comparative["source_sheet"] = "TB_Comparative"
        result = normalize_trial_balance(
            [comparative], schedule_name="TB_Comparative"
        )
        self.assertEqual(result.schedule_name, "TB_Comparative")
        self.assertEqual(result.rows[0].source_sheet, "TB_Comparative")

    def test_currency_or_profile_not_inferred_by_normaliser(self):
        result = normalize_trial_balance([row()])
        self.assertFalse(hasattr(result, "currency"))
        self.assertFalse(hasattr(result, "accounting_framework"))

    def test_negative_tolerance_is_rejected(self):
        with self.assertRaises(ValueError):
            normalize_trial_balance([row()], tolerance=Decimal("-0.01"))


if __name__ == "__main__":
    unittest.main()
