"""Shared report-generation contracts and renderers."""

from .context import ReportRunContext
from .package import ReportPackage, build_report_package
from .renderers import render_excel, render_pdf

__all__ = [
    "ReportRunContext", "ReportPackage", "build_report_package",
    "render_excel", "render_pdf",
]
