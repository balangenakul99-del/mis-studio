from datetime import datetime
from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from openpyxl import load_workbook

from tools.generate_client_workbook import generate, REGISTERS
from mis.importer.client_workbook import import_client_workbook


class ClientWorkbookImporterTests(unittest.TestCase):
    def make_workbook(self):
        temp = tempfile.TemporaryDirectory()
        path = Path(temp.name) / "client.xlsx"
        generate(path, mode="custom", include_sheets={"TB_Current", "Cash_Bank"})
        wb = load_workbook(path)
        profile = wb["Entity_Profile"]
        answers = {
            "Entity name": "Synthetic Test Entity",
            "Entity type": "Company",
            "Industry": "Manufacturing",
            "Accounting framework": "Accounting Standards (AS)",
            "Financial year": "FY 2026-27",
            "Period start date": datetime(2026, 4, 1),
            "Period end date": datetime(2026, 12, 31),
            "Currency": "INR",
        }
        for row in range(5, profile.max_row + 1):
            label = profile.cell(row, 1).value
            if label in answers:
                profile.cell(row, 2).value = answers[label]

        availability = wb["Data_Availability"]
        for row in range(5, availability.max_row + 1):
            schedule = availability.cell(row, 1).value
            if schedule:
                availability.cell(row, 3).value = (
                    "Available" if schedule in {"TB_Current", "Cash_Bank"} else "Not available"
                )

        tb = wb["TB_Current"]
        tb.cell(5, 1).value = "EXAMPLE ROW MUST NOT IMPORT"
        tb.cell(6, 1).value = "L001"
        tb.cell(6, 2).value = "Bank"
        tb.cell(6, 5).value = 0
        tb.cell(6, 9).value = 100
        tb.cell(6, 10).value = 0

        cash = wb["Cash_Bank"]
        cash.cell(6, 1).value = "Bank"
        cash.cell(6, 4).value = 100
        cash.cell(6, 5).value = 100
        wb.save(path)
        payload = path.read_bytes()
        wb.close()
        return temp, payload

    def test_extracts_data_and_preserves_provenance_and_zero(self):
        temp, payload = self.make_workbook()
        self.addCleanup(temp.cleanup)
        original_hash = __import__("hashlib").sha256(payload).hexdigest()
        result = import_client_workbook(payload, "synthetic-client.xlsx")

        self.assertEqual(result.schema_id, "MIS_CLIENT_INPUT_V1")
        self.assertEqual(result.template_version, "1.2")
        self.assertEqual(result.workbook_mode, "custom")
        self.assertEqual(result.source_file_sha256, original_hash)
        self.assertEqual(result.source_file_name, "synthetic-client.xlsx")
        self.assertEqual(len(result.schedules["TB_Current"]), 1)
        row = result.schedules["TB_Current"][0]
        self.assertEqual(row["source_row"], 6)
        self.assertEqual(row["values"]["Ledger Code"], "L001")
        self.assertEqual(row["values"]["Opening Debit"], 0)
        self.assertIsNone(row["values"]["Opening Credit"])
        self.assertEqual(len(result.schedules["Cash_Bank"]), 1)
        self.assertEqual(
            result.calculated_schedules["Cash_Bank"][0]["values"]["Unreconciled Difference (auto)"],
            0,
        )
        self.assertEqual(len(result.schedules["Control_Totals"]), 11)
        self.assertTrue(result.ready, [f.code for f in result.errors])

    def test_reads_cached_formula_results_in_control_totals(self):
        temp, payload = self.make_workbook()
        self.addCleanup(temp.cleanup)
        formula_wb = load_workbook(BytesIO(payload), data_only=False)
        formula_wb["Control_Totals"]["B5"] = "=SUM(TB_Current!I6:I200)"
        formula_wb["Control_Totals"]["C5"] = "=SUM(TB_Current!J6:J200)"
        output = BytesIO()
        formula_wb.save(output)
        formula_wb.close()
        formula_payload = output.getvalue()

        formula_view = load_workbook(BytesIO(formula_payload), read_only=True, data_only=False)
        cached_view = load_workbook(BytesIO(formula_payload), read_only=False, data_only=True)
        # Simulate the cached results Excel stores alongside formula text.
        cached_view["Control_Totals"]["B5"] = 100
        cached_view["Control_Totals"]["C5"] = 100

        with patch("mis.importer.client_workbook.load_workbook",
                   side_effect=[formula_view, cached_view]):
            result = import_client_workbook(formula_payload)

        control = result.schedules["Control_Totals"][0]["values"]
        self.assertEqual(control["Schedule Total"], 100)
        self.assertEqual(control["TB / Source Total"], 100)
        self.assertEqual(
            result.calculated_schedules["Control_Totals"][0]["values"]["Difference"], 0
        )
        self.assertNotIn("NUMERIC_INVALID", {finding.code for finding in result.errors})
        self.assertTrue(result.ready, [finding.code for finding in result.errors])

    def test_rejects_heading_change(self):
        temp, payload = self.make_workbook()
        self.addCleanup(temp.cleanup)
        wb = load_workbook(BytesIO(payload))
        wb["TB_Current"]["A4"] = "Renamed Ledger Code"
        output = BytesIO()
        wb.save(output)
        wb.close()

        result = import_client_workbook(output.getvalue())
        self.assertFalse(result.ready)
        self.assertIn("HEADER_MISMATCH", {f.code for f in result.errors})

    def test_missing_metadata_is_blocking(self):
        temp, payload = self.make_workbook()
        self.addCleanup(temp.cleanup)
        wb = load_workbook(BytesIO(payload))
        del wb["_MIS_METADATA"]
        output = BytesIO()
        wb.save(output)
        wb.close()

        result = import_client_workbook(output.getvalue())
        self.assertFalse(result.ready)
        self.assertIn("METADATA_MISSING", {f.code for f in result.errors})


if __name__ == "__main__":
    unittest.main()
