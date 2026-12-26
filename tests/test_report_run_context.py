from __future__ import annotations

import unittest
from dataclasses import FrozenInstanceError
from datetime import date, datetime, timezone

from mis.reporting import ReportRunContext


class ReportRunContextTests(unittest.TestCase):
    def make_context(self, **overrides):
        values = {
            "calculation_version": "financial-mis-v1",
            "generated_at": datetime(2026, 12, 26, 9, 0, tzinfo=timezone.utc),
            "entity_name": "Synthetic Co",
            "period_label": "FY 2026-27",
            "period_start": date(2026, 4, 1),
            "period_end": date(2027, 3, 31),
            "currency": "INR",
            "reporting_profile": "Management MIS",
            "mapping_profile_id": "synthetic-profile",
            "mapping_version": "mapping-v3",
            "source_snapshot_ids": ("tb-current-sha256:abc", "tb-prior-sha256:def"),
            "included_schedules": ("TB_Current", "TB_Comparative", "Cash_Bank"),
            "report_view": "combined",
        }
        values.update(overrides)
        return ReportRunContext(**values)

    def test_context_serializes_dates_and_collections(self):
        context = self.make_context()
        result = context.to_dict()
        self.assertEqual(result["period_start"], "2026-04-01")
        self.assertEqual(result["period_end"], "2027-03-31")
        self.assertEqual(result["source_snapshot_ids"], ["tb-current-sha256:abc", "tb-prior-sha256:def"])
        self.assertEqual(len(context.report_run_id), 64)

    def test_same_context_has_same_run_id(self):
        self.assertEqual(self.make_context().report_run_id, self.make_context().report_run_id)

    def test_context_is_immutable(self):
        context = self.make_context()
        with self.assertRaises(FrozenInstanceError):
            context.currency = "USD"

    def test_rejects_naive_generation_timestamp(self):
        with self.assertRaisesRegex(ValueError, "timezone-aware"):
            self.make_context(generated_at=datetime(2026, 12, 26, 9, 0))

    def test_rejects_reversed_period(self):
        with self.assertRaisesRegex(ValueError, "period_start"):
            self.make_context(period_start=date(2027, 4, 1), period_end=date(2027, 3, 31))

    def test_rejects_duplicate_schedule_identifiers(self):
        with self.assertRaisesRegex(ValueError, "duplicates"):
            self.make_context(included_schedules=("TB_Current", "TB_Current"))

    def test_rejects_invalid_report_view(self):
        with self.assertRaisesRegex(ValueError, "report_view"):
            self.make_context(report_view="custom")

    def test_rejects_invalid_source_hash(self):
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.make_context(source_workbook_sha256="not-a-hash")


if __name__ == "__main__":
    unittest.main()
