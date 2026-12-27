"""Read-only importer for MIS Studio client data collection workbooks."""
from __future__ import annotations

from dataclasses import dataclass, field
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from typing import Any

from openpyxl import load_workbook
from tools.generate_client_workbook import REGISTERS, SCHEMA_ID, TEMPLATE_VERSION, ALWAYS_INCLUDED
from mis.importer.calculations import FORMULA_FIELDS, NUMERIC_FIELDS, parse_date, validate_and_calculate
from mis.statutory_schedules import STATUTORY_SHEETS, statutory_input_headers, statutory_check_headers, AUDIT_FIELDS

ENTITY_FIELDS = [
    "Entity name", "Entity type", "Industry", "PAN", "GSTIN",
    "CIN / LLPIN / Registration no.", "Accounting framework", "Financial year",
    "Period start date", "Period end date", "Comparative period end date",
    "Currency", "Contact person", "Contact email",
]
FORM_HEADERS = {
    "Entity_Profile": ["Field", "Client Response", "Guidance"],
    "Data_Availability": ["Schedule", "Requirement", "Status (Available / Not applicable / Not available)", "Remarks"],
    "Control_Totals": ["Control / Reconciliation", "Schedule Total", "TB / Source Total", "Difference", "Status / Explanation"],
}
REGISTER_HEADERS = {name: headers for name, _status, headers, _widths, _note in REGISTERS}
REGISTER_NAMES = set(REGISTER_HEADERS)
MANDATORY_DATA = {"TB_Current"}
VALID_STATUSES = {"Available", "Not applicable", "Not available"}
PROFILE_REQUIRED = {"Entity name", "Entity type", "Industry", "Accounting framework", "Financial year", "Period start date", "Period end date"}
DATE_FIELDS = {"Period start date", "Period end date", "Comparative period end date"}


@dataclass
class Finding:
    severity: str
    code: str
    message: str
    sheet: str | None = None
    row: int | None = None


@dataclass
class ImportResult:
    source_file_name: str
    source_file_sha256: str
    schema_id: str | None = None
    template_version: str | None = None
    workbook_mode: str | None = None
    included_sheets: list[str] = field(default_factory=list)
    excluded_sheets: list[str] = field(default_factory=list)
    entity_profile: dict[str, Any] = field(default_factory=dict)
    schedule_status: dict[str, dict[str, Any]] = field(default_factory=dict)
    schedules: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    calculated_schedules: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    findings: list[Finding] = field(default_factory=list)
    audit_records: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    schedule_applicability: dict[str, str] = field(default_factory=dict)

    @property
    def errors(self) -> list[Finding]:
        return [f for f in self.findings if f.severity == "Error"]

    @property
    def warnings(self) -> list[Finding]:
        return [f for f in self.findings if f.severity == "Warning"]

    @property
    def ready(self) -> bool:
        return not self.errors

    def add(self, severity: str, code: str, message: str,
            sheet: str | None = None, row: int | None = None) -> None:
        self.findings.append(Finding(severity, code, message, sheet, row))


def _metadata(ws) -> dict[str, Any]:
    values: dict[str, Any] = {}
    for row in ws.iter_rows(min_row=1, max_col=2, values_only=True):
        if row[0] is not None:
            values[str(row[0]).strip()] = row[1]
    return values


def _split_names(value: Any) -> list[str]:
    if value is None or str(value).strip() == "":
        return []
    return [part.strip() for part in str(value).split(",") if part.strip()]


def _is_blank(value: Any) -> bool:
    return value is None or (isinstance(value, str) and value.strip() == "")


def import_client_workbook(file_bytes: bytes, file_name: str = "client_workbook.xlsx") -> ImportResult:
    """Validate and extract a v1.3 workbook from immutable bytes; never writes to the source."""
    result = ImportResult(
        source_file_name=Path(file_name).name,
        source_file_sha256=sha256(file_bytes).hexdigest(),
    )
    try:
        # XLSX stores formula text separately from the last calculated value.
        # Read both views so formula-driven control totals can be validated numerically.
        wb = load_workbook(BytesIO(file_bytes), read_only=True, data_only=False)
        cached_wb = load_workbook(BytesIO(file_bytes), read_only=True, data_only=True)
    except Exception:
        result.add("Error", "WORKBOOK_UNREADABLE", "The uploaded file is not a readable Excel workbook.")
        return result

    try:
        actual_sheets = set(wb.sheetnames)
        if "_MIS_METADATA" not in actual_sheets:
            result.add("Error", "METADATA_MISSING", "Required workbook metadata sheet is missing.")
            return result

        meta = _metadata(wb["_MIS_METADATA"])
        result.schema_id = str(meta.get("Schema_ID") or "")
        result.template_version = str(meta.get("Template_Version") or "")
        result.workbook_mode = str(meta.get("Workbook_Mode") or "")
        result.included_sheets = _split_names(meta.get("Included_Sheets"))
        result.excluded_sheets = _split_names(meta.get("Excluded_Sheets"))

        if result.schema_id != SCHEMA_ID:
            result.add("Error", "SCHEMA_UNSUPPORTED", "Workbook schema is missing or unsupported.")
        if result.template_version != TEMPLATE_VERSION:
            result.add("Error", "VERSION_UNSUPPORTED", "Workbook template version is missing or unsupported.")
        if result.workbook_mode not in {"universal", "custom"}:
            result.add("Error", "MODE_INVALID", "Workbook mode must be universal or custom.")
        if len(result.included_sheets) != len(set(result.included_sheets)):
            result.add("Error", "METADATA_DUPLICATE_INCLUDED", "Metadata contains duplicate included sheet names.")
        if set(result.included_sheets) & set(result.excluded_sheets):
            result.add("Error", "METADATA_CONTRADICTION", "A sheet is listed as both included and excluded.")

        visible_sheets = actual_sheets - {"_MIS_METADATA"}
        if set(result.included_sheets) != visible_sheets:
            result.add("Error", "METADATA_SHEET_MISMATCH", "Included-sheet metadata does not match the workbook's visible sheets.")
        known_names = REGISTER_NAMES | set(ALWAYS_INCLUDED)
        if (set(result.included_sheets) | set(result.excluded_sheets)) - known_names:
            result.add("Error", "METADATA_UNKNOWN_SHEET", "Metadata contains unrecognised sheet names.")

        for name in ALWAYS_INCLUDED:
            if name not in actual_sheets:
                result.add("Error", "MANDATORY_SHEET_MISSING", "A mandatory workbook sheet is missing.", name)
        if result.errors:
            return result

        for name in result.included_sheets:
            if name == "Instructions":
                continue
            ws = wb[name]
            expected = REGISTER_HEADERS.get(name) or FORM_HEADERS.get(name)
            if expected is None:
                result.add("Error", "SHEET_UNSUPPORTED", "The workbook contains an unsupported included sheet.", name)
                continue
            header_number = 6 if name in STATUTORY_SHEETS else 4
            header_row = next(ws.iter_rows(min_row=header_number, max_row=header_number, values_only=True), ())
            actual = list(header_row[:len(expected)])
            if actual != expected:
                result.add("Error", "HEADER_MISMATCH", "Column headings or order do not match the supported v1.3 schema.", name, header_number)
            if any(value is not None for value in header_row[len(expected):]):
                result.add("Error", "EXTRA_HEADER", "Unexpected additional column heading found.", name, header_number)
        if result.errors:
            return result

        ws = wb["Entity_Profile"]
        for row in ws.iter_rows(min_row=5, max_col=2, values_only=True):
            label, response = row
            if label is not None and str(label).strip() in ENTITY_FIELDS:
                result.entity_profile[str(label).strip()] = response
        populated = {key for key, value in result.entity_profile.items() if not _is_blank(value)}
        for field_name in sorted(PROFILE_REQUIRED - populated):
            result.add("Error", "PROFILE_REQUIRED", "A required entity profile response is missing.", "Entity_Profile")
        for field_name in DATE_FIELDS:
            value = result.entity_profile.get(field_name)
            if not _is_blank(value):
                try:
                    parse_date(value)
                except ValueError:
                    result.add("Error", "PROFILE_DATE_INVALID", "A profile date is not stored as a valid Excel date.", "Entity_Profile")

        ws = wb["Instructions"]
        for row_num, row in enumerate(ws.iter_rows(min_row=8, max_row=20, max_col=3, values_only=True), start=8):
            schedule_name, _schedule_note, applicable = row
            if _is_blank(schedule_name) and _is_blank(applicable):
                continue
            schedule_name = str(schedule_name).strip() if not _is_blank(schedule_name) else ""
            applicable_text = str(applicable).strip() if not _is_blank(applicable) else ""
            if schedule_name not in STATUTORY_SHEETS:
                result.add("Error", "APPLICABILITY_UNKNOWN_SCHEDULE", "Instructions applicability register contains an unknown statutory schedule.", "Instructions", row_num)
                continue
            if schedule_name in result.schedule_applicability:
                result.add("Error", "APPLICABILITY_DUPLICATE", "A statutory schedule has more than one applicability entry.", "Instructions", row_num)
                continue
            if applicable_text not in {"Yes", "No"}:
                result.add("Error", "APPLICABILITY_INVALID", "Statutory applicability must be Yes or No.", "Instructions", row_num)
                continue
            result.schedule_applicability[schedule_name] = applicable_text

        for schedule_name in STATUTORY_SHEETS:
            if schedule_name not in result.schedule_applicability:
                result.add("Error", "APPLICABILITY_MISSING", "A statutory schedule has no Yes/No applicability response.", "Instructions")

        ws = wb["Data_Availability"]
        for row_num, row in enumerate(ws.iter_rows(min_row=5, max_col=4, values_only=True), start=5):
            schedule, _requirement, status, remarks = row
            if all(_is_blank(v) for v in row):
                continue
            if _is_blank(schedule):
                result.add("Error", "AVAILABILITY_NAME_MISSING", "A data-availability row has no schedule name.", "Data_Availability", row_num)
                continue
            schedule = str(schedule).strip()
            if schedule not in REGISTER_NAMES:
                result.add("Error", "AVAILABILITY_UNKNOWN_SCHEDULE", "Data availability references an unknown schedule.", "Data_Availability", row_num)
                continue
            if schedule in result.schedule_status:
                result.add("Error", "AVAILABILITY_DUPLICATE", "A schedule has more than one availability status.", "Data_Availability", row_num)
                continue
            status_text = str(status).strip() if not _is_blank(status) else ""
            if status_text not in VALID_STATUSES:
                result.add("Error", "AVAILABILITY_STATUS_INVALID", "Schedule status must be Available, Not applicable or Not available.", "Data_Availability", row_num)
            result.schedule_status[schedule] = {"status": status_text, "remarks": remarks, "source_row": row_num}

        for schedule in REGISTER_NAMES:
            if schedule not in result.schedule_status:
                result.add("Error", "AVAILABILITY_STATUS_MISSING", "A schedule has no explicit availability status.", "Data_Availability")
        for schedule in MANDATORY_DATA:
            if result.schedule_status.get(schedule, {}).get("status") != "Available":
                result.add("Error", "MANDATORY_SCHEDULE_UNAVAILABLE", "A mandatory schedule must be marked Available.", "Data_Availability")

        for name in result.included_sheets:
            if name not in REGISTER_HEADERS:
                continue
            ws = wb[name]
            headers = REGISTER_HEADERS[name]
            records: list[dict[str, Any]] = []
            audit_rows: list[dict[str, Any]] = []
            is_statutory = name in STATUTORY_SHEETS
            # Ordinary register row 5 is a replaceable example slot. Include it only
            # when the client has replaced the example marker with genuine data.
            first_data_row = 7 if is_statutory else 5
            row_iter = ws.iter_rows(min_row=first_data_row, max_row=306 if is_statutory else None, max_col=len(headers), values_only=True)
            for row_num, row_values in enumerate(row_iter, start=first_data_row):
                values = list(row_values)
                first_value = next((v for v in values if not _is_blank(v)), None)
                if isinstance(first_value, str) and first_value.strip().upper().startswith("EXAMPLE"):
                    continue
                formula_fields = FORMULA_FIELDS.get(name, set())
                if all(_is_blank(v) or (header in formula_fields and isinstance(v, str) and v.startswith("="))
                       for header, v in zip(headers, values)):
                    continue
                if is_statutory:
                    input_names = statutory_input_headers(name)
                    check_names = statutory_check_headers(name)
                    input_values = {key: values[headers.index(key)] for key in input_names}
                    check_values = {key: values[headers.index(key)] for key in check_names}
                    audit_values = {key: values[headers.index(key)] for key in AUDIT_FIELDS}
                    if any(not _is_blank(v) for v in input_values.values()):
                        records.append({"source_sheet": name, "source_row": row_num, "values": input_values, "checks": check_values})
                    if any(not _is_blank(v) for v in audit_values.values()):
                        audit_rows.append({"source_sheet": name, "source_row": row_num, "values": audit_values})
                else:
                    records.append({
                        "source_sheet": name,
                        "source_row": row_num,
                        "values": dict(zip(headers, values)),
                    })
            result.schedules[name] = records
            if audit_rows:
                result.audit_records[name] = audit_rows

        # Control_Totals is a form-style sheet (data begins at row 5), not a register.
        if "Control_Totals" in result.included_sheets:
            ws = wb["Control_Totals"]
            headers = FORM_HEADERS["Control_Totals"]
            records = []
            cached_ws = cached_wb["Control_Totals"]
            for row_num, row_values in enumerate(
                ws.iter_rows(min_row=5, max_col=len(headers), values_only=True), start=5
            ):
                values = list(row_values)
                cached_values = list(next(cached_ws.iter_rows(
                    min_row=row_num, max_row=row_num, max_col=len(headers), values_only=True
                )))
                # Schedule Total and TB / Source Total may be formulas. openpyxl
                # cannot evaluate them, so consume Excel's cached numeric result.
                for index, header in enumerate(headers):
                    raw = values[index]
                    if header in NUMERIC_FIELDS.get("Control_Totals", set()) and isinstance(raw, str) and raw.startswith("="):
                        cached_value = cached_values[index]
                        if isinstance(cached_value, (int, float)) and not isinstance(cached_value, bool):
                            values[index] = cached_value
                        else:
                            result.add(
                                "Warning", "FORMULA_RESULT_UNAVAILABLE",
                                "A formula-driven control total has no cached numeric result. This control cannot be verified during import; recalculate and save the workbook in Excel, or review the control manually.",
                                "Control_Totals", row_num,
                            )
                            values[index] = None
                if all(_is_blank(v) or (header in FORMULA_FIELDS.get("Control_Totals", set())
                                        and isinstance(v, str) and v.startswith("="))
                       for header, v in zip(headers, values)):
                    continue
                records.append({
                    "source_sheet": "Control_Totals",
                    "source_row": row_num,
                    "values": dict(zip(headers, values)),
                })
            result.schedules["Control_Totals"] = records

        for schedule_name, applicable in result.schedule_applicability.items():
            status = result.schedule_status.get(schedule_name, {}).get("status")
            has_rows = bool(result.schedules.get(schedule_name))
            if applicable == "Yes" and schedule_name not in result.included_sheets:
                result.add("Error", "APPLICABLE_SCHEDULE_EXCLUDED", "A statutory schedule marked applicable is excluded from this workbook.", "Instructions")
            elif applicable == "No" and has_rows:
                result.add("Warning", "APPLICABILITY_DATA_CONTRADICTION", "A statutory schedule contains data but is marked not applicable; review the selection.", schedule_name)
            elif applicable == "Yes" and status == "Not applicable":
                result.add("Warning", "APPLICABILITY_STATUS_CONTRADICTION", "The Instructions register says applicable, but Data_Availability says Not applicable.", schedule_name)

        for schedule, item in result.schedule_status.items():
            status = item["status"]
            included = schedule in result.included_sheets
            rows = result.schedules.get(schedule, [])
            if status == "Available" and not included:
                result.add("Error", "AVAILABLE_SCHEDULE_EXCLUDED", "A schedule marked Available is excluded from this workbook.", "Data_Availability", item["source_row"])
            elif status == "Available" and not rows:
                severity = "Error" if schedule in MANDATORY_DATA else "Warning"
                result.add(severity, "AVAILABLE_SCHEDULE_EMPTY", "A schedule marked Available contains no data rows.", schedule)
            elif status in {"Not applicable", "Not available"} and rows:
                result.add("Warning", "SCHEDULE_STATUS_CONTRADICTION", "A schedule contains data but is marked Not applicable or Not available; review the status.", schedule)

        tolerance = 10
        if "Instructions" in actual_sheets:
            raw_tolerance = wb["Instructions"]["C4"].value
            if not _is_blank(raw_tolerance):
                try:
                    from mis.importer.calculations import parse_decimal
                    parsed_tolerance = parse_decimal(raw_tolerance)
                    if parsed_tolerance is not None and parsed_tolerance >= 0:
                        tolerance = parsed_tolerance
                    else:
                        result.add("Warning", "MATCH_TOLERANCE_INVALID", "Matching tolerance must be non-negative; default 10 was used.", "Instructions", 4)
                except ValueError:
                    result.add("Warning", "MATCH_TOLERANCE_INVALID", "Matching tolerance must be non-negative; default 10 was used.", "Instructions", 4)
        for sheet_name, audit_rows in result.audit_records.items():
            for audit_row in audit_rows:
                status_value = audit_row["values"].get("Status")
                if not _is_blank(status_value) and str(status_value).strip() not in {"Pending", "Solved"}:
                    result.add("Error", "AUDIT_STATUS_INVALID", "Audit status must be Pending or Solved.", sheet_name, audit_row["source_row"])
        result.calculated_schedules, calculation_findings = validate_and_calculate(
            result.schedules, result.entity_profile.get("Period end date"), tolerance
        )
        for finding in calculation_findings:
            result.add(finding["severity"], finding["code"], finding["message"], finding["sheet"], finding["row"])

        known_visible = REGISTER_NAMES | set(ALWAYS_INCLUDED)
        for name in sorted(visible_sheets - known_visible):
            result.add("Warning", "UNKNOWN_VISIBLE_SHEET", "An unrecognised visible sheet was not imported.", name)
        return result
    finally:
        wb.close()
        cached_wb.close()
