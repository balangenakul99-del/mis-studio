"""Format-neutral report package shared by every output renderer."""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from types import MappingProxyType
from typing import Mapping

import pandas as pd

from .context import ReportRunContext


@dataclass(frozen=True, slots=True)
class ReportPackage:
    """A report context and a frozen set of renderer-ready section frames.

    DataFrames are copied on entry and copied again when exposed so that one
    renderer cannot mutate the content seen by another renderer.
    """

    context: ReportRunContext
    _sections: Mapping[str, pd.DataFrame]

    def __post_init__(self) -> None:
        copied: dict[str, pd.DataFrame] = {}
        for name, frame in self._sections.items():
            if not isinstance(name, str) or not name.strip():
                raise ValueError("Report section names must be non-blank strings")
            if not isinstance(frame, pd.DataFrame):
                raise TypeError(f"Report section {name!r} must be a pandas DataFrame")
            copied[name] = frame.copy(deep=True)
        object.__setattr__(self, "_sections", MappingProxyType(copied))

    @property
    def section_names(self) -> tuple[str, ...]:
        return tuple(self._sections)

    def section(self, name: str) -> pd.DataFrame:
        """Return an isolated copy of one named section."""
        try:
            return self._sections[name].copy(deep=True)
        except KeyError as exc:
            raise KeyError(f"Unknown report section: {name}") from exc

    @property
    def visible_section_names(self) -> tuple[str, ...]:
        """Return sections appropriate to the selected report audience."""
        if self.context.report_view == "executive":
            executive_sections = {
                "Summary", "Comparatives", "Ratios", "Commentary",
                "Report Scope & Availability",
            }
            return tuple(name for name in self._sections if name in executive_sections)
        return self.section_names

    def to_frames(self) -> dict[str, pd.DataFrame]:
        """Return isolated frames for a renderer, respecting the report view."""
        return {
            name: self._sections[name].copy(deep=True)
            for name in self.visible_section_names
        }


def report_content_fingerprint(
    frames: Mapping[str, pd.DataFrame],
    *,
    inputs: Mapping[str, object],
) -> str:
    """Fingerprint report inputs and every section value for safe session reuse."""
    digest = sha256()
    digest.update(json.dumps(
        inputs, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str,
    ).encode("utf-8"))
    for name, frame in frames.items():
        if not isinstance(frame, pd.DataFrame):
            raise TypeError(f"Report section {name!r} must be a pandas DataFrame")
        digest.update(name.encode("utf-8"))
        digest.update(json.dumps({
            "columns": [str(column) for column in frame.columns],
            "dtypes": [str(dtype) for dtype in frame.dtypes],
        }, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        digest.update(pd.util.hash_pandas_object(frame, index=True).values.tobytes())
    return digest.hexdigest()


def build_report_package(
    context: ReportRunContext,
    frames: Mapping[str, pd.DataFrame],
) -> ReportPackage:
    """Bind existing, already-calculated report frames to one run context."""
    if not frames:
        raise ValueError("At least one report section is required")
    return ReportPackage(context=context, _sections=frames)
