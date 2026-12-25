"""Rule-based financial commentary; observations are not recommendations."""
from __future__ import annotations

from decimal import Decimal

from mis.financial.comparative import ComparativeStatements
from mis.financial.ratios import RatioResult

ZERO = Decimal("0")


def generate_commentary(
    comparative: ComparativeStatements | None,
    ratios: tuple[RatioResult, ...],
) -> tuple[str, ...]:
    observations: list[str] = []
    if comparative is not None and (
        comparative.current.exceptions or comparative.comparative.exceptions
    ):
        observations.append(
            "Comparative movement commentary is withheld because one or both periods contain unmapped or unapproved account exceptions."
        )
    elif comparative is not None:
        for line in comparative.lines:
            if line.comparative_amount == ZERO:
                if line.current_amount != ZERO:
                    split_label = f" ({line.current_noncurrent})" if line.current_noncurrent else ""
                    observations.append(
                        f"{line.presentation_line}{split_label}: current-period balance is {line.current_amount:,.2f}; "
                        "the comparative balance is nil. Check whether this is a new, reclassified or omitted item."
                    )
                continue
            pct = line.variance_percent
            if pct is not None and abs(pct) >= Decimal("10"):
                direction = "increased" if line.variance > ZERO else "decreased"
                split_label = f" ({line.current_noncurrent})" if line.current_noncurrent else ""
                observations.append(
                    f"{line.presentation_line}{split_label}: {direction} by {abs(pct):,.1f}% "
                    f"({line.comparative_amount:,.2f} to {line.current_amount:,.2f}). "
                    "Review the underlying ledger and supporting schedule for the reason."
                )
    for ratio in ratios:
        if ratio.current_value is None:
            continue
        if ratio.comparative_value is None:
            observations.append(
                f"{ratio.label}: {ratio.current_value:,.2f} {ratio.unit}; "
                "no comparable ratio is presented because the required prior-period base is unavailable."
            )
            continue
        change = ratio.current_value - ratio.comparative_value
        threshold = (
            max(Decimal("1"), abs(ratio.comparative_value) * Decimal("0.05"))
            if ratio.unit == "currency" else Decimal("0.05")
        )
        if abs(change) > threshold:
            direction = "increased" if change > ZERO else "decreased"
            observations.append(
                f"{ratio.label}: {direction} from {ratio.comparative_value:,.2f} "
                f"to {ratio.current_value:,.2f} {ratio.unit}. Assess this movement with business context."
            )
    if not observations:
        observations.append(
            "No movements met the current rule-based commentary thresholds. "
            "This does not establish that balances or disclosures are complete or immaterial."
        )
    return tuple(observations)
