from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from mis.mapping.database import connect_database, initialize_database
from mis.mapping.workflow import (
    approve_mapping, approved_mappings_for_statements, create_mapping,
    list_mappings, reject_mapping, update_mapping_candidate,
)


class MappingWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "mapping.db"
        initialize_database(self.db)
        with connect_database(self.db) as con:
            self.entity_id = con.execute(
                "INSERT INTO entities(legal_name, entity_type) VALUES ('Synthetic Co', 'Company')"
            ).lastrowid
            self.profile_id = con.execute(
                """INSERT INTO reporting_profiles
                   (entity_id, accounting_framework, presentation_profile, applicability_confirmed)
                   VALUES (?, 'Ind AS', 'SCHEDULE_III_DIVISION_II', 1)""",
                (self.entity_id,),
            ).lastrowid

    def tearDown(self):
        self.temp.cleanup()

    def create(self, name="Cash", code="cash_and_bank", status="Suggested"):
        return create_mapping(
            self.db, entity_id=self.entity_id, profile_id=self.profile_id,
            source_account_name=name, source_account_code="100",
            economic_nature_code=code, mapping_status=status,
            confidence_score=0.98, suggestion_method="exact",
            rule_id="exact.normalized_name", rationale="Deterministic suggestion.",
            presentation_line="cash_equivalents" if code == "cash_and_bank" else None,
            current_noncurrent="Current" if code == "cash_and_bank" else None,
        )

    def test_creation_never_allows_direct_approval(self):
        with self.assertRaises(ValueError):
            self.create(status="Approved")

    def test_approval_requires_reviewer_and_reason(self):
        mapping_id = self.create()
        with self.assertRaises(ValueError):
            approve_mapping(self.db, mapping_id, reviewer="Reviewer", approval_note="")
        approve_mapping(self.db, mapping_id, reviewer="Reviewer A", approval_note="Checked ledger nature and supporting ledger.")
        item = list_mappings(self.db, self.profile_id)[0]
        self.assertEqual(item["mapping_status"], "Approved")
        self.assertEqual(item["reviewer"], "Reviewer A")

    def test_approval_requires_confirmed_reporting_profile(self):
        mapping_id = self.create()
        with connect_database(self.db) as con:
            con.execute("UPDATE reporting_profiles SET applicability_confirmed=0 WHERE profile_id=?", (self.profile_id,))
        with self.assertRaisesRegex(ValueError, "must be confirmed"):
            approve_mapping(self.db, mapping_id, reviewer="Reviewer", approval_note="Reviewed.")

    def test_mandatory_review_suspense_can_never_be_approved(self):
        mapping_id = self.create("Opening Balance Suspense", "suspense_unidentified", "Blocked")
        with self.assertRaisesRegex(ValueError, "permanently excluded"):
            approve_mapping(self.db, mapping_id, reviewer="Reviewer", approval_note="Reviewed.")

    def test_approval_is_audited_and_only_approved_mapping_is_exported(self):
        mapping_id = self.create()
        self.assertEqual(approved_mappings_for_statements(self.db, self.profile_id), {})
        approve_mapping(self.db, mapping_id, reviewer="Reviewer A", approval_note="Matched to bank statement.")
        approved = approved_mappings_for_statements(self.db, self.profile_id)
        self.assertEqual(approved["code:100"]["economic_nature_code"], "cash_and_bank")
        with connect_database(self.db) as con:
            events = con.execute(
                "SELECT event_type, actor, before_json, after_json, reason FROM mapping_audit_events WHERE mapping_id=?",
                (mapping_id,),
            ).fetchall()
        self.assertEqual([event["event_type"] for event in events], ["CREATED", "APPROVED"])
        self.assertEqual(events[-1]["actor"], "Reviewer A")
        self.assertEqual(json.loads(events[-1]["before_json"])["mapping_status"], "Suggested")
        self.assertEqual(events[-1]["reason"], "Matched to bank statement.")

    def test_rejection_is_audited_and_not_exported(self):
        mapping_id = self.create("Miscellaneous", None)
        reject_mapping(self.db, mapping_id, reviewer="Reviewer B", reason="Insufficient ledger description.")
        self.assertEqual(list_mappings(self.db, self.profile_id)[0]["mapping_status"], "Rejected")
        self.assertEqual(approved_mappings_for_statements(self.db, self.profile_id), {})

    def test_entity_and_profile_mismatch_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "does not belong"):
            create_mapping(self.db, entity_id=999, profile_id=self.profile_id, source_account_name="Cash")


    def test_manual_reclassification_is_audited_before_approval(self):
        mapping_id = self.create("Unclear ledger", None)
        update_mapping_candidate(
            self.db, mapping_id, economic_nature_code="other_assets",
            reviewer="Reviewer C", reason="Reviewed ledger detail and supporting schedule.",
        )
        item = next(x for x in list_mappings(self.db, self.profile_id) if x["mapping_id"] == mapping_id)
        self.assertEqual(item["economic_nature_code"], "other_assets")
        self.assertEqual(item["mapping_status"], "Suggested")
        with connect_database(self.db) as con:
            event = con.execute(
                "SELECT event_type, actor, before_json, after_json, reason FROM mapping_audit_events WHERE mapping_id=? ORDER BY event_id DESC LIMIT 1",
                (mapping_id,),
            ).fetchone()
        self.assertEqual(event["event_type"], "CLASSIFICATION_CHANGED")
        self.assertEqual(event["actor"], "Reviewer C")
        self.assertIsNone(json.loads(event["before_json"])["economic_nature_code"])
        self.assertEqual(json.loads(event["after_json"])["economic_nature_code"], "other_assets")
        self.assertIn("supporting schedule", event["reason"])

    def test_mandatory_review_classification_stays_blocked_after_reclassification(self):
        mapping_id = self.create("Cash suspense", "cash_and_bank")
        update_mapping_candidate(
            self.db, mapping_id, economic_nature_code="suspense_unidentified",
            reviewer="Reviewer C", reason="Unresolved suspense balance.",
        )
        item = next(x for x in list_mappings(self.db, self.profile_id) if x["mapping_id"] == mapping_id)
        self.assertEqual(item["mapping_status"], "Blocked")
        with self.assertRaisesRegex(ValueError, "permanently excluded"):
            approve_mapping(self.db, mapping_id, reviewer="Reviewer C", approval_note="Reviewed.")


    def test_schedule_presentation_details_are_persisted_and_audited(self):
        mapping_id = self.create("Bank loan", "borrowings")
        update_mapping_candidate(
            self.db, mapping_id, economic_nature_code="borrowings",
            presentation_line="short_borrowings", note_group="Borrowings",
            sub_note_group="Secured", current_noncurrent="Current",
            reviewer="Reviewer D", reason="Reviewed sanction letter and repayment terms.",
        )
        item = next(x for x in list_mappings(self.db, self.profile_id) if x["mapping_id"] == mapping_id)
        self.assertEqual(item["presentation_line"], "short_borrowings")
        self.assertEqual(item["note_group"], "Borrowings")
        self.assertEqual(item["sub_note_group"], "Secured")
        self.assertEqual(item["current_noncurrent"], "Current")
        approve_mapping(
            self.db, mapping_id, reviewer="Reviewer D",
            approval_note="Verified loan classification and current maturity.",
        )
        exported = approved_mappings_for_statements(self.db, self.profile_id)
        self.assertEqual(exported["code:100"]["current_noncurrent"], "Current")
        self.assertEqual(exported["code:100"]["presentation_line"], "short_borrowings")


    def test_schedule_iii_approval_requires_valid_face_line(self):
        mapping_id = create_mapping(
            self.db, entity_id=self.entity_id, profile_id=self.profile_id,
            source_account_name="Cash without face line", source_account_code="999",
            economic_nature_code="cash_and_bank",
        )
        with self.assertRaisesRegex(ValueError, "presentation line"):
            approve_mapping(
                self.db, mapping_id, reviewer="Reviewer E",
                approval_note="Reviewed but presentation line not selected.",
            )


    def test_division_three_nbfc_profile_accepts_only_nbfc_face_line(self):
        with connect_database(self.db) as con:
            nbfc_profile_id = con.execute(
                """INSERT INTO reporting_profiles
                   (entity_id, accounting_framework, presentation_profile, applicability_confirmed)
                   VALUES (?, 'Ind AS', 'SCHEDULE_III_DIVISION_III', 1)""",
                (self.entity_id,),
            ).lastrowid
        mapping_id = create_mapping(
            self.db, entity_id=self.entity_id, profile_id=nbfc_profile_id,
            source_account_name="NBFC cash", source_account_code="NBFC-CASH",
            economic_nature_code="cash_and_bank",
        )
        update_mapping_candidate(
            self.db, mapping_id, economic_nature_code="cash_and_bank",
            presentation_line="nbfc_cash", reviewer="Reviewer F",
            reason="Verified NBFC cash and cash equivalents.",
        )
        approve_mapping(
            self.db, mapping_id, reviewer="Reviewer F",
            approval_note="Confirmed NBFC Division III face classification.",
        )
        self.assertEqual(
            approved_mappings_for_statements(self.db, nbfc_profile_id)["code:nbfc-cash"]["presentation_line"],
            "nbfc_cash",
        )


if __name__ == "__main__":
    unittest.main()
