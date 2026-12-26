from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from mis.financial.review_store import (
    load_review_decisions, make_review_key, save_review_decisions,
)


class ReviewerDecisionStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "review.sqlite3"
        self.entity = "Example Private Limited"
        self.period = "FY 2026-27"
        self.observation = {
            "Type": "Calculated fact",
            "Observation / Metric": "Revenue from operations",
            "Period": "Current",
            "Source References": "TB_Current:12, TB_Current:13",
            "Formula / Rule": "Sum of approved mapped balances",
            "Value": 1500,
            "Management Explanation": "",
            "Reviewer Status": "Pending",
            "Reviewer Comments": "",
        }
        self.key = make_review_key(self.entity, self.period, self.observation)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_review_decisions_persist_and_reload(self):
        row = dict(self.observation, **{
            "Review Key": self.key,
            "Management Explanation": "Increase due to additional sales.",
            "Reviewer Status": "In Review",
            "Reviewer Comments": "Agreed to supporting sales register.",
        })
        self.assertEqual(save_review_decisions(
            self.database, entity=self.entity, period=self.period, rows=[row],
        ), 1)
        # A fresh connection simulates a later app session.
        loaded = load_review_decisions(self.database, [self.key])
        self.assertEqual(loaded[self.key]["Reviewer Status"], "In Review")
        self.assertEqual(
            loaded[self.key]["Management Explanation"],
            "Increase due to additional sales.",
        )
        self.assertEqual(
            loaded[self.key]["Reviewer Comments"],
            "Agreed to supporting sales register.",
        )

    def test_review_key_is_stable_and_changes_with_source_reference(self):
        self.assertEqual(self.key, make_review_key(self.entity, self.period, self.observation))
        changed = dict(self.observation, **{"Source References": "TB_Current:14"})
        self.assertNotEqual(self.key, make_review_key(self.entity, self.period, changed))

    def test_invalid_status_is_rejected(self):
        row = dict(self.observation, **{"Review Key": self.key, "Reviewer Status": "Approved"})
        with self.assertRaisesRegex(ValueError, "Invalid reviewer status"):
            save_review_decisions(
                self.database, entity=self.entity, period=self.period, rows=[row],
            )

    def test_empty_lookup_and_save_are_safe(self):
        self.assertEqual(load_review_decisions(self.database, []), {})
        self.assertEqual(save_review_decisions(
            self.database, entity=self.entity, period=self.period, rows=[],
        ), 0)


if __name__ == "__main__":
    unittest.main()
