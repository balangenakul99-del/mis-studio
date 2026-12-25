from types import SimpleNamespace
import unittest
from decimal import Decimal

from mis.financial.client_workbook import normalize_client_workbook_trial_balances


def record(sheet, row, name, debit, credit):
    return {
        "source_sheet": sheet,
        "source_row": row,
        "values": {
            "Ledger Code": str(row),
            "Ledger Name": name,
            "Primary Group": "Current Assets",
            "MIS Group": "Cash and Bank",
            "Opening Debit": None,
            "Opening Credit": None,
            "Period Debit": None,
            "Period Credit": None,
            "Closing Debit": debit,
            "Closing Credit": credit,
        },
    }


class ClientWorkbookTBIntegrationTests(unittest.TestCase):
    def test_current_and_comparative_are_separate_and_keep_provenance(self):
        imported = SimpleNamespace(
            source_file_sha256="sha256-test",
            schedules={
                "TB_Current": [record("TB_Current", 7, "Bank", 100, 0),
                               record("TB_Current", 8, "Capital", 0, 100)],
                "TB_Comparative": [record("TB_Comparative", 9, "Bank", 80, 0),
                                   record("TB_Comparative", 10, "Capital", 0, 80)],
            },
        )
        snapshots = normalize_client_workbook_trial_balances(imported)
        self.assertEqual(snapshots.current.schedule_name, "TB_Current")
        self.assertEqual(snapshots.comparative.schedule_name, "TB_Comparative")
        self.assertEqual(snapshots.current.source_file_sha256, "sha256-test")
        self.assertEqual(snapshots.current.rows[0].source_row, 7)
        self.assertEqual(snapshots.comparative.rows[0].source_row, 9)
        self.assertEqual(snapshots.current.totals["closing"].debit, Decimal("100"))
        self.assertEqual(snapshots.comparative.totals["closing"].debit, Decimal("80"))

    def test_missing_comparative_schedule_is_not_invented(self):
        imported = SimpleNamespace(
            source_file_sha256="sha256-test",
            schedules={"TB_Current": [
                record("TB_Current", 7, "Bank", 100, 0),
                record("TB_Current", 8, "Capital", 0, 100),
            ]},
        )
        snapshots = normalize_client_workbook_trial_balances(imported)
        self.assertIsNotNone(snapshots.current)
        self.assertIsNone(snapshots.comparative)

    def test_missing_current_schedule_stays_missing(self):
        imported = SimpleNamespace(source_file_sha256="sha256-test", schedules={})
        snapshots = normalize_client_workbook_trial_balances(imported)
        self.assertIsNone(snapshots.current)
        self.assertIsNone(snapshots.comparative)


if __name__ == "__main__":
    unittest.main()
