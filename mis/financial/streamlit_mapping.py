"""Persistent local mapping review, comparative statements and reporting UI."""
from __future__ import annotations

from pathlib import Path
from datetime import datetime, timezone
from hashlib import sha256
import json

import pandas as pd
import streamlit as st

from mis.financial.commentary import generate_commentary
from mis.financial.comparative import build_comparative_statements
from mis.financial.ratios import analyse_ratios
from mis.financial.reporting import build_report_frames
from mis.reporting import (
    ReportRunContext, build_report_package, report_content_fingerprint,
    render_excel, render_pdf, render_powerpoint, render_word,
)
from mis.financial.review_store import (
    REVIEW_FIELDS, default_review_database_path, load_review_decisions,
    make_review_key, save_review_decisions,
)
from mis.financial.schedule_iii import (
    build_face_rows, line_by_code, lines_for_classification,
)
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


def _division(presentation: str) -> str | None:
    if "Division III" in presentation:
        return "III"
    if "Division II" in presentation:
        return "II"
    if "Division I" in presentation:
        return "I"
    return None


def _session_database() -> Path:
    """Return the durable, Git-ignored local mapping database."""
    path = Path(__file__).resolve().parents[2] / "data" / "mapping_workflow.sqlite3"
    initialize_database(path)
    return path


def _clear_session_database() -> None:
    """Clear active selection and session-only reports; preserve durable client mappings."""
    st.session_state.pop("mis_mapping_profile", None)
    st.session_state.pop("mis_mapping_created", None)
    st.session_state.pop("mis_mapping_db", None)
    st.session_state.pop("mis_report_artifacts", None)


def _classification_options() -> list[str]:
    return [""] + [item.code for item in canonical_taxonomy]


def _mapping_line_options(division: str | None, classification_code: str):
    if not division or not classification_code:
        return ()
    return lines_for_classification(division, classification_code)


def render_mapping_review(
    snapshot,
    entity_name: str,
    currency: str,
    period: str,
    comparative_snapshot=None,
) -> None:
    """Render opt-in review backed by durable local SQLite storage."""
    st.divider()
    st.header("Account mapping and financial statement review")
    st.caption(
        "Suggestions are decision support only. Nothing is approved automatically. "
        "Entity profiles, mapping approvals and audit history are retained in a local SQLite database ignored by Git."
    )
    if st.button("Switch reporting profile", key="reset_mapping_session"):
        _clear_session_database()
        st.rerun()

    if snapshot is None:
        st.info("A current-period Trial Balance is required before account mapping.")
        return
    if snapshot.status != "ready":
        st.warning("Mapping and statement preparation are blocked until the current-period Trial Balance normaliser status is Ready.")
        return

    db_path = _session_database()
    if "mis_mapping_profile" not in st.session_state:
        with connect_database(db_path) as con:
            saved_profiles = con.execute(
                """SELECT p.profile_id, p.entity_id, e.legal_name, e.entity_type,
                          p.accounting_framework, p.presentation_profile,
                          p.presentation_currency, p.notes
                   FROM reporting_profiles p JOIN entities e ON e.entity_id=p.entity_id
                   WHERE p.applicability_confirmed=1 ORDER BY e.legal_name, p.profile_id"""
            ).fetchall()
        if saved_profiles:
            st.subheader("Resume an existing reporting profile")
            profile_options = {int(row["profile_id"]): row for row in saved_profiles}
            chosen_profile = st.selectbox(
                "Saved entity / reporting profile", options=list(profile_options),
                format_func=lambda key: (
                    f"{profile_options[key]['legal_name']} · "
                    f"{profile_options[key]['presentation_profile']} · "
                    f"{profile_options[key]['presentation_currency']}"
                ),
                key="mis_saved_reporting_profile",
            )
            if st.button("Load saved profile and mappings", key="load_saved_reporting_profile"):
                row = profile_options[chosen_profile]
                st.session_state["mis_mapping_profile"] = {
                    "entity_id": int(row["entity_id"]), "profile_id": int(row["profile_id"]),
                    "entity": row["legal_name"], "entity_type": row["entity_type"],
                    "framework": row["accounting_framework"],
                    "presentation": row["presentation_profile"],
                    "currency": row["presentation_currency"],
                    "division": _division(row["presentation_profile"]),
                    "first_financial_statements": bool(row["notes"] and "first financial statements" in row["notes"].lower()),
                }
                st.session_state["mis_mapping_created"] = True
                st.rerun()
        st.subheader("1. Confirm the reporting profile")
        with st.form("mis_reporting_profile_form"):
            entity = st.text_input("Legal entity name", value=entity_name or "")
            entity_type = st.selectbox("Entity type", ["Company", "NBFC"])
            framework = st.selectbox("Accounting framework", FRAMEWORKS)
            presentation = st.selectbox("Presentation profile", PRESENTATIONS)
            profile_currency = st.selectbox(
                "Source / presentation currency (no conversion)", ["INR", "USD", "EUR", "GBP", "Other"],
                index=["INR", "USD", "EUR", "GBP", "Other"].index(currency)
                if currency in ["INR", "USD", "EUR", "GBP", "Other"] else 0,
            )
            financial_year_start = st.text_input("Financial year start (YYYY-MM-DD)", placeholder="e.g. 2026-04-01")
            reviewer = st.text_input("Profile confirmed by")
            first_financial_statements = st.checkbox(
                "These are the first financial statements after incorporation (comparative exception).",
                value=False,
                disabled=not bool(_division(presentation)),
            )
            confirmed = st.checkbox(
                "I have verified the entity type, accounting framework and presentation requirements.",
                value=False,
            )
            submitted = st.form_submit_button("Create and save reporting profile")
        if submitted:
            if not entity.strip() or not reviewer.strip():
                st.error("Entity name and reviewer identity are required.")
                return
            if framework.startswith("Other") or presentation.startswith("Other"):
                st.error("Select a defined framework and presentation profile.")
                return
            division = _division(presentation)
            if division == "I" and framework != "Accounting Standards (AS)":
                st.error("Schedule III Division I is for companies applying the Companies (Accounting Standards) Rules, 2006.")
                return
            if division in {"II", "III"} and framework != "Ind AS":
                st.error("Schedule III Division II and III require the Ind AS framework.")
                return
            if division == "III" and entity_type != "NBFC":
                st.error("Schedule III Division III is specifically for an NBFC applying Ind AS.")
                return
            if entity_type == "NBFC" and framework == "Ind AS" and division != "III":
                st.error("An NBFC applying Ind AS should use Schedule III Division III.")
                return
            if not confirmed:
                st.error("Confirm applicability before creating a usable reporting profile.")
                return
            path = _session_database()
            with connect_database(path) as con:
                entity_id = con.execute(
                    "INSERT INTO entities(legal_name, entity_type, industry) VALUES (?, ?, NULL)",
                    (entity.strip(), entity_type),
                ).lastrowid
                profile_id = con.execute(
                    """INSERT INTO reporting_profiles
                       (entity_id, accounting_framework, presentation_profile,
                        presentation_currency, financial_year_start, applicability_confirmed,
                        confirmed_by, confirmed_at, notes)
                       VALUES (?, ?, ?, ?, ?, 1, ?, CURRENT_TIMESTAMP, ?)""",
                    (entity_id, framework, presentation, profile_currency,
                     financial_year_start.strip() or None, reviewer.strip(),
                     f"Reporting period: {period or 'Not supplied'}; first financial statements: {first_financial_statements}"),
                ).lastrowid
            st.session_state["mis_mapping_profile"] = {
                "entity_id": int(entity_id), "profile_id": int(profile_id),
                "entity": entity.strip(), "entity_type": entity_type,
                "framework": framework, "presentation": presentation,
                "currency": profile_currency, "division": division,
                "first_financial_statements": first_financial_statements,
            }
            st.rerun()
        return

    profile = st.session_state["mis_mapping_profile"]
    division = profile["division"]
    st.success(
        f"Confirmed profile: {profile['entity']} · {profile['entity_type']} · "
        f"{profile['framework']} · {profile['presentation']} · {profile['currency']}"
    )
    st.caption("Currency is a display label only. The app does not perform foreign-exchange conversion or automatic Schedule III rounding; source amounts and precision are retained.")
    if not st.session_state.get("mis_mapping_created"):
        st.subheader("2. Generate account mapping candidates")
        st.caption("Deterministic suggestions are prefilled as unapproved candidates. Reviewers can change each account individually; nothing is auto-approved.")
        rows = list(snapshot.rows)
        keys = [
            f"code:{row.ledger_code.strip().casefold()}" if row.ledger_code and row.ledger_code.strip()
            else f"name:{' '.join(row.ledger_name.casefold().split())}"
            for row in rows
        ]
        if len(keys) != len(set(keys)):
            st.error("Duplicate account keys were found in the Trial Balance. Resolve duplicate codes/names before creating mappings; rows are not merged.")
            return
        suggestions = []
        labels = {item.code: item.label for item in canonical_taxonomy}
        for row in rows:
            suggestion = suggest_mapping(
                row.ledger_name, source_group=row.primary_group,
                closing_balance=row.closing_net,
            )
            status = "Blocked" if suggestion.blocked else (
                "Needs Review" if not suggestion.classification_code or suggestion.review_required else "Suggested"
            )
            suggestions.append((row, suggestion, status))
        st.dataframe(pd.DataFrame([
            {
                "Account Code": row.ledger_code or "",
                "Account Name": row.ledger_name,
                "Suggested Economic Nature": labels.get(suggestion.classification_code, "Unclassified"),
                "Confidence": suggestion.confidence,
                "Initial Status": status,
                "Reason": suggestion.rationale,
            }
            for row, suggestion, status in suggestions
        ]), width="stretch", hide_index=True)
        if st.button("Create all unapproved mapping candidates", type="primary", key="create_all_mapping_candidates"):
            path = _session_database()
            for row, suggestion, status in suggestions:
                create_mapping(
                    path, entity_id=profile["entity_id"], profile_id=profile["profile_id"],
                    source_account_name=row.ledger_name, source_account_code=row.ledger_code,
                    source_group=row.primary_group, economic_nature_code=suggestion.classification_code,
                    mapping_status=status, confidence_score=suggestion.confidence,
                    suggestion_method="deterministic_rule" if suggestion.classification_code else "manual",
                    rule_id=suggestion.rule_id, rationale=suggestion.rationale,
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
    st.dataframe(pd.DataFrame([
        {
            "Account Code": item["source_account_code"] or "",
            "Account Name": item["source_account_name"],
            "Economic Nature": labels.get(item["economic_nature_code"], "Unclassified"),
            "Presentation Line": (
                line_by_code(division, item["presentation_line"]).label
                if division and item["presentation_line"] and line_by_code(division, item["presentation_line"])
                else item["presentation_line"] or ""
            ),
            "Current / Non-current": item["current_noncurrent"] or "",
            "Status": item["mapping_status"],
            "Reviewer": item["reviewer"] or "",
        }
        for item in mappings
    ]), width="stretch", hide_index=True)
    pending = [item for item in mappings if item["mapping_status"] in {"Suggested", "Needs Review", "Blocked"}]
    if pending:
        selected_id = st.selectbox(
            "Choose one account to review",
            options=[item["mapping_id"] for item in pending],
            format_func=lambda mapping_id: next(
                f"{item['source_account_name']} · {item['source_account_code'] or 'No code'} · {item['mapping_status']}"
                for item in pending if item["mapping_id"] == mapping_id
            ),
            key="mis_selected_mapping_id",
        )
        item = next(row for row in pending if row["mapping_id"] == selected_id)
        st.markdown(f"**Reviewing: {item['source_account_name']}**")
        current = item["economic_nature_code"] or ""
        options = _classification_options()
        chosen = st.selectbox(
            "Confirm / change economic nature", options,
            index=options.index(current) if current in options else 0,
            format_func=lambda code: "— Unclassified —" if not code else labels[code],
            key=f"mis_edit_class_{item['mapping_id']}",
        )
        line_options = _mapping_line_options(division, chosen)
        if division:
            line_codes = [""] + [line.code for line in line_options]
            line_labels = {line.code: line.label for line in line_options}
            current_line = item["presentation_line"] or ""
            selected_line = st.selectbox(
                "Schedule III face line", line_codes,
                index=line_codes.index(current_line) if current_line in line_codes else 0,
                format_func=lambda code: "— Select after reviewing nature —" if not code else line_labels[code],
                key=f"mis_line_{item['mapping_id']}_{chosen or 'none'}",
            )
            selected_layout_line = line_by_code(division, selected_line) if selected_line else None
            current_noncurrent = selected_layout_line.current_noncurrent if selected_layout_line else None
            if chosen and not line_options:
                st.warning("No standard face-line suggestion exists for this classification in the selected division. Reclassify or handle it outside this standard layout.")
        else:
            selected_line = st.text_input(
                "Management MIS presentation line",
                value=item["presentation_line"] or "",
                key=f"mis_line_{item['mapping_id']}_{chosen or 'none'}",
            )
            current_noncurrent = None
        note_group = st.text_input("Note group", value=item["note_group"] or "", key=f"mis_note_{item['mapping_id']}")
        sub_note = st.text_input("Sub-note group", value=item["sub_note_group"] or "", key=f"mis_subnote_{item['mapping_id']}")
        note = st.text_input("Review note / evidence checked", key=f"mis_review_note_{item['mapping_id']}")
        left, middle, right = st.columns(3)
        if left.button("Save classification and presentation", key=f"mis_save_{item['mapping_id']}"):
            try:
                update_mapping_candidate(
                    db_path, item["mapping_id"], economic_nature_code=chosen or None,
                    presentation_line=selected_line or None,
                    note_group=note_group or None, sub_note_group=sub_note or None,
                    current_noncurrent=current_noncurrent, reviewer=reviewer, reason=note,
                )
                st.success("Classification and presentation change saved to the audit trail.")
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
        if middle.button("Approve mapping", type="primary", key=f"mis_approve_{item['mapping_id']}"):
            try:
                if division and not selected_line:
                    raise ValueError("Select the Schedule III face line before approval.")
                update_mapping_candidate(
                    db_path, item["mapping_id"], economic_nature_code=chosen or None,
                    presentation_line=selected_line or None,
                    note_group=note_group or None, sub_note_group=sub_note or None,
                    current_noncurrent=current_noncurrent, reviewer=reviewer, reason=note,
                )
                approve_mapping(
                    db_path, item["mapping_id"], reviewer=reviewer,
                    approval_note=note,
                )
                st.success("Mapping approved with presentation details.")
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
        if right.button("Reject mapping", key=f"mis_reject_{item['mapping_id']}"):
            try:
                reject_mapping(db_path, item["mapping_id"], reviewer=reviewer, reason=note)
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
    else:
        st.success("All mapping candidates have a final status.")
    approved = sum(1 for item in mappings if item["mapping_status"] == "Approved")
    st.metric("Approved mappings", approved)
    if approved:
        approved_map = approved_mappings_for_statements(db_path, profile["profile_id"])
        statements = build_financial_statements(
            snapshot, approved_map,
            reporting_profile=profile["presentation"], profile_confirmed=True,
        )
        face_warnings = ()
        comparative = None
        if comparative_snapshot is not None:
            if comparative_snapshot.status == "ready":
                try:
                    comparative = build_comparative_statements(
                        snapshot, comparative_snapshot, approved_map,
                        reporting_profile=profile["presentation"], profile_confirmed=True,
                    )
                except ValueError as exc:
                    st.warning(f"Comparative statements could not be prepared: {exc}")
            else:
                st.warning(
                    f"Comparative Trial Balance is {comparative_snapshot.status}; "
                    "comparative statements and related ratios are withheld."
                )
        else:
            st.info("No comparative Trial Balance supplied. Comparative columns and average-balance ratios are unavailable.")

        if division and comparative is None and not profile.get("first_financial_statements"):
            face_warnings = (
                "Schedule III comparative figures are missing. The exception applies only to the first financial statements laid before the company after incorporation; confirm the first-financial-statements status or provide the immediately preceding period.",
            )

        face_rows = []
        if division:
            face_rows, layout_warnings = build_face_rows(statements, division, comparative)
            face_warnings = tuple(face_warnings) + tuple(layout_warnings)
            st.subheader(f"4. Schedule III Division {division} — draft face presentation")
            if face_warnings:
                for warning in face_warnings:
                    st.warning(warning)
            st.dataframe(pd.DataFrame(face_rows), width="stretch", hide_index=True)

        st.subheader("5. Financial statement controls")
        a, b, c, d = st.columns(4)
        a.metric("Total assets", f"{profile['currency']} {statements.total_assets:,.2f}")
        b.metric("Total liabilities", f"{profile['currency']} {statements.total_liabilities:,.2f}")
        c.metric("Total equity", f"{profile['currency']} {statements.total_equity:,.2f}")
        d.metric("Profit / (loss)", f"{profile['currency']} {statements.profit_or_loss:,.2f}")
        st.metric("Balance Sheet difference", f"{profile['currency']} {statements.balance_sheet_difference:,.2f}")
        comparative_complete = comparative is None or not comparative.comparative.exceptions
        if statements.final_ready and not face_warnings and comparative_complete:
            st.success("Draft mapping and statement controls pass. This is not a statutory sign-off.")
        else:
            st.warning("Draft is not ready: resolve unmapped/unapproved exceptions, invalid presentation lines, normaliser findings or balance-sheet differences.")

        tab_bs, tab_pnl, tab_comp, tab_ratios, tab_commentary, tab_exc = st.tabs([
            "Balance Sheet", "Statement of Profit and Loss", "Comparatives",
            "Ratios & KPIs", "Analytical commentary", "Exceptions",
        ])
        with tab_bs:
            st.dataframe(pd.DataFrame([
                {"Classification": line.label, "Presentation line": line.presentation_line,
                 "Note": line.note_group or "", "Sub-note": line.sub_note_group or "",
                 "Current / Non-current": line.current_noncurrent or "",
                 "Amount": str(line.amount), "Accounts": line.account_count}
                for line in statements.balance_sheet
            ]), width="stretch", hide_index=True)
        with tab_pnl:
            st.dataframe(pd.DataFrame([
                {"Classification": line.label, "Presentation line": line.presentation_line,
                 "Note": line.note_group or "", "Sub-note": line.sub_note_group or "",
                 "Amount": str(line.amount), "Accounts": line.account_count}
                for line in statements.profit_and_loss
            ]), width="stretch", hide_index=True)
        with tab_comp:
            if comparative:
                st.dataframe(pd.DataFrame([
                    {"Statement": line.statement, "Particulars": line.presentation_line,
                     "Current / Non-current": line.current_noncurrent or "",
                     "Current": str(line.current_amount), "Previous": str(line.comparative_amount),
                     "Variance": str(line.variance),
                     "Variance %": str(line.variance_percent) if line.variance_percent is not None else "—"}
                    for line in comparative.lines
                ]), width="stretch", hide_index=True)
            else:
                st.info("Comparative output is unavailable until a Ready comparative Trial Balance is supplied.")
        ratios = analyse_ratios(statements, comparative.comparative if comparative else None, approved_map)
        with tab_ratios:
            st.dataframe(pd.DataFrame([
                {"Ratio / KPI": ratio.label,
                 "Current": str(ratio.current_value) if ratio.current_value is not None else "—",
                 "Comparative": str(ratio.comparative_value) if ratio.comparative_value is not None else "—",
                 "Unit": ratio.unit, "Formula": ratio.formula, "Status": ratio.status}
                for ratio in ratios
            ]), width="stretch", hide_index=True)
        commentary = generate_commentary(comparative, ratios)
        with tab_commentary:
            for observation in commentary:
                st.markdown(f"- {observation}")
            st.caption("Rule-based observations only; movements are not automatically labelled favourable or adverse.")
        with tab_exc:
            exception_rows = [
                {"Period": "Current", "Account": item.ledger_name, "Code": item.ledger_code or "",
                 "Source": f"{item.source_sheet}:{item.source_row}",
                 "Closing net": str(item.closing_net), "Reason": item.reason}
                for item in statements.exceptions
            ]
            if comparative is not None:
                exception_rows.extend(
                    {"Period": "Comparative", "Account": item.ledger_name, "Code": item.ledger_code or "",
                     "Source": f"{item.source_sheet}:{item.source_row}",
                     "Closing net": str(item.closing_net), "Reason": item.reason}
                    for item in comparative.comparative.exceptions
                )
            st.dataframe(pd.DataFrame(exception_rows), width="stretch", hide_index=True)

        frames = build_report_frames(
            statements, comparative=comparative, ratios=ratios, commentary=commentary,
        )
        if face_rows:
            frames["Schedule III Face"] = pd.DataFrame(face_rows)
        st.subheader("6. Evidence & Review")
        st.caption("Reviewer decisions are saved in a local SQLite database (ignored by Git). Calculated values, formulas and source references are read-only; only management explanation, reviewer status and reviewer comments are editable.")
        evidence = frames["Evidence & Review"].copy()
        evidence.insert(0, "Review Key", [
            make_review_key(profile["entity"], period, row)
            for row in evidence.to_dict("records")
        ])
        saved = load_review_decisions(
            default_review_database_path(), evidence["Review Key"].tolist(),
        )
        for index, row in evidence.iterrows():
            decision = saved.get(row["Review Key"], {})
            for field in REVIEW_FIELDS:
                evidence.at[index, field] = decision.get(field, row[field])
        edited_evidence = st.data_editor(
            evidence, width="stretch", hide_index=True, num_rows="fixed",
            disabled=[column for column in evidence.columns if column not in REVIEW_FIELDS],
            column_config={"Review Key": None},
            key=f"mis_evidence_review_{profile['entity']}_{period}",
        )
        if st.button("Save reviewer decisions", type="primary", key="save_mis_reviewer_decisions"):
            saved_count = save_review_decisions(
                default_review_database_path(),
                entity=profile["entity"], period=period,
                rows=edited_evidence.to_dict("records"),
            )
            st.success(f"Saved {saved_count} reviewer decision(s) locally.")
        frames["Evidence & Review"] = edited_evidence.drop(columns=["Review Key"])
        st.subheader("7. Download draft reports")
        st.caption("Generate all four formats together from one captured report snapshot. Downloads reuse that exact run until source data, mappings, reviewer decisions or the selected view changes.")
        report_view_options = {
            "Combined — all sections": "combined",
            "Executive / board": "executive",
            "Detailed finance team": "detailed",
        }
        selected_report_view = st.selectbox(
            "Report audience and detail",
            options=list(report_view_options),
            index=0,
            key="mis_report_audience_view",
        )
        report_view = report_view_options[selected_report_view]
        source_snapshots = tuple(
            item for item in (snapshot, comparative_snapshot) if item is not None
        )
        source_snapshot_ids = tuple(
            f"{item.schedule_name}:{item.source_file_sha256 or 'hash-unavailable'}"
            for item in source_snapshots
        )
        mapping_fingerprint = sha256(
            json.dumps(approved_map, sort_keys=True, default=str).encode("utf-8")
        ).hexdigest()
        report_inputs = {
            "calculation_version": "financial-mis-engine-v1",
            "entity_name": profile["entity"],
            "period_label": period or None,
            "currency": profile["currency"],
            "reporting_profile": profile["presentation"],
            "mapping_profile_id": str(profile["profile_id"]),
            "mapping_version": mapping_fingerprint,
            "source_workbook_sha256": snapshot.source_file_sha256,
            "source_snapshot_ids": source_snapshot_ids,
            "included_schedules": tuple(item.schedule_name for item in source_snapshots),
            "report_view": report_view,
        }
        report_cache_key = report_content_fingerprint(frames, inputs=report_inputs)

        if st.button(
            "Generate / refresh all four draft reports",
            type="primary",
            key="generate_mis_report_package",
        ):
            report_context = ReportRunContext(
                calculation_version="financial-mis-engine-v1",
                generated_at=datetime.now(timezone.utc),
                entity_name=profile["entity"],
                period_label=period or None,
                currency=profile["currency"],
                reporting_profile=profile["presentation"],
                mapping_profile_id=str(profile["profile_id"]),
                mapping_version=mapping_fingerprint,
                source_workbook_sha256=snapshot.source_file_sha256,
                source_snapshot_ids=source_snapshot_ids,
                included_schedules=tuple(item.schedule_name for item in source_snapshots),
                report_view=report_view,
            )
            report_package = build_report_package(report_context, frames)
            st.session_state["mis_report_artifacts"] = {
                "cache_key": report_cache_key,
                "run_id": report_context.report_run_id,
                "generated_at": report_context.generated_at.isoformat(),
                "report_view": report_view,
                "excel": render_excel(report_package),
                "pdf": render_pdf(report_package),
                "word": render_word(report_package),
                "powerpoint": render_powerpoint(report_package),
            }

        report_artifacts = st.session_state.get("mis_report_artifacts")
        if report_artifacts and report_artifacts.get("cache_key") != report_cache_key:
            st.session_state.pop("mis_report_artifacts", None)
            report_artifacts = None
        if report_artifacts:
            st.caption(
                f"Generated: {report_artifacts['generated_at']} · "
                f"Report Run ID: {report_artifacts['run_id']}"
            )
            st.download_button(
                "Download MIS report — Excel",
                data=report_artifacts["excel"],
                file_name=f"MIS_Studio_Draft_Report_{report_view}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
            st.download_button(
                "Download MIS report — PDF",
                data=report_artifacts["pdf"],
                file_name=f"MIS_Studio_Draft_Report_{report_view}.pdf",
                mime="application/pdf",
            )
            st.download_button(
                "Download management report — Word",
                data=report_artifacts["word"],
                file_name=f"MIS_Studio_Draft_Report_{report_view}.docx",
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
            st.download_button(
                "Download executive presentation — PowerPoint",
                data=report_artifacts["powerpoint"],
                file_name=f"MIS_Studio_Draft_Report_{report_view}.pptx",
                mime="application/vnd.openxmlformats-officedocument.presentationml.presentation",
            )
        else:
            st.info("Generate the four reports to capture a shared, consistent report run. Any change to the source, mappings, reviewer decisions or report view requires a fresh run.")
