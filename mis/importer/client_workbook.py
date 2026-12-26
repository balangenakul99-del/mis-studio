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
MANDATORY_DATA = {"TB_Current", "Cash_Bank"}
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
    """Validate and extract a v1.0 workbook from immutable bytes; never writes to the source."""
    result = ImportResult(
        source_file_name=Path(file_name).name,
        source_file_sha256=sha256(file_bytes).hexdigest(),
    )
    try:
        # Formula text and cached formula results are stored separately in XLSX.
        # Keep the formula view for schema/provenance, and open a second read-only
        # view to obtain Excel's last-calculated values for formula-driven controls.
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
            header_row = next(ws.iter_rows(min_row=4, max_row=4, values_only=True), ())
            actual = list(header_row[:len(expected)])
            if actual != expected:
                result.add("Error", "HEADER_MISMATCH", "Column headings or order do not match the supported v1.0 schema.", name, 4)
            if any(value is not None for value in header_row[len(expected):]):
                result.add("Error", "EXTRA_HEADER", "Unexpected additional column heading found.", name, 4)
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
            for row_num, row_values in enumerate(
                ws.iter_rows(min_row=6, max_col=len(headers), values_only=True), start=6
            ):
                values = list(row_values)
                formula_fields = FORMULA_FIELDS.get(name, set())
                if all(_is_blank(v) or (header in formula_fields and isinstance(v, str) and v.startswith("="))
                       for header, v in zip(headers, values)):
                    continue
                records.append({
                    "source_sheet": name,
                    "source_row": row_num,
                    "values": dict(zip(headers, values)),
                })
            result.schedules[name] = records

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
                # Schedule Total and TB / Source Total may be Excel formulas.
                # openpyxl does not calculate formulas; use the cached numeric
                # result saved by Excel rather than trying to parse '=SUM(...)'.
                for index, header in enumerate(headers):
                    raw = values[index]
                    if header in NUMERIC_FIELDS.get("Control_Totals", set()) and isinstance(raw, str) and raw.startswith("="):
                        cached_value = cached_values[index]
                        if isinstance(cached_value, (int, float)) and not isinstance(cached_value, bool):
                            values[index] = cached_value
                        else:
                            result.add(
                                "Error", "FORMULA_RESULT_UNAVAILABLE",
                                "A formula-driven control total has no cached numeric result. Open and recalculate the workbook in Excel, then save it.",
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

        result.calculated_schedules, calculation_findings = validate_and_calculate(
            result.schedules, result.entity_profile.get("Period end date")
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
