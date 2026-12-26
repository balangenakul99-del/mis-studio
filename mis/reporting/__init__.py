"""Shared report-generation contracts and renderers."""

from .context import ReportRunContext
from .package import ReportPackage, build_report_package, report_content_fingerprint
from .renderers import render_excel, render_pdf, render_powerpoint, render_word

__all__ = [
    "ReportRunContext", "ReportPackage", "build_report_package",
    "report_content_fingerprint",
    "render_excel", "render_pdf", "render_powerpoint", "render_word",
]
