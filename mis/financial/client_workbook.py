"""Adapter from validated client workbooks to financial Trial Balance snapshots."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from mis.financial.tb_normalizer import TrialBalanceSnapshot, normalize_trial_balance


@dataclass(frozen=True)
class ClientWorkbookTBSnapshots:
    current: TrialBalanceSnapshot | None
    comparative: TrialBalanceSnapshot | None


def normalize_client_workbook_trial_balances(import_result: Any) -> ClientWorkbookTBSnapshots:
    """Normalise included TB schedules while preserving importer row provenance.

    This adapter deliberately does not infer a missing comparative schedule,
    currency, framework, mapping, or reporting profile.
    """
    schedules = import_result.schedules
    current_records = schedules.get("TB_Current", [])
    comparative_records = schedules.get("TB_Comparative", [])
    current = normalize_trial_balance(
        current_records,
        schedule_name="TB_Current",
        source_file_sha256=import_result.source_file_sha256,
    ) if current_records else None
    comparative = normalize_trial_balance(
        comparative_records,
        schedule_name="TB_Comparative",
        source_file_sha256=import_result.source_file_sha256,
    ) if comparative_records else None
    return ClientWorkbookTBSnapshots(current=current, comparative=comparative)
