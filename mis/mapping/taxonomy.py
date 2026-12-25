"""Canonical economic-nature taxonomy; separate from statutory presentation labels."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Final

TAXONOMY_VERSION: Final[str] = "1.0"


@dataclass(frozen=True)
class Classification:
    code: str
    label: str
    statement_element: str
    normal_balance: str
    contra_account: bool = False
    requires_supplementary_data: bool = False
    mandatory_review: bool = False


canonical_taxonomy: Final[tuple[Classification, ...]] = (
    Classification("cash_and_bank", "Cash and bank balances", "ASSET", "DEBIT"),
    Classification("trade_receivables", "Trade receivables", "ASSET", "DEBIT", requires_supplementary_data=True),
    Classification("inventory", "Inventory", "ASSET", "DEBIT", requires_supplementary_data=True),
    Classification("property_plant_equipment", "Property, plant and equipment", "ASSET", "DEBIT", requires_supplementary_data=True),
    Classification("intangible_assets", "Intangible assets", "ASSET", "DEBIT", requires_supplementary_data=True),
    Classification("investments", "Investments", "ASSET", "DEBIT"),
    Classification("loans_and_advances", "Loans and advances", "ASSET", "DEBIT", requires_supplementary_data=True),
    Classification("other_assets", "Other assets", "ASSET", "DEBIT"),
    Classification("accumulated_depreciation", "Accumulated depreciation / amortisation", "CONTRA_ASSET", "CREDIT", contra_account=True),
    Classification("trade_payables", "Trade payables", "LIABILITY", "CREDIT", requires_supplementary_data=True),
    Classification("borrowings", "Borrowings", "LIABILITY", "CREDIT", requires_supplementary_data=True),
    Classification("statutory_dues", "Statutory dues", "LIABILITY", "CREDIT", requires_supplementary_data=True),
    Classification("provisions", "Provisions", "LIABILITY", "CREDIT", requires_supplementary_data=True),
    Classification("other_liabilities", "Other liabilities", "LIABILITY", "CREDIT"),
    Classification("share_capital", "Share capital / owner capital", "EQUITY", "CREDIT"),
    Classification("reserves_and_surplus", "Reserves and retained earnings", "EQUITY", "CREDIT"),
    Classification("revenue_from_operations", "Revenue from operations", "INCOME", "CREDIT"),
    Classification("other_income", "Other income", "INCOME", "CREDIT"),
    Classification("sales_returns", "Sales returns / contra revenue", "CONTRA_INCOME", "DEBIT", contra_account=True),
    Classification("cost_of_materials", "Cost of materials / purchases", "EXPENSE", "DEBIT"),
    Classification("employee_benefits", "Employee benefits expense", "EXPENSE", "DEBIT"),
    Classification("finance_costs", "Finance costs", "EXPENSE", "DEBIT"),
    Classification("depreciation_amortisation", "Depreciation and amortisation", "EXPENSE", "DEBIT"),
    Classification("other_expenses", "Other expenses", "EXPENSE", "DEBIT"),
    Classification("exceptional_items", "Exceptional items", "EXPENSE", "DEBIT"),
    Classification("impairment_losses", "Impairment losses on financial instruments", "EXPENSE", "DEBIT"),
    Classification("income_tax_expense", "Income tax expense", "EXPENSE", "DEBIT"),
    Classification("suspense_unidentified", "Suspense / unidentified / migration balance", "CLEARING_SUSPENSE", "VARIABLE", mandatory_review=True),
)

CLASSIFICATION_BY_CODE: Final[dict[str, Classification]] = {
    item.code: item for item in canonical_taxonomy
}
