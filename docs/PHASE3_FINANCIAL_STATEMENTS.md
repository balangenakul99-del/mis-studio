# Phase 3.2 — Governed Draft Financial Statements

Status: first calculation foundation implemented; framework-specific presentation remains pending.

## Purpose

Build draft Balance Sheet and Statement of Profit and Loss from a normalized Trial Balance only after the reporting profile is explicitly selected and confirmed. The calculation engine consumes approved account mappings; suggestions, blocked mappings and unmapped balances remain visible exceptions.

## Current API

```python
from mis.financial.statements import account_key, build_financial_statements

mappings = {
    account_key("100", "Cash and Bank"): {
        "mapping_status": "Approved",
        "economic_nature_code": "cash_and_bank",
        "presentation_line": "Cash and cash equivalents",
        "note_group": "Cash and cash equivalents",
        "sub_note_group": "Balances with banks",
    }
}
statements = build_financial_statements(
    current_tb_snapshot,
    mappings,
    reporting_profile="CONFIRMED_PROFILE_ID",
    profile_confirmed=True,
)
```

Keys prefer the source ledger code; if no code exists, the normalized account name is used. Only mappings with `mapping_status='Approved'` are consumed. The classification code must exist in the canonical taxonomy and cannot be the mandatory-review suspense classification.

## Sign convention

The TB normaliser stores debit less credit as the signed closing net. Statement presentation converts credit-normal liabilities, equity and income to positive values. Contra assets and contra income remain negative. Expenses and assets retain debit-positive signs. No source amount is changed.

## Controls

- Profile name and explicit confirmation are required.
- Unmapped, Suggested, Needs Review, Blocked, unknown and suspense mappings are excluded and listed as exceptions with source sheet and row.
- No residual is posted to reserves, retained earnings, other income or another balancing line.
- Balance Sheet difference is calculated as assets less liabilities, equity and current-period profit/loss (the result forms part of closing equity even before a year-end transfer entry). It is diagnostic only and is never adjusted. Final readiness also requires this difference to be within ₹0.01.
- Final readiness requires a clean normalized TB and no mapping exceptions. Draft output remains clearly marked draft-only.
- Current/non-current splits and statutory note presentation are not inferred by this first calculation layer.

## Deliberate limitations

SQLite-backed mapping approval and audit APIs are now available in `mis.mapping.workflow`, and approved mappings can be exported directly into the statement builder. This foundation does not yet select Schedule III Division I/II/III line-item taxonomies, calculate cash flows, or render statements in the Streamlit UI. Those are separate follow-on tasks requiring confirmed entity profile and reviewer decisions.
