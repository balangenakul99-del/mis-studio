"""Session-scoped Streamlit interface for governed account mapping and draft statements."""
from __future__ import annotations

from decimal import Decimal
from pathlib import Path
import tempfile

import pandas as pd
import streamlit as st

from mis.financial.statements import build_financial_statements
from mis.mapping.database import connect_database, initialize_database
from mis.mapping.suggestions import suggest_mapping
from mis.mapping.taxonomy import canonical_taxonomy
from mis.mapping.workflow import (
    approve_mapping, approved_mappings_for_statements, create_mapping,
    list_mappings, reject_mapping, update_mapping_candidate,
)


FRAMEWORKS = ["Ind AS", "Accounting Standards (AS)", "Other / to be confirmed"]
PRESENTATIONS = [
    "Schedule III — Division I",
    "Schedule III — Division II",
    "Schedule III — Division III",
    "Management MIS — not a statutory format",
    "Other / to be confirmed",
]


def _session_database() -> Path:
    if "mis_mapping_tempdir" not in st.session_state:
        temp_dir = tempfile.TemporaryDirectory(prefix="mis-studio-session-")
        st.session_state["mis_mapping_tempdir"] = temp_dir
        st.session_state["mis_mapping_db"] = str(Path(temp_dir.name) / "mapping.db")
        initialize_database(st.session_state["mis_mapping_db"])
    return Path(st.session_state["mis_mapping_db"])


def _clear_session_database() -> None:
    temp_dir = st.session_state.pop("mis_mapping_tempdir", None)
    st.session_state.pop("mis_mapping_db", None)
    st.session_state.pop("mis_mapping_profile", None)
    st.session_state.pop("mis_mapping_created", None)
    if temp_dir is not None:
        temp_dir.cleanup()


def _classification_options() -> list[str]:
    return [""] + [item.code for item in canonical_taxonomy]


def render_mapping_review(snapshot, entity_name: str, currency: str, period: str) -> None:
    """Render the opt-in mapping workflow; no database is created until user starts it."""
    st.divider()
    st.header("Account mapping and financial statement review")
    st.caption(
        "Suggestions are decision support only. Nothing is approved automatically. "
        "The mapping database is held in a temporary session folder; use Reset to delete it."
    )
    if st.button("Reset and delete session mapping data", key="reset_mapping_session"):
        _clear_session_database()
        st.rerun()

    if snapshot is None:
        st.info("A current-period Trial Balance is required before account mapping.")
        return
    if snapshot.status != "ready":
        st.warning("Mapping and statement preparation are blocked until the current-period Trial Balance normaliser status is Ready.")
        return

    db_path = Path(st.session_state["mis_mapping_db"]) if "mis_mapping_db" in st.session_state else None
    if db_path is None or "mis_mapping_profile" not in st.session_state:
        st.subheader("1. Confirm the reporting profile")
        with st.form("mis_reporting_profile_form"):
            entity = st.text_input("Legal entity name", value=entity_name or "")
            framework = st.selectbox("Accounting framework", FRAMEWORKS)
            presentation = st.selectbox("Presentation profile", PRESENTATIONS)
            profile_currency = st.selectbox(
                "Presentation currency", ["INR", "USD", "EUR", "GBP", "Other"],
                index=["INR", "USD", "EUR", "GBP", "Other"].index(currency)
                if currency in ["INR", "USD", "EUR", "GBP", "Other"] else 0,
            )
            financial_year_start = st.text_input("Financial year start (YYYY-MM-DD)", placeholder="e.g. 2026-04-01")
            reviewer = st.text_input("Profile confirmed by")
            confirmed = st.checkbox(
                "I have verified the entity's applicable accounting framework and presentation requirements.",
                value=False,
            )
            submitted = st.form_submit_button("Create session reporting profile")
        if submitted:
            if not entity.strip() or not reviewer.strip():
                st.error("Entity name and reviewer identity are required.")
                return
            if framework.startswith("Other") or presentation.startswith("Other"):
                st.error("Select a defined framework and presentation profile. Do not use an unconfirmed profile for statements.")
                return
            if not confirmed:
                st.error("Confirm applicability before creating a usable reporting profile.")
                return
            path = _session_database()
            with connect_database(path) as con:
                entity_id = con.execute(
                    "INSERT INTO entities(legal_name, entity_type, industry) VALUES (?, 'Company', NULL)",
                    (entity.strip(),),
                ).lastrowid
                profile_id = con.execute(
                    """INSERT INTO reporting_profiles
                       (entity_id, accounting_framework, presentation_profile,
                        presentation_currency, financial_year_start, applicability_confirmed,
                        confirmed_by, confirmed_at, notes)
                       VALUES (?, ?, ?, ?, ?, 1, ?, CURRENT_TIMESTAMP, ?)""",
                    (entity_id, framework, presentation, profile_currency,
                     financial_year_start.strip() or None, reviewer.strip(),
                     f"Reporting period: {period or 'Not supplied'}"),
                ).lastrowid
            st.session_state["mis_mapping_profile"] = {
                "entity_id": int(entity_id), "profile_id": int(profile_id),
                "entity": entity.strip(), "framework": framework,
                "presentation": presentation, "currency": profile_currency,
            }
            st.rerun()
        return

    profile = st.session_state["mis_mapping_profile"]
    st.success(
        f"Confirmed profile: {profile['entity']} · {profile['framework']} · "
        f"{profile['presentation']} · {profile['currency']}"
    )
    if not st.session_state.get("mis_mapping_created"):
        st.subheader("2. Generate account mapping candidates")
        st.caption("Each row is prefilled only where a deterministic rule finds a plausible match. Review every selection before creating candidates.")
        rows = list(snapshot.rows)
        keys = [
            f"code:{row.ledger_code.strip().casefold()}" if row.ledger_code and row.ledger_code.strip()
            else f"name:{' '.join(row.ledger_name.casefold().split())}"
            for row in rows
        ]
        if len(keys) != len(set(keys)):
            st.error("Duplicate account keys were found in the Trial Balance. Resolve duplicate codes/names before creating mappings; the system will not silently merge them.")
            return
        with st.form("mis_create_mapping_candidates"):
            selections = []
            for index, row in enumerate(rows):
                suggestion = suggest_mapping(
                    row.ledger_name, source_group=row.primary_group,
                    closing_balance=row.closing_net,
                )
                label_by_code = {item.code: item.label for item in canonical_taxonomy}
                options = _classification_options()
                default = suggestion.classification_code if suggestion.classification_code in options else ""
                st.markdown(f"**{row.ledger_name}**")
                st.caption(
                    f"Code: {row.ledger_code or '—'} · Group: {row.primary_group or '—'} · "
                    f"Closing net: {row.closing_net} · Suggestion: {suggestion.rationale}"
                )
                selected = st.selectbox(
                    "Economic nature",
                    options,
                    index=options.index(default),
                    format_func=lambda code, labels=label_by_code: "— Needs manual classification —" if not code else labels[code],
                    key=f"mis_candidate_class_{index}",
                )
                selections.append((row, suggestion, selected))
            create = st.form_submit_button("Create mapping candidates for all accounts")
        if create:
            path = _session_database()
            for row, suggestion, selected in selections:
                status = "Blocked" if suggestion.blocked else (
                    "Needs Review" if not selected or suggestion.review_required else "Suggested"
                )
                create_mapping(
                    path, entity_id=profile["entity_id"], profile_id=profile["profile_id"],
                    source_account_name=row.ledger_name,
                    source_account_code=row.ledger_code,
                    source_group=row.primary_group,
                    economic_nature_code=selected or None,
                    mapping_status=status,
                    confidence_score=suggestion.confidence,
                    suggestion_method="deterministic_rule" if suggestion.classification_code else "manual",
                    rule_id=suggestion.rule_id,
                    rationale=suggestion.rationale,
                )
            st.session_state["mis_mapping_created"] = True
            st.rerun()
        return

    st.subheader("3. Review, classify and approve")
    mappings = list_mappings(db_path, profile["profile_id"])
    if not mappings:
        st.info("No mapping candidates exist.")
        return
    reviewer = st.text_input("Reviewer identity", key="mis_mapping_reviewer")
    labels = {item.code: item.label for item in canonical_taxonomy}
    for item in mappings:
        with st.container(border=True):
            st.markdown(f"**{item['source_account_name']}** · {item['source_account_code'] or 'No code'}")
            st.caption(
                f"Status: {item['mapping_status']} · Suggested classification: "
                f"{labels.get(item['economic_nature_code'], 'Unclassified')} · "
                f"Rule: {item['rule_id'] or 'Manual'}"
            )
            if item["mapping_status"] in {"Suggested", "Needs Review"}:
                current = item["economic_nature_code"] or ""
                options = _classification_options()
                chosen = st.selectbox(
                    "Confirm / change classification", options,
                    index=options.index(current) if current in options else 0,
                    format_func=lambda code, names=labels: "— Unclassified —" if not code else names[code],
                    key=f"mis_edit_class_{item['mapping_id']}",
                )
                note = st.text_input(
                    "Review note / evidence checked",
                    key=f"mis_review_note_{item['mapping_id']}",
                )
                left, right = st.columns(2)
                if left.button("Save classification", key=f"mis_save_{item['mapping_id']}"):
                    try:
                        update_mapping_candidate(
                            db_path, item["mapping_id"], economic_nature_code=chosen or None,
                            reviewer=reviewer, reason=note,
                        )
                        st.success("Classification change saved to the audit trail.")
                        st.rerun()
                    except ValueError as exc:
                        st.error(str(exc))
                if right.button("Approve mapping", type="primary", key=f"mis_approve_{item['mapping_id']}"):
                    try:
                        approve_mapping(
                            db_path, item["mapping_id"], reviewer=reviewer,
                            approval_note=note,
                        )
                        st.success("Mapping approved.")
                        st.rerun()
                    except ValueError as exc:
                        st.error(str(exc))
                if st.button("Reject mapping", key=f"mis_reject_{item['mapping_id']}"):
                    try:
                        reject_mapping(db_path, item["mapping_id"], reviewer=reviewer, reason=note)
                        st.rerun()
                    except ValueError as exc:
                        st.error(str(exc))
            else:
                st.caption(f"Reviewer: {item['reviewer'] or '—'} · Note: {item['approval_note'] or '—'}")

    approved = sum(1 for item in mappings if item["mapping_status"] == "Approved")
    st.metric("Approved mappings", approved)
    if approved:
        approved_map = approved_mappings_for_statements(db_path, profile["profile_id"])
        statements = build_financial_statements(
            snapshot, approved_map,
            reporting_profile=profile["presentation"], profile_confirmed=True,
        )
        st.subheader("4. Draft financial statement preview")
        st.caption("Draft output only. Statutory line-item and note requirements still require profile-specific validation.")
        a, b, c, d = st.columns(4)
        a.metric("Total assets", f"{profile['currency']} {statements.total_assets:,.2f}")
        b.metric("Total liabilities", f"{profile['currency']} {statements.total_liabilities:,.2f}")
        c.metric("Total equity", f"{profile['currency']} {statements.total_equity:,.2f}")
        d.metric("Profit / (loss)", f"{profile['currency']} {statements.profit_or_loss:,.2f}")
        st.metric("Balance Sheet difference", f"{profile['currency']} {statements.balance_sheet_difference:,.2f}")
        if statements.final_ready:
            st.success("Draft mapping and normaliser controls pass. This is not a statutory sign-off.")
        else:
            st.warning("Draft is not ready: resolve unmapped/unapproved exceptions, normaliser findings or balance-sheet differences.")
        bs_rows = [
            {"Classification": line.label, "Presentation line": line.presentation_line or line.label,
             "Note": line.note_group or "", "Sub-note": line.sub_note_group or "",
             "Amount": str(line.amount), "Accounts": line.account_count}
            for line in statements.balance_sheet
        ]
        pnl_rows = [
            {"Classification": line.label, "Presentation line": line.presentation_line or line.label,
             "Note": line.note_group or "", "Sub-note": line.sub_note_group or "",
             "Amount": str(line.amount), "Accounts": line.account_count}
            for line in statements.profit_and_loss
        ]
        tab_bs, tab_pnl, tab_exc = st.tabs(["Balance Sheet", "Statement of Profit and Loss", "Exceptions"])
        with tab_bs:
            st.dataframe(pd.DataFrame(bs_rows), width="stretch", hide_index=True)
        with tab_pnl:
            st.dataframe(pd.DataFrame(pnl_rows), width="stretch", hide_index=True)
        with tab_exc:
            exception_rows = [
                {"Account": item.ledger_name, "Code": item.ledger_code or "",
                 "Source": f"{item.source_sheet}:{item.source_row}",
                 "Closing net": str(item.closing_net), "Reason": item.reason}
                for item in statements.exceptions
            ]
            st.dataframe(pd.DataFrame(exception_rows), width="stretch", hide_index=True)
