from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from mis.financial.statements import build_financial_statements
from mis.financial.tb_normalizer import normalize_trial_balance
from mis.mapping.database import connect_database, initialize_database
from mis.mapping.workflow import approve_mapping, approved_mappings_for_statements, create_mapping


class FinancialStatementWorkflowTests(unittest.TestCase):
    def test_approved_sqlite_mappings_flow_into_statement_builder(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "mapping.db"
            initialize_database(db)
            with connect_database(db) as con:
                entity_id = con.execute(
                    "INSERT INTO entities(legal_name, entity_type) VALUES ('Synthetic Co', 'Company')"
                ).lastrowid
                profile_id = con.execute(
                    """INSERT INTO reporting_profiles
                       (entity_id, accounting_framework, presentation_profile, applicability_confirmed)
                       VALUES (?, 'Ind AS', 'SCHEDULE_III_DIVISION_II', 1)""",
                    (entity_id,),
                ).lastrowid

            source_rows = [
                {"source_sheet": "TB_Current", "source_row": 7, "values": {
                    "Ledger Code": "100", "Ledger Name": "Cash", "Opening Debit": "1500", "Opening Credit": "0", "Period Debit": "0", "Period Credit": "0", "Closing Debit": "1500", "Closing Credit": "0"}},
                {"source_sheet": "TB_Current", "source_row": 8, "values": {
                    "Ledger Code": "200", "Ledger Name": "Trade Payables", "Opening Debit": "0", "Opening Credit": "500", "Period Debit": "0", "Period Credit": "0", "Closing Debit": "0", "Closing Credit": "500"}},
                {"source_sheet": "TB_Current", "source_row": 9, "values": {
                    "Ledger Code": "300", "Ledger Name": "Share Capital", "Opening Debit": "0", "Opening Credit": "1000", "Period Debit": "0", "Period Credit": "0", "Closing Debit": "0", "Closing Credit": "1000"}},
            ]
            snapshot = normalize_trial_balance(source_rows)
            self.assertEqual(snapshot.status, "ready", [(item.code, item.message) for item in snapshot.findings])
            mapping_ids = []
            for code, name, classification, face_line, split in [
                ("100", "Cash", "cash_and_bank", "cash_equivalents", "Current"),
                ("200", "Trade Payables", "trade_payables", "trade_payables", "Current"),
                ("300", "Share Capital", "share_capital", "share_capital", None),
            ]:
                mapping_ids.append(create_mapping(
                    db, entity_id=entity_id, profile_id=profile_id,
                    source_account_code=code, source_account_name=name,
                    economic_nature_code=classification,
                    presentation_line=face_line, current_noncurrent=split,
                ))
            approved_before = approved_mappings_for_statements(db, profile_id)
            self.assertEqual(approved_before, {})
            for mapping_id in mapping_ids:
                approve_mapping(
                    db, mapping_id, reviewer="QA Reviewer",
                    approval_note="Verified synthetic account classification.",
                )
            approved = approved_mappings_for_statements(db, profile_id)
            result = build_financial_statements(
                snapshot, approved, reporting_profile="SCHEDULE_III_DIVISION_II",
                profile_confirmed=True,
            )
            self.assertEqual(result.total_assets, 1500)
            self.assertEqual(result.total_liabilities, 500)
            self.assertEqual(result.total_equity, 1000)
            self.assertEqual(result.balance_sheet_difference, 0)
            self.assertTrue(result.final_ready)
            self.assertEqual(result.exceptions, ())


if __name__ == "__main__":
    unittest.main()
