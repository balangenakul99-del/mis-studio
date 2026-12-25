"""Audited account mapping lifecycle for a confirmed reporting profile."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .database import connect_database
from .suggestions import normalize_account_name
from .taxonomy import CLASSIFICATION_BY_CODE


def create_mapping(
    database_path: str | Path,
    *,
    entity_id: int,
    profile_id: int,
    source_account_name: str,
    source_account_code: str | None = None,
    source_group: str | None = None,
    economic_nature_code: str | None = None,
    mapping_status: str = "Suggested",
    confidence_score: float | None = None,
    suggestion_method: str | None = None,
    rule_id: str | None = None,
    rationale: str | None = None,
    presentation_line: str | None = None,
    note_group: str | None = None,
    sub_note_group: str | None = None,
    current_noncurrent: str | None = None,
) -> int:
    """Create a mapping candidate. Creation can never directly approve a mapping."""
    if mapping_status not in {"Suggested", "Needs Review", "Blocked"}:
        raise ValueError("New mappings must be Suggested, Needs Review or Blocked.")
    if not source_account_name or not source_account_name.strip():
        raise ValueError("Source account name is required.")
    classification = CLASSIFICATION_BY_CODE.get(economic_nature_code) if economic_nature_code else None
    if economic_nature_code and classification is None:
        raise ValueError("Unknown economic-nature classification.")
    if classification and classification.mandatory_review:
        mapping_status = "Blocked"
    normalized = normalize_account_name(source_account_name)
    with connect_database(database_path) as connection:
        profile = connection.execute(
            "SELECT entity_id FROM reporting_profiles WHERE profile_id=?", (profile_id,)
        ).fetchone()
        if profile is None or profile["entity_id"] != entity_id:
            raise ValueError("Reporting profile does not belong to the selected entity.")
        account_id = connection.execute(
            """INSERT INTO accounts
               (entity_id, source_account_code, source_account_name, normalized_account_name, source_group)
               VALUES (?, ?, ?, ?, ?)""",
            (entity_id, source_account_code, source_account_name.strip(), normalized, source_group),
        ).lastrowid
        mapping_id = connection.execute(
            """INSERT INTO account_mappings
               (account_id, profile_id, economic_nature_code, statement_element,
                mapping_status, confidence_score, suggestion_method, rule_id, rationale,
                presentation_line, note_group, sub_note_group, current_noncurrent)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (account_id, profile_id, economic_nature_code,
             classification.statement_element if classification else None,
             mapping_status, confidence_score, suggestion_method, rule_id, rationale,
             presentation_line, note_group, sub_note_group, current_noncurrent),
        ).lastrowid
        after = {
            "account_id": account_id, "profile_id": profile_id,
            "economic_nature_code": economic_nature_code,
            "mapping_status": mapping_status, "confidence_score": confidence_score,
            "presentation_line": presentation_line, "note_group": note_group,
            "sub_note_group": sub_note_group, "current_noncurrent": current_noncurrent,
        }
        connection.execute(
            """INSERT INTO mapping_audit_events
               (mapping_id, event_type, actor, after_json, reason)
               VALUES (?, 'CREATED', 'system', ?, ?)""",
            (mapping_id, json.dumps(after, sort_keys=True), rationale),
        )
        return int(mapping_id)


def approve_mapping(
    database_path: str | Path,
    mapping_id: int,
    *,
    reviewer: str,
    approval_note: str,
) -> None:
    """Approve a candidate after explicit human review and confirmed profile applicability."""
    if not reviewer or not reviewer.strip():
        raise ValueError("Reviewer identity is required.")
    if not approval_note or not approval_note.strip():
        raise ValueError("An approval note explaining the review is required.")
    with connect_database(database_path) as connection:
        row = connection.execute(
            """SELECT m.*, c.mandatory_review, c.statement_element AS classification_element,
                      p.applicability_confirmed, p.presentation_profile
               FROM account_mappings m
               LEFT JOIN canonical_classifications c ON c.code=m.economic_nature_code
               JOIN reporting_profiles p ON p.profile_id=m.profile_id
               WHERE m.mapping_id=?""",
            (mapping_id,),
        ).fetchone()
        if row is None:
            raise ValueError("Mapping does not exist.")
        if row["mandatory_review"]:
            raise ValueError("This classification is permanently excluded from ordinary approval.")
        if row["mapping_status"] not in {"Suggested", "Needs Review"}:
            raise ValueError("Only Suggested or Needs Review mappings can be approved.")
        if not row["economic_nature_code"]:
            raise ValueError("A classification must be selected before approval.")
        if not row["applicability_confirmed"]:
            raise ValueError("Reporting-profile applicability must be confirmed before approval.")
        profile_name = str(row["presentation_profile"] or "").upper()
        if "SCHEDULE III" in profile_name or "SCHEDULE_III" in profile_name:
            division = "III" if "DIVISION III" in profile_name or "DIVISION_III" in profile_name else (
                "II" if "DIVISION II" in profile_name or "DIVISION_II" in profile_name else (
                    "I" if "DIVISION I" in profile_name or "DIVISION_I" in profile_name else None
                )
            )
            if division is None or not row["presentation_line"]:
                raise ValueError("A valid Schedule III presentation line must be selected before approval.")
            from mis.financial.schedule_iii import line_by_code
            presentation = line_by_code(division, row["presentation_line"])
            if presentation is None:
                raise ValueError("The selected presentation line does not belong to the confirmed Schedule III division.")
            expected_element = row["classification_element"]
            expected_element = {"CONTRA_ASSET": "ASSET", "CONTRA_INCOME": "INCOME"}.get(expected_element, expected_element)
            if presentation.element != expected_element:
                raise ValueError("The selected Schedule III line is inconsistent with the economic-nature classification.")
            if division in {"I", "II"} and expected_element in {"ASSET", "LIABILITY"}:
                if row["current_noncurrent"] != presentation.current_noncurrent or not row["current_noncurrent"]:
                    raise ValueError("A matching current/non-current classification is required for this Schedule III line.")
        before = {key: row[key] for key in (
            "mapping_status", "economic_nature_code", "statement_element",
            "presentation_line", "note_group", "sub_note_group", "current_noncurrent",
        )}
        connection.execute(
            """UPDATE account_mappings
               SET mapping_status='Approved', reviewer=?, reviewed_at=CURRENT_TIMESTAMP,
                   approval_note=?, change_reason=?
               WHERE mapping_id=?""",
            (reviewer.strip(), approval_note.strip(), approval_note.strip(), mapping_id),
        )
        after = dict(before, mapping_status="Approved", reviewer=reviewer.strip(),
                     approval_note=approval_note.strip())
        connection.execute(
            """INSERT INTO mapping_audit_events
               (mapping_id, event_type, actor, before_json, after_json, reason)
               VALUES (?, 'APPROVED', ?, ?, ?, ?)""",
            (mapping_id, reviewer.strip(), json.dumps(before, sort_keys=True),
             json.dumps(after, sort_keys=True), approval_note.strip()),
        )


def reject_mapping(
    database_path: str | Path,
    mapping_id: int,
    *,
    reviewer: str,
    reason: str,
) -> None:
    if not reviewer or not reviewer.strip() or not reason or not reason.strip():
        raise ValueError("Reviewer identity and rejection reason are required.")
    with connect_database(database_path) as connection:
        row = connection.execute(
            "SELECT mapping_status FROM account_mappings WHERE mapping_id=?", (mapping_id,)
        ).fetchone()
        if row is None:
            raise ValueError("Mapping does not exist.")
        if row["mapping_status"] in {"Approved", "Rejected", "Superseded"}:
            raise ValueError("This mapping cannot be rejected from its current status.")
        before = {"mapping_status": row["mapping_status"]}
        connection.execute(
            """UPDATE account_mappings SET mapping_status='Rejected', reviewer=?,
               reviewed_at=CURRENT_TIMESTAMP, approval_note=?, change_reason=?
               WHERE mapping_id=?""",
            (reviewer.strip(), reason.strip(), reason.strip(), mapping_id),
        )
        connection.execute(
            """INSERT INTO mapping_audit_events
               (mapping_id, event_type, actor, before_json, after_json, reason)
               VALUES (?, 'REJECTED', ?, ?, ?, ?)""",
            (mapping_id, reviewer.strip(), json.dumps(before),
             json.dumps({"mapping_status": "Rejected", "reviewer": reviewer.strip()}),
             reason.strip()),
        )


def list_mappings(database_path: str | Path, profile_id: int) -> list[dict[str, Any]]:
    with connect_database(database_path) as connection:
        rows = connection.execute(
            """SELECT m.mapping_id, m.mapping_version, m.economic_nature_code,
                      m.statement_element, m.presentation_line, m.note_group,
                      m.sub_note_group, m.current_noncurrent, m.mapping_status, m.confidence_score,
                      m.suggestion_method, m.rule_id, m.rationale, m.reviewer,
                      m.reviewed_at, a.source_account_code, a.source_account_name,
                      a.source_group, c.label AS classification_label,
                      c.mandatory_review
               FROM account_mappings m
               JOIN accounts a ON a.account_id=m.account_id
               LEFT JOIN canonical_classifications c ON c.code=m.economic_nature_code
               WHERE m.profile_id=?
               ORDER BY a.source_account_name, m.mapping_version DESC""",
            (profile_id,),
        ).fetchall()
        return [dict(row) for row in rows]


def approved_mappings_for_statements(
    database_path: str | Path, profile_id: int
) -> dict[str, dict[str, Any]]:
    """Return only latest approved mappings in the statement builder's input shape."""
    from mis.financial.statements import account_key

    with connect_database(database_path) as connection:
        rows = connection.execute(
            """SELECT a.source_account_code, a.source_account_name,
                      m.economic_nature_code, m.mapping_status, m.presentation_line,
                      m.note_group, m.sub_note_group, m.current_noncurrent
               FROM account_mappings m
               JOIN accounts a ON a.account_id=m.account_id
               JOIN reporting_profiles p ON p.profile_id=m.profile_id
               WHERE m.profile_id=? AND m.mapping_status='Approved'
                 AND m.mapping_version=(
                   SELECT MAX(m2.mapping_version) FROM account_mappings m2
                   WHERE m2.account_id=m.account_id AND m2.profile_id=m.profile_id
                 )
                 AND p.applicability_confirmed=1""",
            (profile_id,),
        ).fetchall()
        return {
            account_key(row["source_account_code"], row["source_account_name"]): {
                "mapping_status": "Approved",
                "economic_nature_code": row["economic_nature_code"],
                "presentation_line": row["presentation_line"],
                "note_group": row["note_group"],
                "sub_note_group": row["sub_note_group"],
                "current_noncurrent": row["current_noncurrent"],
            }
            for row in rows
        }


def update_mapping_candidate(
    database_path: str | Path,
    mapping_id: int,
    *,
    economic_nature_code: str | None,
    reviewer: str,
    reason: str,
    presentation_line: str | None = None,
    note_group: str | None = None,
    sub_note_group: str | None = None,
    current_noncurrent: str | None = None,
) -> None:
    """Change a non-final candidate classification and preserve before/after audit evidence."""
    if not reviewer or not reviewer.strip() or not reason or not reason.strip():
        raise ValueError("Reviewer identity and a substantive change reason are required.")
    classification = CLASSIFICATION_BY_CODE.get(economic_nature_code) if economic_nature_code else None
    if economic_nature_code and classification is None:
        raise ValueError("Unknown economic-nature classification.")
    status = "Blocked" if classification and classification.mandatory_review else (
        "Suggested" if classification else "Needs Review"
    )
    with connect_database(database_path) as connection:
        row = connection.execute(
            """SELECT mapping_status, economic_nature_code, statement_element,
                      presentation_line, note_group, sub_note_group, current_noncurrent
               FROM account_mappings WHERE mapping_id=?""",
            (mapping_id,),
        ).fetchone()
        if row is None:
            raise ValueError("Mapping does not exist.")
        if row["mapping_status"] not in {"Suggested", "Needs Review", "Blocked"}:
            raise ValueError("Only non-final mapping candidates can be reclassified.")
        before = {
            "mapping_status": row["mapping_status"],
            "economic_nature_code": row["economic_nature_code"],
            "statement_element": row["statement_element"],
            "presentation_line": row["presentation_line"],
            "note_group": row["note_group"],
            "sub_note_group": row["sub_note_group"],
            "current_noncurrent": row["current_noncurrent"],
        }
        connection.execute(
            """UPDATE account_mappings
               SET economic_nature_code=?, statement_element=?, mapping_status=?,
                   presentation_line=?, note_group=?, sub_note_group=?, current_noncurrent=?,
                   reviewer=?, reviewed_at=CURRENT_TIMESTAMP, approval_note=NULL,
                   change_reason=?
               WHERE mapping_id=?""",
            (economic_nature_code,
             classification.statement_element if classification else None,
             status, presentation_line, note_group, sub_note_group, current_noncurrent,
             reviewer.strip(), reason.strip(), mapping_id),
        )
        after = {
            "mapping_status": status,
            "economic_nature_code": economic_nature_code,
            "statement_element": classification.statement_element if classification else None,
            "presentation_line": presentation_line, "note_group": note_group,
            "sub_note_group": sub_note_group, "current_noncurrent": current_noncurrent,
            "reviewer": reviewer.strip(),
        }
        connection.execute(
            """INSERT INTO mapping_audit_events
               (mapping_id, event_type, actor, before_json, after_json, reason)
               VALUES (?, 'CLASSIFICATION_CHANGED', ?, ?, ?, ?)""",
            (mapping_id, reviewer.strip(), json.dumps(before, sort_keys=True),
             json.dumps(after, sort_keys=True), reason.strip()),
        )
