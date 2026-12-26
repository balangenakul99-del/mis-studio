"""Comparative financial statement calculations using one approved mapping set."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from mis.financial.statements import FinancialStatements, StatementLine, build_financial_statements
from mis.financial.tb_normalizer import TrialBalanceSnapshot

ZERO = Decimal("0")


@dataclass(frozen=True)
class ComparativeLine:
    statement: str
    classification_code: str
    presentation_line: str
    note_group: str | None
    sub_note_group: str | None
    current_noncurrent: str | None
    current_amount: Decimal
    comparative_amount: Decimal
    variance: Decimal
    variance_percent: Decimal | None
    current_source_refs: tuple[str, ...] = ()
    comparative_source_refs: tuple[str, ...] = ()


@dataclass(frozen=True)
class ComparativeStatements:
    current: FinancialStatements
    comparative: FinancialStatements
    lines: tuple[ComparativeLine, ...]


def _line_key(line: StatementLine) -> tuple:
    return (
        line.statement, line.classification_code, line.presentation_line,
        line.note_group, line.sub_note_group, line.current_noncurrent,
    )


def build_comparative_statements(
    current_snapshot: TrialBalanceSnapshot,
    comparative_snapshot: TrialBalanceSnapshot,
    approved_mappings,
    *,
    reporting_profile: str,
    profile_confirmed: bool,
) -> ComparativeStatements:
    if comparative_snapshot is None:
        raise ValueError("A comparative Trial Balance is required.")
    if current_snapshot.status != "ready" or comparative_snapshot.status != "ready":
        raise ValueError("Both current and comparative Trial Balances must have Ready status.")
    current = build_financial_statements(
        current_snapshot, approved_mappings,
        reporting_profile=reporting_profile, profile_confirmed=profile_confirmed,
    )
    comparative = build_financial_statements(
        comparative_snapshot, approved_mappings,
        reporting_profile=reporting_profile, profile_confirmed=profile_confirmed,
    )
    current_lines = {
        _line_key(line): line
        for line in (*current.balance_sheet, *current.profit_and_loss)
    }
    prior_lines = {
        _line_key(line): line
        for line in (*comparative.balance_sheet, *comparative.profit_and_loss)
    }
    result = []
    for key in sorted(set(current_lines) | set(prior_lines), key=lambda item: tuple(str(x or "") for x in item)):
        this = current_lines.get(key)
        prior = prior_lines.get(key)
        current_amount = this.amount if this else ZERO
        prior_amount = prior.amount if prior else ZERO
        variance = current_amount - prior_amount
        pct = (variance / abs(prior_amount) * Decimal("100")) if prior_amount else None
        result.append(ComparativeLine(
            key[0], key[1], key[2], key[3], key[4], key[5],
            current_amount, prior_amount, variance, pct,
            this.source_refs if this else (), prior.source_refs if prior else (),
        ))
    return ComparativeStatements(current, comparative, tuple(result))
