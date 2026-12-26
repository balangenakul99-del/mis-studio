"""Local SQLite persistence for financial report reviewer decisions."""
from __future__ import annotations

import hashlib
import os
import sqlite3
from pathlib import Path
from typing import Iterable

REVIEW_FIELDS = ("Management Explanation", "Reviewer Status", "Reviewer Comments")
REVIEW_STATUSES = ("Pending", "In Review", "Solved")


def default_review_database_path() -> Path:
    """Use an ignored local data folder; allow deployments to override the location."""
    configured = os.environ.get("MIS_STUDIO_DATA_DIR")
    data_dir = Path(configured).expanduser() if configured else Path(__file__).resolve().parents[2] / "data"
    return data_dir / "review_workflow.sqlite3"


def _connect(path: str | Path) -> sqlite3.Connection:
    database = Path(path)
    database.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(database)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute(
        """CREATE TABLE IF NOT EXISTS reviewer_decisions (
            review_key TEXT PRIMARY KEY,
            entity TEXT NOT NULL,
            period TEXT NOT NULL,
            observation_type TEXT NOT NULL,
            observation TEXT NOT NULL,
            source_references TEXT NOT NULL,
            management_explanation TEXT NOT NULL DEFAULT '',
            reviewer_status TEXT NOT NULL DEFAULT 'Pending'
                CHECK (reviewer_status IN ('Pending', 'In Review', 'Solved')),
            reviewer_comments TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )"""
    )
    return connection


def make_review_key(entity: str, period: str, row: dict) -> str:
    """Stable key for the same observation in the same entity/reporting period."""
    identity = "\\x1f".join((
        entity.strip(), period.strip(), str(row.get("Type", "")),
        str(row.get("Observation / Metric", "")), str(row.get("Period", "")),
        str(row.get("Source References", "")),
    ))
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()


def load_review_decisions(database_path: str | Path, review_keys: Iterable[str]) -> dict[str, dict[str, str]]:
    keys = tuple(dict.fromkeys(str(key) for key in review_keys))
    if not keys:
        return {}
    connection = _connect(database_path)
    try:
        placeholders = ",".join("?" for _ in keys)
        rows = connection.execute(
            f"SELECT review_key, management_explanation, reviewer_status, reviewer_comments "
            f"FROM reviewer_decisions WHERE review_key IN ({placeholders})", keys,
        ).fetchall()
        return {
            row["review_key"]: {
                "Management Explanation": row["management_explanation"],
                "Reviewer Status": row["reviewer_status"],
                "Reviewer Comments": row["reviewer_comments"],
            }
            for row in rows
        }
    finally:
        connection.close()


def save_review_decisions(
    database_path: str | Path,
    *,
    entity: str,
    period: str,
    rows: Iterable[dict],
) -> int:
    """Persist explicitly submitted reviewer fields; never alter source or calculated values."""
    records = []
    for row in rows:
        status = str(row.get("Reviewer Status", "Pending") or "Pending")
        if status not in REVIEW_STATUSES:
            raise ValueError(f"Invalid reviewer status: {status}")
        records.append((
            str(row["Review Key"]), entity.strip(), period.strip(),
            str(row.get("Type", "")), str(row.get("Observation / Metric", "")),
            str(row.get("Source References", "")),
            str(row.get("Management Explanation", "") or ""), status,
            str(row.get("Reviewer Comments", "") or ""),
        ))
    if not records:
        return 0
    connection = _connect(database_path)
    try:
        connection.executemany(
            """INSERT INTO reviewer_decisions
               (review_key, entity, period, observation_type, observation,
                source_references, management_explanation, reviewer_status, reviewer_comments,
                updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
               ON CONFLICT(review_key) DO UPDATE SET
                 management_explanation=excluded.management_explanation,
                 reviewer_status=excluded.reviewer_status,
                 reviewer_comments=excluded.reviewer_comments,
                 updated_at=CURRENT_TIMESTAMP""",
            records,
        )
        connection.commit()
        return len(records)
    finally:
        connection.close()
