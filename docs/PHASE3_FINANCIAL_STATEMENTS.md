# Phase 3.2 — Governed Draft Financial Statements

Status: calculation engine and Streamlit mapping-review workflow implemented. Framework-specific face presentation and exports are documented in `docs/PHASE3_REPORTING.md`.

## Purpose

Build draft Balance Sheet and Statement of Profit and Loss from a normalized Trial Balance only after the reporting profile is explicitly selected and confirmed. The calculation engine consumes approved account mappings; suggestions, blocked mappings and unmapped balances remain visible exceptions.

## Current API

```python
from mis.financial.statements import account_key, build_financial_statements

mappings = {
    account_key("100", "Cash and Bank"): {
        "mapping_status": "Approved",
        "economic_nature_code": "cash_and_bank",
        "presentation_line": "cash_equivalents",
        "note_group": "Cash and cash equivalents",
        "sub_note_group": "Balances with banks",
        "current_noncurrent": "Current",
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
- Balance Sheet difference is calculated as assets less liabilities, equity and current-period profit/loss. Current-period result is included as a separate presentation-only equity component in the face layout; no journal is posted.
- Final readiness requires a clean normalized TB, no mapping exceptions and a balance-sheet difference within INR 0.01.
- Current/non-current classification is explicitly reviewed and recorded for Schedule III Divisions I and II; it is not inferred from account names.

## Streamlit workflow

- Reporting profile and division/framework applicability are explicitly confirmed.
- Account suggestions are reviewed account-by-account.
- Schedule III face-line choices are narrowed by economic nature and approved only with reviewer identity and a substantive note.
- Mapping changes and approvals are written to an audit trail in a temporary session SQLite database.
- Comparative statements use the same approved mapping profile for both current and preceding-period TB snapshots.
- Ratios are withheld when mappings are incomplete or required data is missing.
- Excel and PDF draft reports can be downloaded from the app.

## Deliberate limitations

This is not a complete statutory financial statement generator. Full notes, cash flow statement, statement of changes in equity, all 2021 Schedule III disclosures, CARO disclosures, sector-specific regulatory disclosures and every Accounting Standard requirement are not automated. See `docs/PHASE3_REPORTING.md` for scope, formulas, source basis and review requirements.
