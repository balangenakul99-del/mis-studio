"""Source-preserving Trial Balance normalisation and integrity controls.

Blank debit/credit cells are interpreted as zero for arithmetic. Original
source values remain untouched in each NormalizedTBRow for audit traceability.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Mapping, Sequence

from mis.importer.calculations import parse_decimal

TB_SHEETS = frozenset({"TB_Current", "TB_Comparative"})
AMOUNT_FIELDS = (
    "Opening Debit",
    "Opening Credit",
    "Period Debit",
    "Period Credit",
    "Closing Debit",
    "Closing Credit",
)
PERIODS = ("opening", "period", "closing")
DEFAULT_TOLERANCE = Decimal("0.01")


@dataclass(frozen=True)
class TBFinding:
    severity: str
    code: str
    message: str
    sheet: str
    row: int | None = None
    ledger_name: str | None = None


@dataclass(frozen=True)
class PeriodTotals:
    debit: Decimal
    credit: Decimal
    net_debit: Decimal
    row_count: int
    balanced: bool


@dataclass(frozen=True)
class NormalizedTBRow:
    source_sheet: str
    source_row: int
    source_values: Mapping[str, Any]
    ledger_code: str | None
    ledger_name: str
    primary_group: str | None
    mis_group: str | None
    opening_debit: Decimal
    opening_credit: Decimal
    period_debit: Decimal
    period_credit: Decimal
    closing_debit: Decimal
    closing_credit: Decimal
    opening_net: Decimal
    period_net: Decimal
    expected_closing_net: Decimal
    closing_net: Decimal
    rollforward_difference: Decimal


@dataclass(frozen=True)
class TrialBalanceSnapshot:
    schedule_name: str
    rows: tuple[NormalizedTBRow, ...]
    totals: Mapping[str, PeriodTotals]
    findings: tuple[TBFinding, ...]
    status: str
    source_file_sha256: str | None
    input_row_count: int
    excluded_row_count: int

    @property
    def ready(self) -> bool:
        return self.status == "ready"

    @property
    def has_errors(self) -> bool:
        return any(item.severity == "Error" for item in self.findings)


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _blank(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _net(debit: Decimal, credit: Decimal) -> Decimal:
    return debit - credit


def normalize_trial_balance(
    records: Sequence[Mapping[str, Any]],
    *,
    schedule_name: str = "TB_Current",
    source_file_sha256: str | None = None,
    tolerance: Decimal = DEFAULT_TOLERANCE,
) -> TrialBalanceSnapshot:
    """Normalise one imported TB schedule without mutating or balancing source data.

    Missing/blank amount cells contribute Decimal(0), but remain blank in
    source_values. Invalid numeric rows and rows without a ledger name are
    excluded from aggregate totals. Duplicate accounts are never merged.
    """
    if schedule_name not in TB_SHEETS:
        raise ValueError(f"Unsupported Trial Balance schedule: {schedule_name}")
    if tolerance < 0:
        raise ValueError("Tolerance must be non-negative.")

    findings: list[TBFinding] = []
    normalized: list[NormalizedTBRow] = []
    excluded = 0
    seen_codes: dict[str, int] = {}
    seen_names: dict[str, int] = {}

    for record in records:
        sheet = str(record.get("source_sheet") or schedule_name)
        source_row = int(record.get("source_row") or 0)
        raw_values = record.get("values") or {}
        values = dict(raw_values)

        if all(_blank(values.get(field)) for field in (
            "Ledger Code", "Ledger Name", "Primary Group", "MIS Group", *AMOUNT_FIELDS
        )):
            continue

        ledger_name = _text(values.get("Ledger Name"))
        ledger_code = _text(values.get("Ledger Code")) or None
        if not ledger_name:
            findings.append(TBFinding(
                "Error", "TB_LEDGER_NAME_MISSING",
                "A populated Trial Balance row has no Ledger Name; it is excluded from totals.",
                sheet, source_row,
            ))
            excluded += 1
            continue

        invalid_fields: list[str] = []
        amounts: dict[str, Decimal] = {}
        for field in AMOUNT_FIELDS:
            raw = values.get(field)
            if _blank(raw):
                amounts[field] = Decimal("0")
                continue
            try:
                parsed = parse_decimal(raw)
                amounts[field] = parsed if parsed is not None else Decimal("0")
            except ValueError:
                invalid_fields.append(field)

        if invalid_fields:
            findings.append(TBFinding(
                "Error", "TB_AMOUNT_INVALID",
                "Invalid amount(s) in " + ", ".join(invalid_fields) + "; row is excluded from totals.",
                sheet, source_row, ledger_name,
            ))
            excluded += 1
            continue

        negative_fields = [name for name, amount in amounts.items() if amount < 0]
        if negative_fields:
            findings.append(TBFinding(
                "Warning", "TB_NEGATIVE_AMOUNT_REVIEW",
                "Negative debit/credit input requires review: " + ", ".join(negative_fields) + ". Values were retained as supplied.",
                sheet, source_row, ledger_name,
            ))

        code_key = ledger_code.casefold() if ledger_code else None
        name_key = " ".join(ledger_name.split()).casefold()
        if code_key and code_key in seen_codes:
            findings.append(TBFinding(
                "Warning", "TB_DUPLICATE_LEDGER_CODE",
                f"Ledger Code duplicates the account on source row {seen_codes[code_key]}; rows were not merged.",
                sheet, source_row, ledger_name,
            ))
        elif code_key:
            seen_codes[code_key] = source_row
        if name_key in seen_names:
            findings.append(TBFinding(
                "Warning", "TB_DUPLICATE_LEDGER_NAME",
                f"Normalised Ledger Name duplicates the account on source row {seen_names[name_key]}; rows were not merged.",
                sheet, source_row, ledger_name,
            ))
        else:
            seen_names[name_key] = source_row

        opening_net = _net(amounts["Opening Debit"], amounts["Opening Credit"])
        period_net = _net(amounts["Period Debit"], amounts["Period Credit"])
        expected_closing_net = opening_net + period_net
        closing_net = _net(amounts["Closing Debit"], amounts["Closing Credit"])
        rollforward_difference = closing_net - expected_closing_net
        if abs(rollforward_difference) > tolerance:
            findings.append(TBFinding(
                "Warning", "TB_ROW_ROLLFORWARD_MISMATCH",
                f"Closing net differs from opening net plus period net by {rollforward_difference}. No adjustment was made.",
                sheet, source_row, ledger_name,
            ))

        normalized.append(NormalizedTBRow(
            source_sheet=sheet,
            source_row=source_row,
            source_values=values,
            ledger_code=ledger_code,
            ledger_name=ledger_name,
            primary_group=_text(values.get("Primary Group")) or None,
            mis_group=_text(values.get("MIS Group")) or None,
            opening_debit=amounts["Opening Debit"],
            opening_credit=amounts["Opening Credit"],
            period_debit=amounts["Period Debit"],
            period_credit=amounts["Period Credit"],
            closing_debit=amounts["Closing Debit"],
            closing_credit=amounts["Closing Credit"],
            opening_net=opening_net,
            period_net=period_net,
            expected_closing_net=expected_closing_net,
            closing_net=closing_net,
            rollforward_difference=rollforward_difference,
        ))

    if not normalized:
        findings.append(TBFinding(
            "Error", "TB_EMPTY_OR_NO_VALID_ROWS",
            "The Trial Balance contains no valid ledger rows; it cannot be treated as a zero-balance Trial Balance.",
            schedule_name,
        ))

    totals: dict[str, PeriodTotals] = {}
    for period in PERIODS:
        debit = sum((getattr(row, f"{period}_debit") for row in normalized), Decimal("0"))
        credit = sum((getattr(row, f"{period}_credit") for row in normalized), Decimal("0"))
        difference = debit - credit
        balanced = abs(difference) <= tolerance
        totals[period] = PeriodTotals(
            debit=debit,
            credit=credit,
            net_debit=difference,
            row_count=len(normalized),
            balanced=balanced,
        )
        if normalized and not balanced:
            findings.append(TBFinding(
                "Warning", f"TB_{period.upper()}_CONTROL_UNBALANCED",
                f"{period.title()} debit total exceeds credit total by {difference}; no balancing entry was created.",
                schedule_name,
            ))

    if any(item.severity == "Error" for item in findings):
        status = "incomplete"
    elif findings:
        status = "review"
    else:
        status = "ready"

    return TrialBalanceSnapshot(
        schedule_name=schedule_name,
        rows=tuple(normalized),
        totals=totals,
        findings=tuple(findings),
        status=status,
        source_file_sha256=source_file_sha256,
        input_row_count=len(records),
        excluded_row_count=excluded,
    )
