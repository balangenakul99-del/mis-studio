"""Immutable metadata identifying one consistent MIS report run.

The context contains identifiers and configuration only. It deliberately does
not hold client schedules or calculated values; those remain in the validated
report snapshot passed to each renderer.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date, datetime
from hashlib import sha256
import json


@dataclass(frozen=True, slots=True)
class ReportRunContext:
    """Identity and provenance for a single multi-format report generation."""

    calculation_version: str
    generated_at: datetime
    entity_name: str | None = None
    period_label: str | None = None
    period_start: date | None = None
    period_end: date | None = None
    currency: str | None = None
    reporting_profile: str | None = None
    mapping_profile_id: str | None = None
    mapping_version: str | None = None
    source_workbook_sha256: str | None = None
    source_snapshot_ids: tuple[str, ...] = ()
    included_schedules: tuple[str, ...] = ()
    report_view: str = "combined"

    def __post_init__(self) -> None:
        if not self.calculation_version.strip():
            raise ValueError("calculation_version must not be blank")
        if self.generated_at.tzinfo is None or self.generated_at.utcoffset() is None:
            raise ValueError("generated_at must be timezone-aware")
        if self.period_start and self.period_end and self.period_start > self.period_end:
            raise ValueError("period_start must not be after period_end")
        if self.report_view not in {"executive", "detailed", "combined"}:
            raise ValueError("report_view must be executive, detailed or combined")
        for field_name in ("source_snapshot_ids", "included_schedules"):
            values = getattr(self, field_name)
            if any(not value.strip() for value in values):
                raise ValueError(f"{field_name} cannot contain blank values")
            if len(values) != len(set(values)):
                raise ValueError(f"{field_name} cannot contain duplicates")
        if self.source_workbook_sha256 and len(self.source_workbook_sha256) != 64:
            raise ValueError("source_workbook_sha256 must be a 64-character SHA-256 hex digest")
        if self.source_workbook_sha256:
            try:
                int(self.source_workbook_sha256, 16)
            except ValueError as exc:
                raise ValueError("source_workbook_sha256 must be hexadecimal") from exc

    def to_dict(self) -> dict[str, object]:
        """Return JSON-safe metadata; dates retain ISO-8601 representation."""
        values = asdict(self)
        for key in ("generated_at", "period_start", "period_end"):
            value = values[key]
            values[key] = value.isoformat() if value is not None else None
        values["source_snapshot_ids"] = list(self.source_snapshot_ids)
        values["included_schedules"] = list(self.included_schedules)
        return values

    @property
    def report_run_id(self) -> str:
        """Stable identifier for this exact context, not a security signature."""
        payload = json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"))
        return sha256(payload.encode("utf-8")).hexdigest()
