"""SQLite persistence foundation for governed financial account mappings."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

SCHEMA_VERSION = 1

_SCHEMA = """
CREATE TABLE IF NOT EXISTS entities (
    entity_id INTEGER PRIMARY KEY,
    legal_name TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    industry TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS reporting_profiles (
    profile_id INTEGER PRIMARY KEY,
    entity_id INTEGER NOT NULL REFERENCES entities(entity_id),
    accounting_framework TEXT NOT NULL,
    presentation_profile TEXT NOT NULL,
    presentation_currency TEXT NOT NULL DEFAULT 'INR',
    financial_year_start TEXT,
    effective_from TEXT,
    effective_to TEXT,
    profile_version INTEGER NOT NULL DEFAULT 1 CHECK (profile_version > 0),
    applicability_confirmed INTEGER NOT NULL DEFAULT 0 CHECK (applicability_confirmed IN (0, 1)),
    confirmed_by TEXT,
    confirmed_at TEXT,
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (effective_to IS NULL OR effective_from IS NULL OR effective_to >= effective_from)
);
CREATE TABLE IF NOT EXISTS accounts (
    account_id INTEGER PRIMARY KEY,
    entity_id INTEGER NOT NULL REFERENCES entities(entity_id),
    source_account_code TEXT,
    source_account_name TEXT NOT NULL,
    normalized_account_name TEXT NOT NULL,
    source_group TEXT,
    first_seen_period TEXT,
    last_seen_period TEXT,
    active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_accounts_entity_code ON accounts(entity_id, source_account_code);
CREATE INDEX IF NOT EXISTS idx_accounts_entity_name ON accounts(entity_id, normalized_account_name);
CREATE TABLE IF NOT EXISTS canonical_classifications (
    code TEXT PRIMARY KEY,
    label TEXT NOT NULL,
    statement_element TEXT NOT NULL,
    normal_balance TEXT NOT NULL CHECK (normal_balance IN ('DEBIT', 'CREDIT', 'VARIABLE')),
    contra_account INTEGER NOT NULL DEFAULT 0 CHECK (contra_account IN (0, 1)),
    requires_supplementary_data INTEGER NOT NULL DEFAULT 0 CHECK (requires_supplementary_data IN (0, 1)),
    mandatory_review INTEGER NOT NULL DEFAULT 0 CHECK (mandatory_review IN (0, 1)),
    active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1))
);
CREATE TABLE IF NOT EXISTS account_mappings (
    mapping_id INTEGER PRIMARY KEY,
    account_id INTEGER NOT NULL REFERENCES accounts(account_id),
    profile_id INTEGER NOT NULL REFERENCES reporting_profiles(profile_id),
    economic_nature_code TEXT REFERENCES canonical_classifications(code),
    statement_element TEXT,
    presentation_line TEXT,
    note_group TEXT,
    sub_note_group TEXT,
    current_noncurrent TEXT,
    mis_category TEXT,
    mapping_status TEXT NOT NULL DEFAULT 'Suggested'
      CHECK (mapping_status IN ('Suggested', 'Needs Review', 'Approved', 'Rejected', 'Superseded', 'Blocked')),
    confidence_score REAL CHECK (confidence_score IS NULL OR (confidence_score >= 0 AND confidence_score <= 1)),
    suggestion_method TEXT,
    rule_id TEXT,
    rationale TEXT,
    effective_from TEXT,
    effective_to TEXT,
    mapping_version INTEGER NOT NULL DEFAULT 1 CHECK (mapping_version > 0),
    previous_mapping_id INTEGER REFERENCES account_mappings(mapping_id),
    reviewer TEXT,
    reviewed_at TEXT,
    approval_note TEXT,
    change_reason TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(account_id, profile_id, mapping_version)
);
CREATE INDEX IF NOT EXISTS idx_mappings_status ON account_mappings(mapping_status);
CREATE INDEX IF NOT EXISTS idx_mappings_account_profile
  ON account_mappings(account_id, profile_id, mapping_version);
CREATE TABLE IF NOT EXISTS mapping_audit_events (
    event_id INTEGER PRIMARY KEY,
    mapping_id INTEGER NOT NULL REFERENCES account_mappings(mapping_id),
    event_type TEXT NOT NULL,
    actor TEXT,
    event_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    before_json TEXT,
    after_json TEXT,
    reason TEXT
);
CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


@contextmanager
def connect_database(database_path: str | Path) -> Iterator[sqlite3.Connection]:
    """Yield a SQLite connection; commit on success and always close it."""
    path = Path(database_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database(database_path: str | Path) -> None:
    """Create the current schema and seed the canonical taxonomy idempotently."""
    from mis.mapping.taxonomy import canonical_taxonomy

    with connect_database(database_path) as connection:
        connection.executescript(_SCHEMA)
        connection.executemany(
            """INSERT INTO canonical_classifications
               (code, label, statement_element, normal_balance, contra_account,
                requires_supplementary_data, mandatory_review)
               VALUES (?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(code) DO UPDATE SET
                label=excluded.label, statement_element=excluded.statement_element,
                normal_balance=excluded.normal_balance, contra_account=excluded.contra_account,
                requires_supplementary_data=excluded.requires_supplementary_data,
                mandatory_review=excluded.mandatory_review""",
            [(x.code, x.label, x.statement_element, x.normal_balance, int(x.contra_account),
              int(x.requires_supplementary_data), int(x.mandatory_review)) for x in canonical_taxonomy],
        )
        connection.execute("INSERT OR IGNORE INTO schema_migrations(version) VALUES (?)", (SCHEMA_VERSION,))
        connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
