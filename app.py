from __future__ import annotations

from io import BytesIO
from decimal import Decimal, InvalidOperation
from pathlib import Path
import re
import tempfile

import pandas as pd
import streamlit as st

from mis.importer.client_workbook import import_client_workbook
from mis.financial.client_workbook import normalize_client_workbook_trial_balances
from mis.financial.streamlit_mapping import render_mapping_review
from tools.generate_client_workbook import generate as generate_client_workbook


st.set_page_config(page_title="MIS Studio", page_icon="📊", layout="wide")

st.title("MIS Studio")
st.caption("Professional management reporting · Client workbook validation and Trial Balance integrity review")
st.info("Phase 4 · Shared report-run engine for draft Excel, PDF, editable Word and PowerPoint outputs. Reports use approved mappings and reviewer evidence; unsupported statutory areas remain clearly unavailable. No mapping is auto-approved and no filing or sign-off conclusion is generated.")

st.header("Client Data Collection Workbook")
st.caption("Validation and preview of MIS_CLIENT_INPUT_V1 workbooks. The uploaded workbook is not modified. Uploaded schedules remain in the active session. Reporting profiles, mapping approvals and mapping audit history are saved in a local Git-ignored SQLite database under data/ on the machine running the app.")

@st.cache_data
def get_base_client_workbook():
    with tempfile.TemporaryDirectory() as temp_dir:
        output_path = Path(temp_dir) / "MIS_Studio_Client_Data_Collection_v1.3.xlsx"
        generate_client_workbook(output_path, mode="universal")
        return output_path.read_bytes()


st.markdown("Download the blank standard workbook, complete the applicable schedules, and upload the filled file below.")
st.download_button(
    "Download base Excel workbook",
    data=get_base_client_workbook(),
    file_name="MIS_Studio_Client_Data_Collection_v1.3.xlsx",
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    key="download_base_client_workbook",
)
client_upload = st.file_uploader(
    "Upload client data collection workbook",
    type=["xlsx", "xlsm"],
    key="client_workbook_upload",
)
if client_upload is not None:
    if client_upload.size > 25 * 1024 * 1024:
        st.error("File exceeds the 25 MB upload limit.")
    elif st.button("Validate and preview client workbook", type="primary", key="validate_client_workbook"):
        st.session_state["mis_client_import_result"] = import_client_workbook(
            client_upload.getvalue(), client_upload.name
        )

client_result = st.session_state.get("mis_client_import_result")
if client_result is not None:
    st.divider()
    st.subheader("Client workbook validation")
    meta_cols = st.columns(4)
    meta_cols[0].metric("Schema", client_result.schema_id or "Unknown")
    meta_cols[1].metric("Template version", client_result.template_version or "Unknown")
    meta_cols[2].metric("Workbook mode", client_result.workbook_mode or "Unknown")
    meta_cols[3].metric("Schedules included", len(client_result.included_sheets))
    if client_result.ready:
        st.success("Structural and typed validation completed without blocking errors. This is not an approval of account mappings or financial information.")
    else:
        st.error("Blocking validation errors found. Correct the workbook and validate it again; this result is not ready for downstream processing.")

    st.caption(f"Source file: {client_result.source_file_name} · SHA-256: {client_result.source_file_sha256}")
    with st.expander("Workbook configuration", expanded=False):
        st.write("**Included sheets**")
        st.write(", ".join(client_result.included_sheets) or "None")
        st.write("**Excluded sheets**")
        st.write(", ".join(client_result.excluded_sheets) or "None")
        if client_result.schedule_applicability:
            st.write("**Statutory applicability**")
            applicability_rows = [
                {"Schedule": name, "Applicable?": value}
                for name, value in sorted(client_result.schedule_applicability.items())
            ]
            st.dataframe(pd.DataFrame(applicability_rows), width="stretch", hide_index=True)

    safe_profile_fields = [
        "Entity name", "Entity type", "Industry", "Accounting framework",
        "Financial year", "Period start date", "Period end date",
        "Comparative period end date", "Currency",
    ]
    profile_rows = [
        {"Field": field, "Response": client_result.entity_profile.get(field)}
        for field in safe_profile_fields
        if client_result.entity_profile.get(field) is not None
    ]
    if profile_rows:
        st.markdown("**Entity profile**")
        st.dataframe(pd.DataFrame(profile_rows), width="stretch", hide_index=True)

    if client_result.schedule_status:
        st.markdown("**Schedule availability**")
        status_rows = [
            {"Schedule": name, "Status": item.get("status", "")}
            for name, item in sorted(client_result.schedule_status.items())
        ]
        st.dataframe(pd.DataFrame(status_rows), width="stretch", hide_index=True)

    count_rows = [
        {"Schedule": name, "Rows extracted": len(records)}
        for name, records in sorted(client_result.schedules.items())
    ]
    if count_rows:
        st.markdown("**Extracted row counts**")
        st.dataframe(pd.DataFrame(count_rows), width="stretch", hide_index=True)

    if client_result.findings:
        st.markdown("**Validation findings**")
        findings_df = pd.DataFrame([
            {
                "Severity": finding.severity,
                "Code": finding.code,
                "Sheet": finding.sheet or "",
                "Excel Row": str(finding.row) if finding.row is not None else "",
                "Message": finding.message,
            }
            for finding in client_result.findings
        ])
        st.dataframe(findings_df, width="stretch", hide_index=True)
    else:
        st.info("No validation findings were generated.")

    if client_result.schedules:
        st.markdown("**Extracted schedule preview**")
        selected_schedule = st.selectbox(
            "Choose a schedule to inspect",
            options=sorted(client_result.schedules),
            key="client_workbook_schedule_preview",
        )
        selected_records = client_result.schedules[selected_schedule]
        calculated_by_row = {
            record["source_row"]: record["values"]
            for record in client_result.calculated_schedules.get(selected_schedule, [])
        }
        preview_rows = [
            {
                "Source Row": record["source_row"],
                **record["values"],
                **calculated_by_row.get(record["source_row"], {}),
            }
            for record in selected_records[:100]
        ]
        st.caption(f"Showing up to 100 of {len(selected_records)} extracted rows. Source row numbers are retained.")
        st.dataframe(pd.DataFrame(preview_rows), width="stretch", hide_index=True)

    if client_result.audit_records:
        with st.expander("Auditor observations and auditee comments", expanded=False):
            for audit_sheet, audit_rows in sorted(client_result.audit_records.items()):
                st.markdown(f"**{audit_sheet}**")
                audit_preview = [
                    {"Source Row": record["source_row"], **record["values"]}
                    for record in audit_rows[:100]
                ]
                st.dataframe(pd.DataFrame(audit_preview), width="stretch", hide_index=True)

    if client_result.calculated_schedules:
        with st.expander("Independently recomputed formula outputs", expanded=False):
            selected_calculation = st.selectbox(
                "Choose a calculated schedule",
                options=sorted(client_result.calculated_schedules),
                key="client_workbook_calculation_preview",
            )
            calculated_rows = [
                {
                    "Source Row": record["source_row"],
                    "Formula Version": record["formula_version"],
                    **record["values"],
                }
                for record in client_result.calculated_schedules[selected_calculation][:100]
            ]
            st.dataframe(pd.DataFrame(calculated_rows), width="stretch", hide_index=True)


    st.divider()
    st.subheader("Financial engine · Trial Balance integrity")
    if not client_result.ready:
        st.error("Financial normalisation is blocked because the client workbook has structural or typed validation errors. Resolve those errors and re-import before continuing.")
    else:
        tb_snapshots = normalize_client_workbook_trial_balances(client_result)
        for snapshot in (tb_snapshots.current, tb_snapshots.comparative):
            if snapshot is None:
                continue
            st.markdown(f"**{snapshot.schedule_name.replace('_', ' ')}**")
            status_col, rows_col, excluded_col = st.columns(3)
            status_col.metric("Normaliser status", snapshot.status.title())
            rows_col.metric("Valid ledger rows", len(snapshot.rows))
            excluded_col.metric("Excluded rows", snapshot.excluded_row_count)
            control_rows = [
                {
                    "Stage": stage.title(),
                    "Debit": str(totals.debit),
                    "Credit": str(totals.credit),
                    "Debit less Credit": str(totals.net_debit),
                    "Balanced within ₹0.01": "Yes" if totals.balanced else "No",
                    "Rows": totals.row_count,
                }
                for stage, totals in snapshot.totals.items()
            ]
            st.dataframe(pd.DataFrame(control_rows), width="stretch", hide_index=True)
            st.caption(f"Source workbook SHA-256: {snapshot.source_file_sha256 or 'Unavailable'} · Source row numbers retained.")
            if snapshot.findings:
                finding_rows = [
                    {
                        "Severity": finding.severity,
                        "Code": finding.code,
                        "Sheet": finding.sheet,
                        "Excel Row": finding.row,
                        "Ledger": finding.ledger_name or "",
                        "Finding": finding.message,
                    }
                    for finding in snapshot.findings
                ]
                st.dataframe(pd.DataFrame(finding_rows), width="stretch", hide_index=True)
            else:
                st.success("No Trial Balance integrity findings were identified.")
            normalized_rows = [
                {
                    "Source Sheet": row.source_sheet,
                    "Source Row": row.source_row,
                    "Ledger Code": row.ledger_code or "",
                    "Ledger Name": row.ledger_name,
                    "Primary Group": row.primary_group or "",
                    "MIS Group": row.mis_group or "",
                    "Opening Debit": str(row.opening_debit),
                    "Opening Credit": str(row.opening_credit),
                    "Period Debit": str(row.period_debit),
                    "Period Credit": str(row.period_credit),
                    "Closing Debit": str(row.closing_debit),
                    "Closing Credit": str(row.closing_credit),
                    "Opening Net": str(row.opening_net),
                    "Period Net": str(row.period_net),
                    "Expected Closing Net": str(row.expected_closing_net),
                    "Actual Closing Net": str(row.closing_net),
                    "Rollforward Difference": str(row.rollforward_difference),
                }
                for row in snapshot.rows
            ]
            st.dataframe(pd.DataFrame(normalized_rows), width="stretch", hide_index=True)
        if tb_snapshots.current is not None and tb_snapshots.current.status == "incomplete":
            st.error("Current-period Trial Balance is incomplete. Downstream mapping and statement generation must remain blocked.")
        elif tb_snapshots.current is not None and tb_snapshots.current.status == "review":
            st.warning("Current-period Trial Balance is available for review only. Resolve or explicitly disposition the findings before downstream approval.")
        elif tb_snapshots.current is not None:
            st.success("Current-period Trial Balance passed the normaliser controls. Account mapping and financial statement approval are still separate steps.")
        if tb_snapshots.comparative is None:
            st.info("No comparative Trial Balance rows were supplied; no comparative snapshot has been inferred.")
        render_mapping_review(
            tb_snapshots.current,
            entity_name=str(client_result.entity_profile.get("Entity name") or ""),
            currency=str(client_result.entity_profile.get("Currency") or "INR"),
            period=str(client_result.entity_profile.get("Financial year") or ""),
            comparative_snapshot=tb_snapshots.comparative,
        )
    st.warning("Uploaded workbook data and extracted schedules are session-scoped. Reporting profiles, mapping decisions and audit history persist in the local Git-ignored data/ SQLite database; switching profiles does not delete them. Restrict access to that folder and use only synthetic data on public/shared hosting. Do not upload confidential client information to an unauthenticated deployment.")

st.divider()
st.header("Trial Balance — standalone MVP")

NUMERIC_FIELDS = [
    "Opening Debit", "Opening Credit", "Period Debit", "Period Credit",
    "Closing Debit", "Closing Credit",
]


def parse_amount(value):
    """Convert common Indian-format amounts to Decimal; blank values become zero."""
    if pd.isna(value) or str(value).strip() == "":
        return Decimal("0")
    raw = str(value).strip().replace("₹", "").replace("INR", "").replace(",", "")
    raw = raw.replace(" ", "")
    negative = raw.startswith("(") and raw.endswith(")")
    if negative:
        raw = raw[1:-1]
    raw = raw.replace("−", "-")
    try:
        amount = Decimal(raw)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid amount: {value}") from exc
    return -abs(amount) if negative else amount


def money_text(value):
    return format(value, "f")


def read_upload(uploaded, sheet_name, header_row):
    # Read from immutable bytes so worksheet inspection does not leave the upload cursor at EOF.
    payload = uploaded.getvalue()
    if uploaded.name.lower().endswith(".csv"):
        return pd.read_csv(BytesIO(payload), header=header_row, dtype=object)
    return pd.read_excel(BytesIO(payload), sheet_name=sheet_name, header=header_row, dtype=object)


def make_excel(normalized, findings, totals):
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        normalized.to_excel(writer, index=False, sheet_name="Normalized TB")
        findings.to_excel(writer, index=False, sheet_name="Validation")
        totals.to_excel(writer, index=False, sheet_name="Control Totals")
    output.seek(0)
    return output.getvalue()


with st.sidebar:
    st.header("Reporting profile")
    company = st.text_input("Company / entity name", placeholder="Enter entity name")
    period = st.text_input("Reporting period", placeholder="e.g. Month ended 31 December 2026")
    currency = st.selectbox("Presentation currency", ["INR", "USD", "EUR", "GBP", "Other"])
    st.caption("Profile details are used for this session only in this MVP.")

uploaded = st.file_uploader("Upload Trial Balance", type=["xlsx", "xlsm", "csv"])

if uploaded:
    if uploaded.size > 25 * 1024 * 1024:
        st.error("File exceeds the 25 MB MVP upload limit.")
        st.stop()

    sheet_name = 0
    if uploaded.name.lower().endswith((".xlsx", ".xlsm")):
        try:
            workbook = pd.ExcelFile(uploaded)
            sheet_name = st.selectbox("Worksheet", workbook.sheet_names)
        except Exception as exc:
            st.error(f"Could not open workbook: {exc}")
            st.stop()

    header_row = st.number_input("Header row (Excel/CSV row number)", min_value=1, value=1, step=1) - 1
    try:
        source = read_upload(uploaded, sheet_name, int(header_row))
    except Exception as exc:
        st.error(f"Could not read the selected worksheet: {exc}")
        st.stop()

    source.columns = [str(c).strip() if not pd.isna(c) else "" for c in source.columns]
    st.subheader("Source preview")
    st.dataframe(source.head(12), width="stretch")

    columns = ["— Not supplied —"] + [c for c in source.columns if c]
    st.subheader("Map source columns")
    st.write("Choose the source column for each field. Account name and closing debit/credit are required for the first release.")

    def mapping_select(label, required=False):
        choice = st.selectbox(label + (" *" if required else ""), columns, key=f"map_{label}")
        return None if choice == "— Not supplied —" else choice

    left, right = st.columns(2)
    with left:
        account_col = mapping_select("Account Name", True)
        code_col = mapping_select("Account Code")
        opening_debit_col = mapping_select("Opening Debit")
        opening_credit_col = mapping_select("Opening Credit")
        period_debit_col = mapping_select("Period Debit")
        period_credit_col = mapping_select("Period Credit")
    with right:
        closing_debit_col = mapping_select("Closing Debit", True)
        closing_credit_col = mapping_select("Closing Credit", True)
        note_group_col = mapping_select("Note Grouping")
        sub_note_group_col = mapping_select("Sub-note Grouping")

    selections = {
        "Account Name": account_col, "Account Code": code_col,
        "Opening Debit": opening_debit_col, "Opening Credit": opening_credit_col,
        "Period Debit": period_debit_col, "Period Credit": period_credit_col,
        "Closing Debit": closing_debit_col, "Closing Credit": closing_credit_col,
        "Note Grouping": note_group_col, "Sub-note Grouping": sub_note_group_col,
    }
    chosen = [v for v in selections.values() if v is not None]
    if len(chosen) != len(set(chosen)):
        st.error("A source column has been assigned to more than one field. Each mapped field must use a distinct column.")
        st.stop()

    if st.button("Normalize and validate", type="primary"):
        if not all([account_col, closing_debit_col, closing_credit_col]):
            st.error("Map Account Name, Closing Debit and Closing Credit before continuing.")
            st.stop()

        normalized = pd.DataFrame()
        normalized["Source Row"] = range(int(header_row) + 2, int(header_row) + 2 + len(source))
        normalized["Account Code"] = source[code_col].fillna("").astype(str).str.strip() if code_col else ""
        normalized["Account Name"] = source[account_col].fillna("").astype(str).str.strip()
        for field, col in [
            ("Opening Debit", opening_debit_col), ("Opening Credit", opening_credit_col),
            ("Period Debit", period_debit_col), ("Period Credit", period_credit_col),
            ("Closing Debit", closing_debit_col), ("Closing Credit", closing_credit_col),
        ]:
            normalized[field] = source[col] if col else ""
        normalized["Note Grouping"] = source[note_group_col].fillna("").astype(str).str.strip() if note_group_col else ""
        normalized["Sub-note Grouping"] = source[sub_note_group_col].fillna("").astype(str).str.strip() if sub_note_group_col else ""

        findings = []
        for idx, row in normalized.iterrows():
            source_row = int(row["Source Row"])
            if not row["Account Name"]:
                findings.append({"Severity":"Error", "Source Row":source_row, "Account": "", "Issue":"Account name is blank."})
            for field in NUMERIC_FIELDS:
                try:
                    normalized.at[idx, field] = money_text(parse_amount(row[field]))
                except ValueError:
                    findings.append({"Severity":"Error", "Source Row":source_row, "Account":row["Account Name"], "Issue":f"{field} is not a valid number: {row[field]}"})
                    normalized.at[idx, field] = "0"

        valid_names = normalized["Account Name"].str.casefold()
        duplicates = valid_names[valid_names.ne("") & valid_names.duplicated(keep=False)]
        for idx in duplicates.index:
            findings.append({"Severity":"Warning", "Source Row":int(normalized.at[idx,"Source Row"]), "Account":normalized.at[idx,"Account Name"], "Issue":"Duplicate account name. Review whether this is intentional; rows have not been merged."})

        for idx, row in normalized.iterrows():
            if not row["Note Grouping"]:
                findings.append({"Severity":"Warning", "Source Row":int(row["Source Row"]), "Account":row["Account Name"], "Issue":"Note Grouping is blank; classification requires review."})

        def total(field):
            return sum((parse_amount(v) for v in normalized[field]), Decimal("0"))

        debit_total = total("Closing Debit")
        credit_total = total("Closing Credit")
        difference = debit_total - credit_total
        totals = pd.DataFrame([
            {"Control":"Closing Debit Total", "Amount":money_text(debit_total)},
            {"Control":"Closing Credit Total", "Amount":money_text(credit_total)},
            {"Control":"Debit less Credit", "Amount":money_text(difference)},
        ])
        if difference != 0:
            findings.append({"Severity":"Error", "Source Row":"—", "Account":"—", "Issue":f"Trial Balance does not balance. Debit less credit = {money_text(difference)}. No automatic adjustment has been made."})

        findings_df = pd.DataFrame(findings, columns=["Severity","Source Row","Account","Issue"])
        st.session_state["mis_normalized"] = normalized
        st.session_state["mis_findings"] = findings_df
        st.session_state["mis_totals"] = totals
        st.session_state["mis_profile"] = {"company":company, "period":period, "currency":currency}

if "mis_normalized" in st.session_state:
    normalized = st.session_state["mis_normalized"]
    findings = st.session_state["mis_findings"]
    totals = st.session_state["mis_totals"]
    st.divider()
    st.subheader("Validation results")
    errors = int((findings["Severity"] == "Error").sum()) if not findings.empty else 0
    warnings = int((findings["Severity"] == "Warning").sum()) if not findings.empty else 0
    a, b, c = st.columns(3)
    a.metric("Rows imported", len(normalized))
    b.metric("Errors", errors)
    c.metric("Warnings", warnings)
    st.dataframe(totals, width="stretch")
    if findings.empty:
        st.success("No validation findings were identified by the current MVP checks. This is not an audit or assurance conclusion.")
    else:
        st.dataframe(findings, width="stretch")
    st.subheader("Normalized Trial Balance")
    st.dataframe(normalized, width="stretch")
    st.download_button("Download normalized CSV", normalized.to_csv(index=False).encode("utf-8-sig"), "mis_normalized_trial_balance.csv", "text/csv")
    st.download_button("Download review workbook", make_excel(normalized, findings, totals), "mis_trial_balance_review.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
else:
    st.markdown("### First workflow")
    st.markdown("1. Upload an Excel or CSV Trial Balance.\n2. Select the worksheet and header row.\n3. Map the source columns, including Note Grouping and Sub-note Grouping where available.\n4. Run validation and download the review workbook.")
    st.caption("Do not upload confidential client data to a public or shared deployment until access controls, storage, retention and hosting arrangements have been reviewed.")
