from __future__ import annotations

import unittest
from datetime import datetime, timezone
from io import BytesIO

import pandas as pd
from openpyxl import load_workbook

from mis.reporting import ReportRunContext, build_report_package
from mis.reporting.renderers import render_excel, render_pdf


class ReportRendererTests(unittest.TestCase):
    def setUp(self):
        context = ReportRunContext(
            calculation_version="financial-mis-v1",
            generated_at=datetime(2026, 12, 26, 9, 0, tzinfo=timezone.utc),
            entity_name="Synthetic Co",
            period_label="FY 2026-27",
            currency="INR",
            reporting_profile="Management MIS",
        )
        self.package = build_report_package(context, {
            "Summary": pd.DataFrame([{"Metric": "Revenue", "Amount": 1000}]),
            "Exceptions": pd.DataFrame(),
        })

    def test_excel_contains_report_metadata_and_shared_run_id(self):
        payload = render_excel(self.package)
        workbook = load_workbook(BytesIO(payload), read_only=True, data_only=True)
        self.assertIn("Report Metadata", workbook.sheetnames)
        metadata = list(workbook["Report Metadata"].values)
        self.assertIn(("Report Run ID", self.package.context.report_run_id), metadata)
        self.assertIn("Summary", workbook.sheetnames)

    def test_pdf_is_generated_from_package(self):
        payload = render_pdf(self.package)
        self.assertTrue(payload.startswith(b"%PDF"))
        self.assertGreater(len(payload), 500)


if __name__ == "__main__":
    unittest.main()
