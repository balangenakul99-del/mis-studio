from __future__ import annotations

import unittest
from datetime import datetime, timezone
from dataclasses import replace

import pandas as pd

from mis.reporting import ReportRunContext, build_report_package, report_content_fingerprint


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

    def test_executive_view_includes_only_board_level_sections(self):
        context = replace(self.context, report_view="executive")
        package = build_report_package(context, {
            "Summary": pd.DataFrame({"Amount": [100]}),
            "Balance Sheet": pd.DataFrame({"Amount": [80]}),
            "Profit and Loss": pd.DataFrame({"Amount": [20]}),
            "Comparatives": pd.DataFrame({"Variance": [10]}),
            "Ratios": pd.DataFrame({"Ratio": ["1.5"]}),
            "Commentary": pd.DataFrame({"Observation": ["Review movement"]}),
            "Evidence & Review": pd.DataFrame({"Status": ["Pending"]}),
            "Exceptions": pd.DataFrame({"Reason": ["Unmapped"]}),
            "Report Scope & Availability": pd.DataFrame({"Status": ["Partial"]}),
        })
        self.assertEqual(
            package.visible_section_names,
            ("Summary", "Comparatives", "Ratios", "Commentary", "Report Scope & Availability"),
        )
        self.assertEqual(tuple(package.to_frames()), package.visible_section_names)
        self.assertEqual(len(package.section_names), 9)

    def test_detailed_and_combined_views_retain_all_sections(self):
        frames = {
            "Summary": pd.DataFrame({"Amount": [100]}),
            "Balance Sheet": pd.DataFrame({"Amount": [80]}),
            "Evidence & Review": pd.DataFrame({"Status": ["Pending"]}),
        }
        for view in ("detailed", "combined"):
            package = build_report_package(replace(self.context, report_view=view), frames)
            self.assertEqual(tuple(package.to_frames()), tuple(frames))

    def test_report_fingerprint_is_stable_and_changes_with_data_or_inputs(self):
        frames = {"Evidence & Review": pd.DataFrame([
            {"Value": 0, "Reviewer Status": "Pending"},
            {"Value": None, "Reviewer Status": "Solved"},
        ])}
        inputs = {"source_sha256": "a" * 64, "report_view": "detailed"}
        original = report_content_fingerprint(frames, inputs=inputs)
        self.assertEqual(original, report_content_fingerprint(frames, inputs=inputs))

        changed_review = {"Evidence & Review": frames["Evidence & Review"].copy()}
        changed_review["Evidence & Review"].loc[0, "Reviewer Status"] = "In Review"
        self.assertNotEqual(original, report_content_fingerprint(changed_review, inputs=inputs))

        changed_inputs = {**inputs, "report_view": "executive"}
        self.assertNotEqual(original, report_content_fingerprint(frames, inputs=changed_inputs))

    def test_empty_package_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "At least one"):
            build_report_package(self.context, {})

    def test_non_dataframe_section_is_rejected(self):
        with self.assertRaises(TypeError):
            build_report_package(self.context, {"Summary": [{"Amount": 1}]})


if __name__ == "__main__":
    unittest.main()
