"""Schedule III face-presentation line catalogue.

This is a structured draft layout catalogue, not a substitute for the Act,
applicable Accounting Standards, RBI directions or company-specific disclosures.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PresentationLine:
    code: str
    label: str
    statement: str
    element: str
    section: str
    current_noncurrent: str | None = None


def _lines(division: str) -> tuple[PresentationLine, ...]:
    result: list[PresentationLine] = []

    def add(code, label, statement, element, section, split=None):
        result.append(PresentationLine(code, label, statement, element, section, split))

    # Divisions I and II have distinct accounting-framework applicability, while
    # their broad face headings overlap. Labels remain versioned by division.
    if division in {"I", "II"}:
        add("share_capital", "Share capital", "Balance Sheet", "EQUITY", "Equity")
        add("reserves", "Reserves and surplus / Other equity", "Balance Sheet", "EQUITY", "Equity")
        add("share_application", "Share application money pending allotment", "Balance Sheet", "EQUITY", "Equity")
        for code, label in [
            ("long_borrowings", "Long-term borrowings"),
            ("lease_liabilities_noncurrent", "Non-current lease liabilities"),
            ("other_financial_liabilities_noncurrent", "Other non-current financial liabilities"),
            ("long_provisions", "Long-term provisions"),
            ("deferred_tax_liabilities", "Deferred tax liabilities (net)"),
            ("other_noncurrent_liabilities", "Other non-current liabilities"),
        ]:
            add(code, label, "Balance Sheet", "LIABILITY", "Non-current liabilities", "Non-current")
        for code, label in [
            ("short_borrowings", "Short-term borrowings"),
            ("trade_payables", "Trade payables"),
            ("other_financial_liabilities_current", "Other current financial liabilities"),
            ("other_current_liabilities", "Other current liabilities"),
            ("short_provisions", "Short-term provisions"),
            ("current_tax_liabilities", "Current tax liabilities (net)"),
        ]:
            add(code, label, "Balance Sheet", "LIABILITY", "Current liabilities", "Current")
        for code, label in [
            ("ppe", "Property, plant and equipment"),
            ("cwip", "Capital work-in-progress"),
            ("investment_property", "Investment property"),
            ("goodwill", "Goodwill"),
            ("intangibles", "Other intangible assets"),
            ("intangibles_development", "Intangible assets under development"),
            ("biological_assets", "Biological assets other than bearer plants"),
            ("noncurrent_investments", "Non-current investments"),
            ("noncurrent_trade_receivables", "Non-current trade receivables"),
            ("noncurrent_loans", "Non-current loans"),
            ("deferred_tax_assets", "Deferred tax assets (net)"),
            ("other_noncurrent_assets", "Other non-current assets"),
        ]:
            add(code, label, "Balance Sheet", "ASSET", "Non-current assets", "Non-current")
        for code, label in [
            ("inventory", "Inventories"),
            ("current_investments", "Current investments"),
            ("trade_receivables", "Trade receivables"),
            ("cash_equivalents", "Cash and cash equivalents"),
            ("bank_balances", "Bank balances other than cash equivalents"),
            ("current_loans", "Current loans"),
            ("other_financial_assets", "Other current financial assets"),
            ("current_tax_assets", "Current tax assets (net)"),
            ("other_current_assets", "Other current assets"),
        ]:
            add(code, label, "Balance Sheet", "ASSET", "Current assets", "Current")
        for code, label, element in [
            ("revenue_operations", "Revenue from operations", "INCOME"),
            ("other_income", "Other income", "INCOME"),
            ("cost_materials", "Cost of materials consumed", "EXPENSE"),
            ("purchases_stock", "Purchases of stock-in-trade", "EXPENSE"),
            ("inventory_changes", "Changes in inventories of finished goods, work-in-progress and stock-in-trade", "EXPENSE"),
            ("employee_benefits", "Employee benefits expense", "EXPENSE"),
            ("finance_costs", "Finance costs", "EXPENSE"),
            ("depreciation", "Depreciation and amortisation expense", "EXPENSE"),
            ("other_expenses", "Other expenses", "EXPENSE"),
            ("exceptional_items", "Exceptional items", "EXPENSE"),
            ("tax_expense", "Tax expense", "EXPENSE"),
        ]:
            add(code, label, "Statement of Profit and Loss", element, "Income and expenses")
        if division == "II":
            order = {
                "Non-current assets": 0, "Current assets": 1, "Equity": 2,
                "Non-current liabilities": 3, "Current liabilities": 4,
                "Income and expenses": 5,
            }
            result.sort(key=lambda item: order.get(item.section, 99))
        return tuple(result)

    if division == "III":
        # Division III is specifically for Ind AS NBFCs. Financial and
        # non-financial assets/liabilities have their own face groupings.
        for code, label in [
            ("nbfc_cash", "Cash and cash equivalents"),
            ("nbfc_bank", "Bank balances other than cash equivalents"),
            ("nbfc_derivative_assets", "Derivative financial instruments — assets"),
            ("nbfc_trade_receivables", "Trade receivables"),
            ("nbfc_other_receivables", "Other receivables"),
            ("nbfc_loans", "Loans"),
            ("nbfc_investments", "Investments"),
            ("nbfc_other_financial_assets", "Other financial assets"),
        ]:
            add(code, label, "Balance Sheet", "ASSET", "Financial assets")
        for code, label in [
            ("nbfc_inventory", "Inventories"),
            ("nbfc_current_tax_assets", "Current tax assets (net)"),
            ("nbfc_deferred_tax_assets", "Deferred tax assets (net)"),
            ("nbfc_investment_property", "Investment property"),
            ("nbfc_biological_assets", "Biological assets other than bearer plants"),
            ("nbfc_ppe", "Property, plant and equipment"),
            ("nbfc_cwip", "Capital work-in-progress"),
            ("nbfc_intangibles_development", "Intangible assets under development"),
            ("nbfc_goodwill", "Goodwill"),
            ("nbfc_intangibles", "Other intangible assets"),
            ("nbfc_other_nonfinancial_assets", "Other non-financial assets"),
        ]:
            add(code, label, "Balance Sheet", "ASSET", "Non-financial assets")
        for code, label in [
            ("nbfc_derivative_liabilities", "Derivative financial instruments — liabilities"),
            ("nbfc_trade_payables", "Trade payables"),
            ("nbfc_other_payables", "Other payables"),
            ("nbfc_debt_securities", "Debt securities"),
            ("nbfc_borrowings", "Borrowings (other than debt securities)"),
            ("nbfc_deposits", "Deposits"),
            ("nbfc_subordinated_liabilities", "Subordinated liabilities"),
            ("nbfc_other_financial_liabilities", "Other financial liabilities"),
        ]:
            add(code, label, "Balance Sheet", "LIABILITY", "Financial liabilities")
        for code, label in [
            ("nbfc_current_tax_liabilities", "Current tax liabilities (net)"),
            ("nbfc_provisions", "Provisions"),
            ("nbfc_deferred_tax_liabilities", "Deferred tax liabilities (net)"),
            ("nbfc_other_nonfinancial_liabilities", "Other non-financial liabilities"),
        ]:
            add(code, label, "Balance Sheet", "LIABILITY", "Non-financial liabilities")
        add("nbfc_share_capital", "Equity share capital", "Balance Sheet", "EQUITY", "Equity")
        add("nbfc_other_equity", "Other equity", "Balance Sheet", "EQUITY", "Equity")
        for code, label, element in [
            ("nbfc_interest_income", "Interest income", "INCOME"),
            ("nbfc_dividend_income", "Dividend income", "INCOME"),
            ("nbfc_fees_commission_income", "Fees and commission income", "INCOME"),
            ("nbfc_net_gain_fair_value", "Net gain on fair value changes", "INCOME"),
            ("nbfc_other_income", "Other income", "INCOME"),
            ("nbfc_finance_costs", "Finance costs", "EXPENSE"),
            ("nbfc_impairment", "Impairment on financial instruments", "EXPENSE"),
            ("nbfc_employee_benefits", "Employee benefits expense", "EXPENSE"),
            ("nbfc_depreciation", "Depreciation and amortisation expense", "EXPENSE"),
            ("nbfc_other_expenses", "Other expenses", "EXPENSE"),
            ("nbfc_tax", "Tax expense", "EXPENSE"),
        ]:
            add(code, label, "Statement of Profit and Loss", element, "Income and expenses")
        return tuple(result)
    raise ValueError(f"Unsupported Schedule III division: {division}")


LAYOUTS = {division: _lines(division) for division in ("I", "II", "III")}


def get_layout(division: str) -> tuple[PresentationLine, ...]:
    try:
        return LAYOUTS[division]
    except KeyError as exc:
        raise ValueError("Schedule III division must be I, II or III.") from exc


def lines_for_element(division: str, statement_element: str) -> tuple[PresentationLine, ...]:
    return tuple(
        item for item in get_layout(division)
        if item.element == statement_element
    )


def line_by_code(division: str, code: str) -> PresentationLine | None:
    return next((item for item in get_layout(division) if item.code == code), None)


def build_face_rows(statements, division: str, comparative_statements=None):
    """Return ordered draft face rows plus unclassified-line warnings.

    Current-period profit/loss is displayed as a presentation-only equity
    component; no journal or balancing adjustment is created.
    """
    from decimal import Decimal

    layout = get_layout(division)
    warnings: list[str] = []
    rows = []
    current_lines = (*statements.balance_sheet, *statements.profit_and_loss)
    prior_statements = comparative_statements.comparative if comparative_statements else None
    prior_lines = (
        (*prior_statements.balance_sheet, *prior_statements.profit_and_loss)
        if prior_statements else ()
    )
    current_by_code: dict[str, Decimal] = {}
    prior_by_code: dict[str, Decimal] = {}
    notes_by_code: dict[str, set[str]] = {}
    valid_codes = {item.code for item in layout}
    for line in current_lines:
        current_by_code[line.presentation_line] = current_by_code.get(line.presentation_line, Decimal("0")) + line.amount
        if line.note_group or line.sub_note_group:
            note_label = " / ".join(
                value for value in (line.note_group, line.sub_note_group) if value
            )
            notes_by_code.setdefault(line.presentation_line, set()).add(note_label)
        if line.presentation_line not in valid_codes:
            warnings.append(
                f"{line.label} is mapped to '{line.presentation_line}', which is not a line in Schedule III Division {division}."
            )
    for line in prior_lines:
        prior_by_code[line.presentation_line] = prior_by_code.get(line.presentation_line, Decimal("0")) + line.amount

    def add_row(statement, section, label, current, prior=None, note=""):
        rows.append({
            "Statement": statement, "Section": section, "Particulars": label,
            "Note": note, "Current Period": current,
            "Previous Period": prior if comparative_statements else None,
            "Line Code": "derived_" + label.casefold().replace(" ", "_").replace("/", "_"),
        })

    def add_face_line(item):
        current = current_by_code.get(item.code, Decimal("0"))
        prior = prior_by_code.get(item.code, Decimal("0"))
        if current or prior:
            rows.append({
                "Statement": item.statement, "Section": item.section,
                "Particulars": item.label,
                "Note / sub-note": "; ".join(sorted(notes_by_code.get(item.code, set()))),
                "Current Period": current,
                "Previous Period": prior if comparative_statements else None,
                "Line Code": item.code,
            })

    def add_current_result():
        add_row(
            "Balance Sheet", "Equity",
            "Current-period profit / (loss) — presentation only",
            statements.profit_or_loss,
            prior_statements.profit_or_loss if prior_statements else None,
            "Derived from Statement of Profit and Loss; no journal posted",
        )

    def add_total_assets():
        add_row(
            "Balance Sheet", "Control totals", "Total assets",
            statements.total_assets,
            prior_statements.total_assets if prior_statements else None,
            "Derived subtotal",
        )

    def add_total_equity_liabilities():
        add_row(
            "Balance Sheet", "Control totals", "Total equity and liabilities",
            statements.total_liabilities + statements.total_equity + statements.profit_or_loss,
            (prior_statements.total_liabilities + prior_statements.total_equity + prior_statements.profit_or_loss)
            if prior_statements else None,
            "Includes current-period result as a presentation-only equity component",
        )

    bs_layout = [item for item in layout if item.statement == "Balance Sheet"]
    for index, item in enumerate(bs_layout):
        add_face_line(item)
        next_section = bs_layout[index + 1].section if index + 1 < len(bs_layout) else None
        if item.section == "Equity" and next_section != "Equity":
            add_current_result()
            if division == "III":
                add_total_equity_liabilities()
        if item.section in {"Current assets", "Non-financial assets"} and next_section != item.section:
            add_total_assets()
        if item.section == "Current liabilities" and next_section != "Current liabilities":
            add_total_equity_liabilities()

    tax_expense = sum(
        (line.amount for line in statements.profit_and_loss
         if line.classification_code == "income_tax_expense"),
        Decimal("0"),
    )
    prior_tax_expense = sum(
        (line.amount for line in prior_statements.profit_and_loss
         if line.classification_code == "income_tax_expense"),
        Decimal("0"),
    ) if prior_statements else Decimal("0")
    pnl_layout = [item for item in layout if item.statement == "Statement of Profit and Loss"]
    income_lines = [item for item in pnl_layout if item.element == "INCOME"]
    expense_lines = [item for item in pnl_layout if item.element == "EXPENSE" and item.code not in {"tax_expense", "nbfc_tax"}]
    tax_lines = [item for item in pnl_layout if item.code in {"tax_expense", "nbfc_tax"}]
    for item in income_lines:
        add_face_line(item)
    add_row(
        "Statement of Profit and Loss", "Control totals", "Total income",
        statements.total_income,
        prior_statements.total_income if prior_statements else None,
        "Derived subtotal",
    )
    for item in expense_lines:
        add_face_line(item)
    add_row(
        "Statement of Profit and Loss", "Control totals", "Total expenses",
        statements.total_expenses - tax_expense,
        prior_statements.total_expenses - prior_tax_expense if prior_statements else None,
        "Excludes separately presented income-tax expense",
    )
    add_row(
        "Statement of Profit and Loss", "Control totals", "Profit / (loss) before tax",
        statements.profit_or_loss + tax_expense,
        prior_statements.profit_or_loss + prior_tax_expense if prior_statements else None,
        "Derived subtotal",
    )
    add_row(
        "Statement of Profit and Loss", "Tax expense", "Tax expense",
        tax_expense, prior_tax_expense if prior_statements else None,
        "Derived from separately classified income-tax expense",
    )
    add_row(
        "Statement of Profit and Loss", "Control totals", "Profit / (loss) for the period",
        statements.profit_or_loss,
        prior_statements.profit_or_loss if prior_statements else None,
        "Derived subtotal",
    )
    add_row(
        "Balance Sheet", "Control totals", "Balance Sheet difference (control)",
        statements.balance_sheet_difference,
        prior_statements.balance_sheet_difference if prior_statements else None,
        "Diagnostic only; no balancing entry posted",
    )
    return rows, tuple(warnings)


_CLASSIFICATION_LINE_CODES = {
    "cash_and_bank": {"I": ("cash_equivalents", "bank_balances"), "II": ("cash_equivalents", "bank_balances"), "III": ("nbfc_cash", "nbfc_bank")},
    "trade_receivables": {"I": ("noncurrent_trade_receivables", "trade_receivables"), "II": ("noncurrent_trade_receivables", "trade_receivables"), "III": ("nbfc_trade_receivables", "nbfc_other_receivables")},
    "inventory": {"I": ("inventory",), "II": ("inventory",), "III": ("nbfc_inventory",)},
    "property_plant_equipment": {"I": ("ppe",), "II": ("ppe",), "III": ("nbfc_ppe",)},
    "intangible_assets": {"I": ("intangibles", "goodwill", "intangibles_development"), "II": ("intangibles", "goodwill", "intangibles_development"), "III": ("nbfc_intangibles", "nbfc_goodwill", "nbfc_intangibles_development")},
    "investments": {"I": ("noncurrent_investments", "current_investments"), "II": ("noncurrent_investments", "current_investments"), "III": ("nbfc_investments",)},
    "loans_and_advances": {"I": ("noncurrent_loans", "current_loans"), "II": ("noncurrent_loans", "current_loans"), "III": ("nbfc_loans",)},
    "other_assets": {"I": ("other_noncurrent_assets", "other_financial_assets", "other_current_assets", "current_tax_assets", "deferred_tax_assets"), "II": ("other_noncurrent_assets", "other_financial_assets", "other_current_assets", "current_tax_assets", "deferred_tax_assets"), "III": ("nbfc_other_financial_assets", "nbfc_other_nonfinancial_assets", "nbfc_current_tax_assets", "nbfc_deferred_tax_assets", "nbfc_investment_property")},
    "accumulated_depreciation": {"I": ("ppe", "intangibles"), "II": ("ppe", "intangibles"), "III": ("nbfc_ppe", "nbfc_intangibles")},
    "trade_payables": {"I": ("trade_payables",), "II": ("trade_payables",), "III": ("nbfc_trade_payables",)},
    "borrowings": {"I": ("long_borrowings", "short_borrowings"), "II": ("long_borrowings", "short_borrowings"), "III": ("nbfc_borrowings", "nbfc_debt_securities", "nbfc_deposits", "nbfc_subordinated_liabilities")},
    "statutory_dues": {"I": ("other_current_liabilities", "short_provisions", "current_tax_liabilities"), "II": ("other_current_liabilities", "short_provisions", "current_tax_liabilities"), "III": ("nbfc_current_tax_liabilities", "nbfc_other_nonfinancial_liabilities", "nbfc_provisions")},
    "provisions": {"I": ("long_provisions", "short_provisions"), "II": ("long_provisions", "short_provisions"), "III": ("nbfc_provisions",)},
    "other_liabilities": {"I": ("other_noncurrent_liabilities", "other_current_liabilities", "other_financial_liabilities_noncurrent", "other_financial_liabilities_current"), "II": ("other_noncurrent_liabilities", "other_current_liabilities", "other_financial_liabilities_noncurrent", "other_financial_liabilities_current"), "III": ("nbfc_other_financial_liabilities", "nbfc_other_nonfinancial_liabilities")},
    "share_capital": {"I": ("share_capital",), "II": ("share_capital",), "III": ("nbfc_share_capital",)},
    "reserves_and_surplus": {"I": ("reserves",), "II": ("reserves",), "III": ("nbfc_other_equity",)},
    "revenue_from_operations": {"I": ("revenue_operations",), "II": ("revenue_operations",), "III": ("nbfc_interest_income", "nbfc_fees_commission_income")},
    "other_income": {"I": ("other_income",), "II": ("other_income",), "III": ("nbfc_dividend_income", "nbfc_net_gain_fair_value", "nbfc_other_income")},
    "sales_returns": {"I": ("revenue_operations",), "II": ("revenue_operations",), "III": ("nbfc_other_income",)},
    "cost_of_materials": {"I": ("cost_materials", "purchases_stock", "inventory_changes"), "II": ("cost_materials", "purchases_stock", "inventory_changes")},
    "employee_benefits": {"I": ("employee_benefits",), "II": ("employee_benefits",), "III": ("nbfc_employee_benefits",)},
    "finance_costs": {"I": ("finance_costs",), "II": ("finance_costs",), "III": ("nbfc_finance_costs",)},
    "depreciation_amortisation": {"I": ("depreciation",), "II": ("depreciation",), "III": ("nbfc_depreciation",)},
    "other_expenses": {"I": ("other_expenses",), "II": ("other_expenses",), "III": ("nbfc_other_expenses",)},
    "exceptional_items": {"I": ("exceptional_items",), "II": ("exceptional_items",)},
    "impairment_losses": {"I": ("other_expenses",), "II": ("other_expenses",), "III": ("nbfc_impairment",)},
    "income_tax_expense": {"I": ("tax_expense",), "II": ("tax_expense",), "III": ("nbfc_tax",)},
}


def lines_for_classification(division: str, classification_code: str) -> tuple[PresentationLine, ...]:
    """Offer only plausible face lines for the selected economic-nature class."""
    codes = _CLASSIFICATION_LINE_CODES.get(classification_code, {}).get(division, ())
    available = {item.code: item for item in get_layout(division)}
    return tuple(available[code] for code in codes if code in available)
