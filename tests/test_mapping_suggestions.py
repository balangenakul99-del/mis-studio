from __future__ import annotations

import unittest
from decimal import Decimal

from mis.mapping.suggestions import normalize_account_name, suggest_mapping


class MappingSuggestionTests(unittest.TestCase):
    def test_normalization_does_not_change_source_value(self):
        self.assertEqual(normalize_account_name("  GST Input-CGST & SGST "), "gst input cgst and sgst")

    def test_exact_name_returns_explained_suggestion_not_approval(self):
        result = suggest_mapping("Trade Receivables")
        self.assertEqual(result.classification_code, "trade_receivables")
        self.assertEqual(result.confidence, 0.98)
        self.assertEqual(result.confidence_band, "High")
        self.assertEqual(result.rule_id, "exact.normalized_name")
        self.assertEqual(result.mapping_status, "Suggested")
        self.assertFalse(result.blocked)
        self.assertIn("Trade receivables", result.rationale)

    def test_phrase_rule_is_medium_confidence(self):
        result = suggest_mapping("Plant and Machinery - Factory")
        self.assertEqual(result.classification_code, "property_plant_equipment")
        self.assertEqual(result.confidence_band, "Medium")
        self.assertEqual(result.rule_id, "phrase.plant_machinery")

    def test_suspense_and_migration_are_blocked(self):
        for name in ("Opening Balance", "Migration Suspense", "Rounding Difference"):
            with self.subTest(name=name):
                result = suggest_mapping(name)
                self.assertEqual(result.classification_code, "suspense_unidentified")
                self.assertEqual(result.mapping_status, "Blocked")
                self.assertTrue(result.blocked)
                self.assertTrue(result.review_required)

    def test_ambiguous_names_are_not_classified(self):
        for name in ("Other", "General", "Control", "Adjustment", "Loan", "Deposit"):
            with self.subTest(name=name):
                result = suggest_mapping(name)
                self.assertIsNone(result.classification_code)
                self.assertEqual(result.mapping_status, "Needs Review")

    def test_tax_credit_suggestions_require_recoverability_review(self):
        result = suggest_mapping("GST Input CGST")
        self.assertEqual(result.classification_code, "other_assets")
        self.assertEqual(result.mapping_status, "Needs Review")
        self.assertTrue(result.review_required)
        self.assertIn("recoverability", result.rationale)

    def test_source_group_is_only_a_medium_confidence_fallback(self):
        result = suggest_mapping("ABC Customer", source_group="Sundry Debtors")
        self.assertEqual(result.classification_code, "trade_receivables")
        self.assertEqual(result.rule_id, "group.exact_name")
        self.assertEqual(result.confidence, 0.82)

    def test_opposite_balance_sign_requires_review(self):
        result = suggest_mapping("Trade Payables", closing_balance=Decimal("1250"))
        self.assertEqual(result.classification_code, "trade_payables")
        self.assertEqual(result.mapping_status, "Needs Review")
        self.assertTrue(result.review_required)
        self.assertIn("Balance sign differs", result.rationale)

    def test_blank_name_and_unknown_name_require_manual_review(self):
        self.assertEqual(suggest_mapping(" ").rule_id, "input.missing_name")
        self.assertEqual(suggest_mapping("XYZ Misc Ledger").rule_id, "manual.no_rule")


if __name__ == "__main__":
    unittest.main()
