"""Adapters that render one ReportPackage into the existing Excel/PDF outputs."""
from __future__ import annotations

import json

import pandas as pd

from mis.financial.reporting import export_excel, export_pdf

from .package import ReportPackage
from .office import render_docx, render_pptx


def _renderer_frames(package: ReportPackage) -> dict[str, pd.DataFrame]:
    frames = package.to_frames()
    metadata = package.context.to_dict()
    rows = [{"Field": "Report Run ID", "Value": package.context.report_run_id}]
    rows.extend(
        {"Field": key, "Value": json.dumps(value, ensure_ascii=False, sort_keys=True) if isinstance(value, (list, dict)) else (value if value is not None else "Not supplied")}
        for key, value in metadata.items()
    )
    frames["Report Metadata"] = pd.DataFrame(rows)
    return frames


def render_excel(package: ReportPackage) -> bytes:
    """Render an Excel report from the package's isolated frame snapshot."""
    context = package.context
    return export_excel(
        _renderer_frames(package),
        entity=context.entity_name or "Entity not supplied",
        period=context.period_label or "Reporting period not supplied",
        profile=context.reporting_profile or "Profile not supplied",
    )


def render_word(package: ReportPackage) -> bytes:
    """Render an editable Word report from the shared package."""
    return render_docx(package)


def render_powerpoint(package: ReportPackage) -> bytes:
    """Render an editable PowerPoint deck from the shared package."""
    return render_pptx(package)


def render_pdf(package: ReportPackage) -> bytes:
    """Render a PDF report from the same package snapshot and run identifier."""
    context = package.context
    return export_pdf(
        _renderer_frames(package),
        entity=context.entity_name or "Entity not supplied",
        period=context.period_label or "Reporting period not supplied",
        profile=context.reporting_profile or "Profile not supplied",
    )
