from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from mis.mapping.database import SCHEMA_VERSION, connect_database, initialize_database
from mis.mapping.taxonomy import CLASSIFICATION_BY_CODE, canonical_taxonomy


class MappingFoundationTests(unittest.TestCase):
    def test_taxonomy_codes_are_unique_and_suspense_requires_review(self):
        codes = [item.code for item in canonical_taxonomy]
        self.assertEqual(len(codes), len(set(codes)))
        self.assertEqual(CLASSIFICATION_BY_CODE["suspense_unidentified"].statement_element, "CLEARING_SUSPENSE")
        self.assertTrue(CLASSIFICATION_BY_CODE["suspense_unidentified"].mandatory_review)

    def test_database_initialization_is_idempotent_and_seeds_taxonomy(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "mapping.db"
            initialize_database(path)
            initialize_database(path)
            with connect_database(path) as connection:
                self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], SCHEMA_VERSION)
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM canonical_classifications").fetchone()[0], len(canonical_taxonomy))
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0], 1)

    def test_new_mapping_is_suggested_not_approved(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "mapping.db"
            initialize_database(path)
            with connect_database(path) as connection:
                entity_id = connection.execute(
                    "INSERT INTO entities(legal_name, entity_type) VALUES (?, ?)",
                    ("Synthetic Entity", "Company"),
                ).lastrowid
                profile_id = connection.execute(
                    "INSERT INTO reporting_profiles(entity_id, accounting_framework, presentation_profile) VALUES (?, ?, ?)",
                    (entity_id, "Ind AS", "SCHEDULE_III_DIVISION_II"),
                ).lastrowid
                account_id = connection.execute(
                    "INSERT INTO accounts(entity_id, source_account_name, normalized_account_name) VALUES (?, ?, ?)",
                    (entity_id, "Trade Receivables", "trade receivables"),
                ).lastrowid
                mapping_id = connection.execute(
                    "INSERT INTO account_mappings(account_id, profile_id) VALUES (?, ?)",
                    (account_id, profile_id),
                ).lastrowid
                status = connection.execute("SELECT mapping_status FROM account_mappings WHERE mapping_id=?", (mapping_id,)).fetchone()[0]
                self.assertEqual(status, "Suggested")

    def test_database_rejects_invalid_confidence_and_mapping_status(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "mapping.db"
            initialize_database(path)
            with connect_database(path) as connection:
                entity_id = connection.execute("INSERT INTO entities(legal_name, entity_type) VALUES (?, ?)", ("Synthetic", "Company")).lastrowid
                profile_id = connection.execute("INSERT INTO reporting_profiles(entity_id, accounting_framework, presentation_profile) VALUES (?, ?, ?)", (entity_id, "AS", "SCHEDULE_III_DIVISION_I")).lastrowid
                account_id = connection.execute("INSERT INTO accounts(entity_id, source_account_name, normalized_account_name) VALUES (?, ?, ?)", (entity_id, "Suspense", "suspense")).lastrowid
                with self.assertRaises(sqlite3.IntegrityError):
                    connection.execute("INSERT INTO account_mappings(account_id, profile_id, confidence_score) VALUES (?, ?, ?)", (account_id, profile_id, 1.5))
                with self.assertRaises(sqlite3.IntegrityError):
                    connection.execute("INSERT INTO account_mappings(account_id, profile_id, mapping_status) VALUES (?, ?, ?)", (account_id, profile_id, "Auto Approved"))


if __name__ == "__main__":
    unittest.main()
