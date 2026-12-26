from __future__ import annotations

import unittest
from datetime import datetime, timezone
from dataclasses import replace
from io import BytesIO
import posixpath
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

    def test_excel_treats_untrusted_formula_like_text_as_literal(self):
        package = build_report_package(self.package.context, {
            "Summary": pd.DataFrame([{"Metric": "=HYPERLINK(\"https://example.invalid\",\"open\")", "Amount": 1}]),
        })
        workbook = load_workbook(BytesIO(render_excel(package)), read_only=False, data_only=False)
        cell = workbook["Summary"]["A6"]
        self.assertNotEqual(cell.data_type, "f")
        self.assertEqual(cell.value, "'=HYPERLINK(\"https://example.invalid\",\"open\")")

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

    def test_word_tables_fit_the_declared_landscape_page_width(self):
        payload = render_word(build_report_package(self.package.context, {
            "Wide detail": pd.DataFrame([{f"Column {index}": index for index in range(12)}]),
        }))
        with ZipFile(BytesIO(payload)) as archive:
            document = ElementTree.fromstring(archive.read("word/document.xml"))
        namespace = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        for table in document.findall(".//w:tbl", namespace):
            first_row = table.find("w:tr", namespace)
            self.assertIsNotNone(first_row)
            widths = [
                int(cell.find("w:tcPr/w:tcW", namespace).attrib["{http://schemas.openxmlformats.org/wordprocessingml/2006/main}w"])
                for cell in first_row.findall("w:tc", namespace)
            ]
            self.assertTrue(widths)
            self.assertLessEqual(sum(widths), 15398)

    def test_powerpoint_contains_a_slide_for_each_report_section(self):
        payload = render_powerpoint(self.package)
        with ZipFile(BytesIO(payload)) as archive:
            slide_names = [name for name in archive.namelist() if name.startswith("ppt/slides/slide") and name.endswith(".xml")]
            self.assertEqual(len(slide_names), len(self.package.section_names) + 3)
            for name in slide_names:
                ElementTree.fromstring(archive.read(name))
            slide_text = archive.read("ppt/slides/slide1.xml").decode("utf-8")
            self.assertIn(self.package.context.report_run_id, slide_text)
            summary_slide = next(
                archive.read(name).decode("utf-8")
                for name in slide_names
                if "Revenue" in archive.read(name).decode("utf-8")
            )
            self.assertIn('name="Cell 10"', summary_slide)
            self.assertIn('name="Cell 13"', summary_slide)


    def test_formats_share_run_identity_and_key_value(self):
        excel = load_workbook(BytesIO(render_excel(self.package)), read_only=True, data_only=True)
        self.assertEqual(excel["Summary"]["B6"].value, 1000)
        word = render_word(self.package)
        with ZipFile(BytesIO(word)) as archive:
            doc = ElementTree.fromstring(archive.read("word/document.xml"))
            word_text = " ".join(node.text or "" for node in doc.iter() if node.tag.endswith("}t"))
        self.assertIn("1000", word_text)
        powerpoint = render_powerpoint(self.package)
        with ZipFile(BytesIO(powerpoint)) as archive:
            slide_text = " ".join(archive.read(name).decode("utf-8") for name in archive.namelist() if name.startswith("ppt/slides/slide") and name.endswith(".xml"))
        self.assertIn("1000", slide_text)
        self.assertIn(self.package.context.report_run_id, slide_text)

    def test_office_packages_have_well_formed_xml_and_resolvable_relationships(self):
        for payload in (render_word(self.package), render_powerpoint(self.package)):
            with ZipFile(BytesIO(payload)) as archive:
                names = set(archive.namelist())
                for name in names:
                    if name.endswith((".xml", ".rels")):
                        ElementTree.fromstring(archive.read(name))
                    if name.endswith(".rels"):
                        rel_dir = posixpath.dirname(name)
                        base = "" if rel_dir == "_rels" else rel_dir.removesuffix("/_rels")
                        root = ElementTree.fromstring(archive.read(name))
                        for relationship in root:
                            if relationship.attrib.get("TargetMode") == "External":
                                continue
                            target = posixpath.normpath(posixpath.join(base, relationship.attrib["Target"]))
                            self.assertIn(target, names, f"{name} references missing {target}")

    def test_executive_view_is_applied_consistently_to_office_outputs(self):
        context = replace(self.package.context, report_view="executive")
        package = build_report_package(context, {
            "Summary": pd.DataFrame([{"Metric": "Revenue", "Amount": 1000}]),
            "Balance Sheet": pd.DataFrame([{"Particulars": "Cash", "Amount": 700}]),
            "Profit and Loss": pd.DataFrame([{"Particulars": "Sales", "Amount": 1000}]),
            "Comparatives": pd.DataFrame([{"Presentation Line": "Revenue", "Current Period": 1000, "Previous Period": 900}]),
            "Ratios": pd.DataFrame([{"Ratio / KPI": "Current ratio", "Current": 1.5}]),
            "Commentary": pd.DataFrame([{"Observation": "Review revenue movement"}]),
            "Evidence & Review": pd.DataFrame([{"Reviewer Status": "Pending"}]),
            "Exceptions": pd.DataFrame([{"Reason": "Unmapped account"}]),
            "Report Scope & Availability": pd.DataFrame([{"Report Area": "Cash flow", "Status": "Not included"}]),
        })

        workbook = load_workbook(BytesIO(render_excel(package)), read_only=True, data_only=True)
        self.assertIn("Summary", workbook.sheetnames)
        self.assertIn("Report Scope & Availability", workbook.sheetnames)
        self.assertNotIn("Balance Sheet", workbook.sheetnames)
        self.assertNotIn("Evidence & Review", workbook.sheetnames)

        with ZipFile(BytesIO(render_word(package))) as archive:
            document = ElementTree.fromstring(archive.read("word/document.xml"))
            word_text = " ".join(node.text or "" for node in document.iter() if node.tag.endswith("}t"))
        self.assertIn("Revenue", word_text)
        self.assertIn("Report Scope & Availability", word_text)
        self.assertNotIn("Balance Sheet", word_text)

        with ZipFile(BytesIO(render_powerpoint(package))) as archive:
            slide_text = " ".join(
                node.text or ""
                for name in archive.namelist()
                if name.startswith("ppt/slides/slide") and name.endswith(".xml")
                for node in ElementTree.fromstring(archive.read(name)).iter()
                if node.tag.endswith("}t")
            )
        self.assertIn("Revenue", slide_text)
        self.assertIn("Report Scope & Availability", slide_text)
        self.assertNotIn("Balance Sheet", slide_text)

        pdf = render_pdf(package)
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertGreater(len(pdf), 500)

    def test_powerpoint_keeps_comparative_amounts_and_exception_reason(self):
        package = build_report_package(self.package.context, {
            "Comparatives": pd.DataFrame([{"Presentation Line": "Revenue", "Current Period": 1000, "Previous Period": 900, "Variance": 100, "Variance %": 11.11, "Current Source References": "TB_Current:7", "Comparative Source References": "TB_Prior:7"}]),
            "Exceptions": pd.DataFrame([{"Period": "Current", "Ledger Code": "X1", "Ledger Name": "Suspense", "Source Sheet": "TB_Current", "Source Row": 9, "Closing Net": 25, "Reason": "Unmapped account"}]),
        })
        with ZipFile(BytesIO(render_powerpoint(package))) as archive:
            content = " ".join(archive.read(name).decode("utf-8") for name in archive.namelist() if name.startswith("ppt/slides/slide") and name.endswith(".xml"))
        for expected in ("1000", "900", "100", "TB_Current:7", "Unmapped account", "Comparative movements"):
            self.assertIn(expected, content)
        with ZipFile(BytesIO(render_powerpoint(package))) as archive:
            chart_name = next(
                name for name in archive.namelist()
                if name.startswith("ppt/slides/slide")
                and name.endswith(".xml")
                and "Comparative movements" in archive.read(name).decode("utf-8")
            )
            chart = ElementTree.fromstring(archive.read(chart_name))
            namespace = {"p": "http://schemas.openxmlformats.org/presentationml/2006/main"}
            self.assertGreaterEqual(len(chart.findall(".//p:sp", namespace)), 9)
            chart_text = " ".join(node.text or "" for node in chart.iter() if node.tag.endswith("}t"))
            self.assertIn("Current: 1,000.00 | Previous: 900.00", chart_text)

if __name__ == "__main__":
    unittest.main()
