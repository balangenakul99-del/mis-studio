from __future__ import annotations

import unittest
from datetime import datetime, timezone

import pandas as pd

from mis.reporting import ReportRunContext, build_report_package


class ReportPackageTests(unittest.TestCase):
    def setUp(self):
        self.context = ReportRunContext(
            calculation_version="financial-mis-v1",
            generated_at=datetime(2026, 12, 26, 9, 0, tzinfo=timezone.utc),
            entity_name="Synthetic Co",
            period_label="FY 2026-27",
            currency="INR",
        )

    def test_package_copies_input_frames(self):
        source = pd.DataFrame({"Amount": [100]})
        package = build_report_package(self.context, {"Summary": source})
        source.loc[0, "Amount"] = 999
        self.assertEqual(package.section("Summary").loc[0, "Amount"], 100)

    def test_renderer_cannot_mutate_other_renderer_snapshot(self):
        package = build_report_package(self.context, {"Summary": pd.DataFrame({"Amount": [100]})})
        first = package.to_frames()
        first["Summary"].loc[0, "Amount"] = 999
        self.assertEqual(package.to_frames()["Summary"].loc[0, "Amount"], 100)

    def test_section_names_keep_insertion_order(self):
        package = build_report_package(self.context, {
            "Summary": pd.DataFrame(), "Balance Sheet": pd.DataFrame(),
        })
        self.assertEqual(package.section_names, ("Summary", "Balance Sheet"))

    def test_empty_package_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "At least one"):
            build_report_package(self.context, {})

    def test_non_dataframe_section_is_rejected(self):
        with self.assertRaises(TypeError):
            build_report_package(self.context, {"Summary": [{"Amount": 1}]})


if __name__ == "__main__":
    unittest.main()
