"""Excel and PDF export for draft MIS financial reports."""
from __future__ import annotations

from io import BytesIO
from decimal import Decimal
from xml.sax.saxutils import escape

import pandas as pd
from openpyxl.styles import Font, PatternFill, Border, Side, Alignment
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle


def _money(value):
    return float(value) if isinstance(value, Decimal) else value


def _excel_safe_value(value):
    """Keep untrusted text from becoming an executable Excel formula."""
    if isinstance(value, str) and value.startswith("="):
        return "'" + value
    return value


def _line_rows(lines):
    return [
        {
            "Particulars": line.label,
            "Presentation Line": line.presentation_line,
            "Note Group": line.note_group or "",
            "Sub-note Group": line.sub_note_group or "",
            "Current / Non-current": line.current_noncurrent or "",
            "Amount": _money(line.amount),
            "Ledger Count": line.account_count,
            "Source References": ", ".join(line.source_refs),
        }
        for line in lines
    ]


def build_report_frames(
    statements,
    *,
    comparative=None,
    ratios=(),
    commentary=(),
):
    summary = pd.DataFrame([
        {"Metric": "Total assets", "Amount": _money(statements.total_assets)},
        {"Metric": "Total liabilities", "Amount": _money(statements.total_liabilities)},
        {"Metric": "Total equity", "Amount": _money(statements.total_equity)},
        {"Metric": "Total equity including current-period result", "Amount": _money(statements.total_equity + statements.profit_or_loss)},
        {"Metric": "Revenue / total income", "Amount": _money(statements.total_income)},
        {"Metric": "Total expenses", "Amount": _money(statements.total_expenses)},
        {"Metric": "Profit / (loss)", "Amount": _money(statements.profit_or_loss)},
        {"Metric": "Balance Sheet difference", "Amount": _money(statements.balance_sheet_difference)},
        {"Metric": "Draft readiness", "Amount": "Ready for professional review" if statements.final_ready else "Not ready — exceptions / controls open"},
    ])
    balance_sheet = pd.DataFrame(_line_rows(statements.balance_sheet))
    profit_loss = pd.DataFrame(_line_rows(statements.profit_and_loss))
    comparative_frame = pd.DataFrame([
        {
            "Statement": line.statement, "Economic Nature": line.classification_code,
            "Presentation Line": line.presentation_line,
            "Note Group": line.note_group or "", "Sub-note Group": line.sub_note_group or "",
            "Current / Non-current": line.current_noncurrent or "",
            "Current Period": _money(line.current_amount),
            "Previous Period": _money(line.comparative_amount),
            "Variance": _money(line.variance),
            "Variance %": _money(line.variance_percent * Decimal("1")) if line.variance_percent is not None else None,
            "Current Source References": ", ".join(line.current_source_refs),
            "Comparative Source References": ", ".join(line.comparative_source_refs),
        }
        for line in (comparative.lines if comparative else ())
    ])
    ratios_frame = pd.DataFrame([
        {"Ratio / KPI": r.label, "Current": _money(r.current_value),
         "Comparative": _money(r.comparative_value), "Unit": r.unit,
         "Formula": r.formula, "Interpretation": r.interpretation, "Status": r.status}
        for r in ratios
    ])
    exception_rows = [
        {"Period": "Current", "Ledger Code": item.ledger_code or "", "Ledger Name": item.ledger_name,
         "Source Sheet": item.source_sheet, "Source Row": item.source_row,
         "Closing Net": _money(item.closing_net), "Reason": item.reason}
        for item in statements.exceptions
    ]
    if comparative is not None:
        exception_rows.extend(
            {"Period": "Comparative", "Ledger Code": item.ledger_code or "", "Ledger Name": item.ledger_name,
             "Source Sheet": item.source_sheet, "Source Row": item.source_row,
             "Closing Net": _money(item.closing_net), "Reason": item.reason}
            for item in comparative.comparative.exceptions
        )
    exceptions = pd.DataFrame(exception_rows)
    commentary_frame = pd.DataFrame({"Observation": list(commentary)})

    evidence_rows = []
    statement_lines = (*statements.balance_sheet, *statements.profit_and_loss)
    for line in statement_lines:
        evidence_rows.append({
            "Type": "Calculated fact",
            "Observation / Metric": line.presentation_line,
            "Value": _money(line.amount),
            "Formula / Rule": "Sum of closing balances from accounts with explicitly Approved mappings; presentation sign convention applied.",
            "Period": "Current",
            "Source References": ", ".join(line.source_refs),
            "Management Explanation": "",
            "Reviewer Status": "Pending",
            "Reviewer Comments": "",
        })
    if comparative is not None:
        for line in comparative.lines:
            evidence_rows.append({
                "Type": "Calculated fact",
                "Observation / Metric": f"{line.presentation_line} — movement",
                "Value": _money(line.variance),
                "Formula / Rule": "Current-period mapped balance minus comparative-period mapped balance; percentage uses absolute comparative balance as denominator.",
                "Period": "Current vs comparative",
                "Source References": "Current: " + ", ".join(line.current_source_refs) + " | Comparative: " + ", ".join(line.comparative_source_refs),
                "Management Explanation": "",
                "Reviewer Status": "Pending",
                "Reviewer Comments": "",
            })
    ratio_source_statements = {
        "net_profit_margin": {"Statement of Profit and Loss"},
        "debt_equity": {"Balance Sheet"},
        "return_on_assets": {"Balance Sheet", "Statement of Profit and Loss"},
        "asset_turnover": {"Balance Sheet", "Statement of Profit and Loss"},
        "interest_coverage": {"Statement of Profit and Loss"},
        "current_ratio": {"Balance Sheet"},
        "working_capital": {"Balance Sheet"},
        "expense_to_revenue": {"Statement of Profit and Loss"},
    }
    for ratio in ratios:
        refs = sorted({
            ref for line in statement_lines
            if line.statement in ratio_source_statements.get(ratio.code, set())
            for ref in line.source_refs
        })
        if comparative is not None:
            refs.extend(
                ref for line in (*comparative.comparative.balance_sheet, *comparative.comparative.profit_and_loss)
                if line.statement in ratio_source_statements.get(ratio.code, set())
                for ref in line.source_refs
            )
        evidence_rows.append({
            "Type": "Calculated fact",
            "Observation / Metric": ratio.label,
            "Value": _money(ratio.current_value),
            "Formula / Rule": ratio.formula,
            "Period": "Current",
            "Source References": ", ".join(refs) if refs else "Unavailable — required source rows not present",
            "Management Explanation": "",
            "Reviewer Status": "Pending",
            "Reviewer Comments": "",
        })
    for observation in commentary:
        refs = []
        rule = "Rule-based observation; see comparative movement and ratio schedules for calculation detail."
        for line in comparative.lines if comparative else ():
            if line.presentation_line in observation:
                refs.extend("Current " + ref for ref in line.current_source_refs)
                refs.extend("Comparative " + ref for ref in line.comparative_source_refs)
                rule = "Comparative movement rule: new balance when prior is nil, otherwise absolute variance of at least 10%."
        for ratio in ratios:
            if ratio.label in observation:
                refs.extend(
                    ref for line in statement_lines
                    if line.statement in ratio_source_statements.get(ratio.code, set())
                    for ref in line.source_refs
                )
                rule = ratio.formula + " | Commentary threshold: change greater than 5% (or 1 currency unit minimum for currency KPIs)."
        evidence_rows.append({
            "Type": "Rule-based observation",
            "Observation / Metric": str(observation),
            "Value": "",
            "Formula / Rule": rule,
            "Period": "Current / comparative as available",
            "Source References": ", ".join(sorted(set(refs))) or "No specific source rows available",
            "Management Explanation": "",
            "Reviewer Status": "Pending",
            "Reviewer Comments": "",
        })
    evidence_review = pd.DataFrame(evidence_rows)
    report_scope = pd.DataFrame([
        {"Report Area": "Executive dashboard", "Status": "Available", "Basis / Limitation": "Control totals and draft readiness from the approved-mapping financial statement model."},
        {"Report Area": "Financial performance", "Status": "Available", "Basis / Limitation": "Mapped Trial Balance income and expense classifications; no unsupported operational detail."},
        {"Report Area": "Balance Sheet", "Status": "Available", "Basis / Limitation": "Draft statement from explicitly approved account mappings."},
        {"Report Area": "Comparative analysis", "Status": "Available" if comparative is not None else "Unavailable", "Basis / Limitation": "Immediately preceding period only; no comparison is inferred when a Ready comparative snapshot is absent."},
        {"Report Area": "Working capital and liquidity", "Status": "Partial", "Basis / Limitation": "Only supported balance-sheet lines and ratios are included; no separate cash conversion cycle model."},
        {"Report Area": "Debt analysis", "Status": "Partial", "Basis / Limitation": "Mapped borrowing balances and supported ratios only; no debt maturity or covenant schedule."},
        {"Report Area": "Ratios and KPIs", "Status": "Available", "Basis / Limitation": "Only formula-labelled metrics with sufficient source data; unavailable inputs remain unavailable."},
        {"Report Area": "Cash flow", "Status": "Not included", "Basis / Limitation": "No validated cash-flow statement model is available in this reporting flow."},
        {"Report Area": "Segment reporting", "Status": "Not included", "Basis / Limitation": "No approved segment-level source data has been supplied to this model."},
        {"Report Area": "Budgets and forecasts", "Status": "Not included", "Basis / Limitation": "No approved budget or forecast assumptions are available; actuals are not projected."},
        {"Report Area": "Statutory and tax exposure", "Status": "Not included", "Basis / Limitation": "Phase 2 statutory analysis and rule acceptance are not evidenced in this reporting flow; no compliance conclusion is made."},
        {"Report Area": "Red flags and investigation", "Status": "Investigation prompts only", "Basis / Limitation": "Exceptions and rule-based commentary are prompts for review, not fraud, materiality or assurance conclusions."},
        {"Report Area": "Recommendations and outlook", "Status": "Not generated", "Basis / Limitation": "Requires management-approved context, actions and forward-looking assumptions."},
    ])
    return {
        "Summary": summary, "Balance Sheet": balance_sheet,
        "Profit and Loss": profit_loss, "Comparatives": comparative_frame,
        "Ratios": ratios_frame, "Commentary": commentary_frame,
        "Evidence & Review": evidence_review,
        "Exceptions": exceptions, "Report Scope & Availability": report_scope,
    }


def export_excel(frames: dict[str, pd.DataFrame], *, entity: str, period: str, profile: str) -> bytes:
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        for name, frame in frames.items():
            export_frame = frame.copy()
            for column in export_frame.columns:
                export_frame[column] = export_frame[column].map(lambda value: _excel_safe_value(_money(value)))
            (export_frame if not export_frame.empty else pd.DataFrame({"Information": ["No rows available"]})).to_excel(
                writer, sheet_name=name[:31], index=False, startrow=4
            )
        workbook = writer.book
        for ws in workbook.worksheets:
            ws["A1"] = entity or "Entity not supplied"
            ws["A2"] = period or "Reporting period not supplied"
            ws["A3"] = f"{profile} | DRAFT — NOT FOR FILING"
            ws["A1"].font = Font(bold=True, size=14, color="17365D")
            ws["A2"].font = Font(italic=True, color="666666")
            ws["A3"].font = Font(bold=True, color="C00000")
            for cell in ws[5]:
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill("solid", fgColor="1F4E78")
                cell.alignment = Alignment(wrap_text=True, vertical="center")
            ws.freeze_panes = "A6"
            if ws.title == "Evidence & Review" and ws.max_row >= 6:
                status_validation = DataValidation(
                    type="list", formula1='"Pending,In Review,Solved"',
                    allow_blank=False,
                )
                status_validation.error = "Select Pending, In Review or Solved."
                status_validation.errorTitle = "Invalid reviewer status"
                status_validation.prompt = "Update this status after reviewer assessment."
                status_validation.promptTitle = "Reviewer status"
                ws.add_data_validation(status_validation)
                status_validation.add(f"H6:H{ws.max_row}")
            ws.auto_filter.ref = f"A5:{get_column_letter(ws.max_column)}{ws.max_row}"
            for column in ws.columns:
                letter = get_column_letter(column[0].column)
                max_length = max((len(str(cell.value or "")) for cell in column[:80]), default=10)
                ws.column_dimensions[letter].width = min(max(max_length + 2, 12), 48)
            for row in ws.iter_rows(min_row=6):
                for cell in row:
                    if isinstance(cell.value, (int, float)):
                        cell.number_format = '#,##0.00;[Red](#,##0.00);-'
    output.seek(0)
    return output.getvalue()


def _pdf_column_widths(column_count: int) -> list[float]:
    """Fit every PDF table column within the landscape A4 content width."""
    if column_count <= 0:
        return []
    available_width = landscape(A4)[0] - 24 * mm
    return [available_width / column_count] * column_count


def export_pdf(
    frames: dict[str, pd.DataFrame],
    *,
    entity: str,
    period: str,
    profile: str,
) -> bytes:
    output = BytesIO()
    doc = SimpleDocTemplate(
        output, pagesize=landscape(A4), rightMargin=12*mm, leftMargin=12*mm,
        topMargin=14*mm, bottomMargin=14*mm,
        title=f"MIS Draft Report - {entity}",
        author="MIS Studio",
    )
    styles = getSampleStyleSheet()
    title = ParagraphStyle("ReportTitle", parent=styles["Title"], alignment=TA_CENTER, fontSize=17, leading=20)
    subtitle = ParagraphStyle("Subtitle", parent=styles["Normal"], alignment=TA_CENTER, fontSize=9, leading=12)
    section = ParagraphStyle("Section", parent=styles["Heading2"], fontSize=12, leading=14, spaceBefore=8, spaceAfter=5)
    body = ParagraphStyle("SmallBody", parent=styles["BodyText"], fontSize=8, leading=10)
    story = [
        Paragraph("MIS Studio — Draft Financial Report", title),
        Paragraph(f"{escape(entity or 'Entity not supplied')} | {escape(period or 'Reporting period not supplied')}", subtitle),
        Paragraph(f"{escape(profile)} | DRAFT — NOT FOR FILING OR SIGN-OFF", subtitle),
        Spacer(1, 8),
    ]
    for sheet, frame in frames.items():
        story.append(Paragraph(sheet, section))
        if frame.empty:
            story.append(Paragraph("No rows available.", body))
            continue
        data = [[Paragraph(escape(str(col)), body) for col in frame.columns]]
        for row in frame.itertuples(index=False, name=None):
            data.append([
                Paragraph(escape(str(value if value is not None else "")), body)
                for value in row
            ])
        widths = _pdf_column_widths(len(frame.columns))
        table = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
        table.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#1F4E78")),
            ("TEXTCOLOR", (0,0), (-1,0), colors.white),
            ("GRID", (0,0), (-1,-1), 0.25, colors.HexColor("#B7C9D6")),
            ("VALIGN", (0,0), (-1,-1), "TOP"),
            ("FONTSIZE", (0,0), (-1,-1), 7),
            ("LEFTPADDING", (0,0), (-1,-1), 4),
            ("RIGHTPADDING", (0,0), (-1,-1), 4),
        ]))
        story.append(table)
        story.append(Spacer(1, 5))
    doc.build(story)
    output.seek(0)
    return output.getvalue()
