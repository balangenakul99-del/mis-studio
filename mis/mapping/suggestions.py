"""Deterministic, explainable account classification suggestions."""
from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from .taxonomy import CLASSIFICATION_BY_CODE

@dataclass(frozen=True)
class MappingSuggestion:
    classification_code: str | None
    confidence: float
    confidence_band: str
    rule_id: str
    rationale: str
    mapping_status: str
    review_required: bool
    blocked: bool = False


def normalize_account_name(value: str | None) -> str:
    """Normalize text for matching without changing the preserved source value."""
    value = (value or "").casefold().replace("&", " and ")
    return re.sub(r"[^a-z0-9]+", " ", value).strip()


# Exact names are deliberately conservative; phrases below handle common variants.
_EXACT_RULES = {
    "cash": "cash_and_bank", "cash in hand": "cash_and_bank",
    "bank": "cash_and_bank", "bank balance": "cash_and_bank",
    "trade receivables": "trade_receivables", "sundry debtors": "trade_receivables",
    "accounts receivable": "trade_receivables",
    "inventory": "inventory", "closing stock": "inventory", "stock in trade": "inventory",
    "property plant and equipment": "property_plant_equipment",
    "fixed assets": "property_plant_equipment",
    "intangible assets": "intangible_assets",
    "investments": "investments", "accumulated depreciation": "accumulated_depreciation",
    "trade payables": "trade_payables", "sundry creditors": "trade_payables",
    "accounts payable": "trade_payables",
    "borrowings": "borrowings", "bank loan": "borrowings", "term loan": "borrowings",
    "statutory dues": "statutory_dues", "gst payable": "statutory_dues",
    "pf payable": "statutory_dues", "esi payable": "statutory_dues",
    "provisions": "provisions", "share capital": "share_capital",
    "capital": "share_capital", "reserves and surplus": "reserves_and_surplus",
    "retained earnings": "reserves_and_surplus", "sales": "revenue_from_operations",
    "sales account": "revenue_from_operations", "service income": "revenue_from_operations",
    "other income": "other_income", "interest received": "other_income",
    "sales returns": "sales_returns", "purchase": "cost_of_materials",
    "purchases": "cost_of_materials", "cost of materials": "cost_of_materials",
    "salaries": "employee_benefits", "salary": "employee_benefits",
    "wages": "employee_benefits", "employee benefits": "employee_benefits",
    "interest paid": "finance_costs", "finance costs": "finance_costs",
    "depreciation": "depreciation_amortisation",
    "amortisation": "depreciation_amortisation", "other expenses": "other_expenses",
}

# Phrase rules are ordered from specific to broad. A rule must match a whole phrase.
_PHRASE_RULES = (
    ("accumulated depreciation", "accumulated_depreciation", "phrase.accumulated_depreciation"),
    ("trade receivable", "trade_receivables", "phrase.trade_receivables"),
    ("sundry debtor", "trade_receivables", "phrase.sundry_debtors"),
    ("accounts receivable", "trade_receivables", "phrase.accounts_receivable"),
    ("trade payable", "trade_payables", "phrase.trade_payables"),
    ("sundry creditor", "trade_payables", "phrase.sundry_creditors"),
    ("accounts payable", "trade_payables", "phrase.accounts_payable"),
    ("plant and machinery", "property_plant_equipment", "phrase.plant_machinery"),
    ("furniture and fixture", "property_plant_equipment", "phrase.furniture_fixtures"),
    ("motor vehicle", "property_plant_equipment", "phrase.motor_vehicles"),
    ("building", "property_plant_equipment", "phrase.buildings"),
    ("gst input", "other_assets", "phrase.gst_input_review"),
    ("input tax credit", "other_assets", "phrase.input_tax_credit_review"),
    ("loan taken", "borrowings", "phrase.loan_taken"),
    ("bank borrowing", "borrowings", "phrase.bank_borrowing"),
    ("statutory dues", "statutory_dues", "phrase.statutory_dues"),
    ("provident fund payable", "statutory_dues", "phrase.pf_payable"),
    ("employee state insurance payable", "statutory_dues", "phrase.esi_payable"),
    ("share capital", "share_capital", "phrase.share_capital"),
    ("retained earning", "reserves_and_surplus", "phrase.retained_earnings"),
    ("sales revenue", "revenue_from_operations", "phrase.sales_revenue"),
    ("service revenue", "revenue_from_operations", "phrase.service_revenue"),
    ("interest income", "other_income", "phrase.interest_income"),
    ("dividend income", "other_income", "phrase.dividend_income"),
    ("purchase of", "cost_of_materials", "phrase.purchases"),
    ("raw material", "cost_of_materials", "phrase.raw_materials"),
    ("employee salary", "employee_benefits", "phrase.employee_salary"),
    ("staff welfare", "employee_benefits", "phrase.staff_welfare"),
    ("interest expense", "finance_costs", "phrase.interest_expense"),
    ("depreciation", "depreciation_amortisation", "phrase.depreciation"),
    ("amortisation", "depreciation_amortisation", "phrase.amortisation"),
    ("other expenses", "other_expenses", "phrase.other_expenses"),
)

_BLOCKED_TERMS = (
    "suspense", "migration", "opening balance", "difference", "rounding",
    "unidentified", "unadjusted", "balancing", "control account",
)
_AMBIGUOUS_NAMES = {"other", "general", "control", "adjustment", "loan", "deposit", "advance"}


def _band(score: float) -> str:
    if score >= 0.95:
        return "High"
    if score >= 0.80:
        return "Medium"
    return "Low"


def suggest_mapping(
    account_name: str,
    *,
    source_group: str | None = None,
    closing_balance: Decimal | int | float | str | None = None,
) -> MappingSuggestion:
    """Suggest an economic nature; negative balances represent credit balances.

    Suggestions are never approved and do not infer framework applicability.
    """
    normalized = normalize_account_name(account_name)
    if not normalized:
        return MappingSuggestion(None, 0.0, "Low", "input.missing_name",
                                 "Account name is blank; manual identification is required.",
                                 "Needs Review", True)

    blocked_term = next((term for term in _BLOCKED_TERMS if term in normalized), None)
    if blocked_term:
        return MappingSuggestion("suspense_unidentified", 1.0, "High",
                                 "safety.blocked_suspense",
                                 f"Name contains '{blocked_term}'; keep in clearing/suspense pending reconciliation.",
                                 "Blocked", True, True)
    if normalized in _AMBIGUOUS_NAMES:
        return MappingSuggestion(None, 0.0, "Low", "safety.ambiguous_name",
                                 "The account name is too broad to identify its economic nature.",
                                 "Needs Review", True)

    code = _EXACT_RULES.get(normalized)
    rule_id = "exact.normalized_name"
    score = 0.98
    if code is None:
        for phrase, candidate, candidate_rule in _PHRASE_RULES:
            if re.search(rf"\b{re.escape(phrase)}\b", normalized):
                code, rule_id, score = candidate, candidate_rule, 0.86
                break

    if code is None and source_group:
        group = normalize_account_name(source_group)
        group_code = {
            "sundry debtors": "trade_receivables",
            "trade receivables": "trade_receivables",
            "sundry creditors": "trade_payables",
            "trade payables": "trade_payables",
            "cash and bank": "cash_and_bank",
        }.get(group)
        if group_code:
            code, rule_id, score = group_code, "group.exact_name", 0.82

    if code is None:
        return MappingSuggestion(None, 0.0, "Low", "manual.no_rule",
                                 "No sufficiently specific deterministic rule matched; classify manually.",
                                 "Needs Review", True)

    classification = CLASSIFICATION_BY_CODE[code]
    rationale = f"Matched {rule_id.replace('.', ' ')}; proposed {classification.label}."
    review = classification.mandatory_review or rule_id.endswith("_review")
    status = "Needs Review" if review else "Suggested"
    if rule_id.endswith("_review"):
        rationale += " Tax recoverability and set-off evidence must be reviewed before approval."

    if closing_balance is not None:
        try:
            balance = Decimal(str(closing_balance))
        except (InvalidOperation, ValueError):
            balance = None
        if balance is None or not balance.is_finite():
            review, status = True, "Needs Review"
            rationale += " Closing balance is not a valid finite number; sign review is required."
        elif balance != 0:
            expected_credit = classification.normal_balance == "CREDIT"
            if classification.normal_balance != "VARIABLE" and ((balance < 0) != expected_credit):
                review, status = True, "Needs Review"
                rationale += " Balance sign differs from the usual balance; verify the account nature and sign convention."

    return MappingSuggestion(code, score, _band(score), rule_id, rationale, status, review)
