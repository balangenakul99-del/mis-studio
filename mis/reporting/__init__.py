"""Shared report-generation contracts."""

from .context import ReportRunContext
from .package import ReportPackage, build_report_package

__all__ = ["ReportRunContext", "ReportPackage", "build_report_package"]
