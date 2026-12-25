"""Transparent, data-availability-aware financial ratio analysis."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Mapping, Any

from mis.financial.statements import FinancialStatements
from mis.mapping.taxonomy import CLASSIFICATION_BY_CODE

ZERO = Decimal("0")
HUNDRED = Decimal("100")


@dataclass(frozen=True)
class RatioResult:
    code: str
    label: str
    current_value: Decimal | None
    comparative_value: Decimal | None
    unit: str
    formula: str
    interpretation: str
    status: str


def _sum_classification(statement: FinancialStatements, mappings: Mapping[str, Mapping[str, Any]], codes: set[str]) -> Decimal:
    return sum(
        (line.amount for line in (*statement.balance_sheet, *statement.profit_and_loss)
         if line.classification_code in codes),
        ZERO,
    )


def _ratio(numerator: Decimal, denominator: Decimal) -> Decimal | None:
    return numerator / denominator if denominator else None


def analyse_ratios(
    current: FinancialStatements,
    comparative: FinancialStatements | None,
    approved_mappings: Mapping[str, Mapping[str, Any]],
) -> tuple[RatioResult, ...]:
    """Compute only ratios supported by classified TB data; never assume missing splits."""
    revenue_codes = {"revenue_from_operations"}
    revenue = _sum_classification(current, approved_mappings, revenue_codes)
    borrowings = _sum_classification(current, approved_mappings, {"borrowings"})
    finance_costs = _sum_classification(current, approved_mappings, {"finance_costs"})
    tax_expense = _sum_classification(current, approved_mappings, {"income_tax_expense"})
    ebit = current.profit_or_loss + finance_costs + tax_expense
    equity = current.total_equity
    current_assets = ZERO
    current_liabilities = ZERO
    noncurrent_assets = ZERO
    noncurrent_liabilities = ZERO
    for key, mapping in approved_mappings.items():
        code = mapping.get("economic_nature_code")
        split = mapping.get("current_noncurrent")
        classification = CLASSIFICATION_BY_CODE.get(str(code))
        if classification is None:
            continue
        amount = None
        # Statement lines already contain sign-normalised amounts; look up matching
        # presentation line and classification to avoid recomputing source signs.
        for line in (*current.balance_sheet, *current.profit_and_loss):
            if line.classification_code == code and line.presentation_line == (mapping.get("presentation_line") or classification.label):
                amount = line.amount
                break
        if amount is None:
            continue
        if split == "Current":
            if classification.statement_element == "ASSET":
                current_assets += amount
            elif classification.statement_element == "LIABILITY":
                current_liabilities += amount
        elif split == "Non-current":
            if classification.statement_element == "ASSET":
                noncurrent_assets += amount
            elif classification.statement_element == "LIABILITY":
                noncurrent_liabilities += amount

    prior_assets = comparative.total_assets if comparative else None
    prior_equity = comparative.total_equity if comparative else None
    prior_borrowings = _sum_classification(comparative, approved_mappings, {"borrowings"}) if comparative else None
    prior_revenue = _sum_classification(comparative, approved_mappings, revenue_codes) if comparative else None
    prior_finance = _sum_classification(comparative, approved_mappings, {"finance_costs"}) if comparative else None
    prior_tax = _sum_classification(comparative, approved_mappings, {"income_tax_expense"}) if comparative else None
    prior_ebit = comparative.profit_or_loss + prior_finance + prior_tax if comparative else None
    prior_current_assets = prior_current_liabilities = ZERO
    if comparative:
        for line in (*comparative.balance_sheet,):
            # current/non-current totals are determined from the same approved mapping
            # and classification. Multiple lines may share a classification, so
            # aggregate the values by presentation line.
            for mapping in approved_mappings.values():
                if mapping.get("economic_nature_code") == line.classification_code and mapping.get("presentation_line") == line.presentation_line:
                    if mapping.get("current_noncurrent") == "Current":
                        if CLASSIFICATION_BY_CODE[line.classification_code].statement_element == "ASSET":
                            prior_current_assets += line.amount
                        elif CLASSIFICATION_BY_CODE[line.classification_code].statement_element == "LIABILITY":
                            prior_current_liabilities += line.amount
                    break

    rows = [
        ("net_profit_margin", "Net profit margin", _ratio(current.profit_or_loss * HUNDRED, revenue),
         _ratio(comparative.profit_or_loss * HUNDRED, prior_revenue) if comparative and prior_revenue is not None else None,
         "%", "Profit after tax ÷ revenue from operations × 100", "Higher margins indicate more profit retained per unit of operating revenue."),
        ("debt_equity", "Debt–equity ratio", _ratio(borrowings, equity),
         _ratio(prior_borrowings, prior_equity) if comparative and prior_equity is not None else None,
         "x", "Classified borrowings ÷ total equity", "Measures classified borrowing relative to equity; excludes trade and other liabilities."),
        ("return_on_assets", "Return on assets", _ratio(current.profit_or_loss * HUNDRED, (current.total_assets + prior_assets) / 2) if prior_assets is not None else None,
         None, "%", "Profit after tax ÷ average total assets × 100", "Requires both current and comparative total assets; average is used."),
        ("asset_turnover", "Asset turnover", _ratio(revenue, (current.total_assets + prior_assets) / 2) if prior_assets is not None else None,
         None, "x", "Revenue from operations ÷ average total assets", "Measures revenue generated per unit of average assets."),
        ("interest_coverage", "Interest coverage", _ratio(ebit, finance_costs),
         _ratio(prior_ebit, prior_finance) if comparative and prior_finance is not None else None,
         "x", "(Profit after tax + finance costs + classified income-tax expense) ÷ finance costs", "Approximation based on mapped P&L classes; verify tax and finance-cost completeness."),
        ("current_ratio", "Current ratio", _ratio(current_assets, current_liabilities),
         _ratio(prior_current_assets, prior_current_liabilities) if comparative else None,
         "x", "Mapped current assets ÷ mapped current liabilities", "Available only when each relevant balance-sheet mapping has a reviewed current/non-current split."),
        ("working_capital", "Net working capital", current_assets - current_liabilities,
         prior_current_assets - prior_current_liabilities if comparative else None,
         "currency", "Mapped current assets − mapped current liabilities", "Requires reviewed current/non-current classification."),
        ("expense_to_revenue", "Total expenses to revenue", _ratio(current.total_expenses * HUNDRED, revenue),
         _ratio(comparative.total_expenses * HUNDRED, prior_revenue) if comparative and prior_revenue is not None else None,
         "%", "Total classified expenses ÷ revenue from operations × 100", "Includes all mapped expense classes; compare only on a consistent basis."),
    ]
    output = []
    for code, label, value, prior, unit, formula, interpretation in rows:
        status = "Available" if value is not None else "Not available — required inputs missing or denominator is zero"
        output.append(RatioResult(code, label, value, prior, unit, formula, interpretation, status))
    return tuple(output)
