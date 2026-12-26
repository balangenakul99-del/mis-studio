from __future__ import annotations

import unittest
from datetime import datetime, timezone
from io import BytesIO
from zipfile import ZipFile
from xml.etree import ElementTree

import pandas as pd
from openpyxl import load_workbook

from mis.reporting import ReportRunContext, build_report_package
from mis.reporting.renderers import render_excel, render_pdf, render_powerpoint, render_word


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

    def test_word_is_editable_ooxml_and_contains_report_content(self):
        payload = render_word(self.package)
        with ZipFile(BytesIO(payload)) as archive:
            names = archive.namelist()
            self.assertIn("word/document.xml", names)
            document = ElementTree.fromstring(archive.read("word/document.xml"))
            text = " ".join(node.text or "" for node in document.iter() if node.tag.endswith("}t"))
            self.assertIn("Synthetic Co", text)
            self.assertIn("Revenue", text)
            self.assertIn(self.package.context.report_run_id, text)

    def test_powerpoint_contains_a_slide_for_each_report_section(self):
        payload = render_powerpoint(self.package)
        with ZipFile(BytesIO(payload)) as archive:
            slide_names = [name for name in archive.namelist() if name.startswith("ppt/slides/slide") and name.endswith(".xml")]
            self.assertEqual(len(slide_names), len(self.package.section_names) + 1)
            for name in slide_names:
                ElementTree.fromstring(archive.read(name))
            slide_text = archive.read("ppt/slides/slide1.xml").decode("utf-8")
            self.assertIn(self.package.context.report_run_id, slide_text)


if __name__ == "__main__":
    unittest.main()
