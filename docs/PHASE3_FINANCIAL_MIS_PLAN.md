# MIS Studio — Phase 3 Financial MIS Engine

Status: **Implemented draft engine scope — automated verification required**  
Branch: `feature/phase3-financial-mis-engine`  
Baseline: v1.3 client workbook and statutory schedule importer

## Objective

Convert validated, source-preserved financial data into governed financial classifications, draft financial statements and evidence-based management analysis. Every output must be traceable to source rows, approved mappings, reporting profile and calculation version.

## Workstreams and sequence

### P3.1 — Trial Balance intelligence and mapping foundation
- Preserve raw account names, codes, debit/credit balances and source row references.
- Separate entity legal form from accounting framework and presentation profile.
- Establish canonical economic-nature and financial-statement-element taxonomy.
- Create a versioned local SQLite schema for entities, reporting profiles, accounts, mappings and audit history.
- Add deterministic, explainable mapping suggestions; suggestions never equal approvals.
- Block suspense, migration, opening-balance differences, rounding, unidentified and ambiguous accounts from automatic approval.
- Require reasons for manual overrides and preserve mapping history.

### P3.2 — Financial statements
- Generate draft Balance Sheet and Statement of Profit and Loss from approved mappings.
- Support applicable company presentation profiles (Schedule III Divisions I, II and III) and configurable non-company profiles.
- Do not infer legal/framework applicability. Require explicit profile confirmation.
- Keep unmapped and blocked balances visible; do not force-balance statements.

### P3.3 — Financial performance analysis
- Revenue, gross profit, profitability and expense composition.
- Balance Sheet movement and working-capital analysis.
- Debtor and creditor ageing using the agreed seven-column party-wise input only: Name of the Party, Closing Balance, 0–45, 46–90, 91–180, 181–365, Remaining (Oldest). Validate the five buckets against Closing Balance; do not create invoice-level ageing or recalculate buckets.
- Ratios and indicators with disclosed formulas, source requirements and configurable thresholds.
- MoM, QoQ, half-yearly, YTD and YoY comparisons only where comparable periods are supplied.

### P3.4 — Evidence and review
- Distinguish calculated facts, source facts, estimates, forecasts, management explanations and hypotheses.
- Every observation must show its formula / rule and source schedule references.
- Missing data must remain missing; blank, zero, unavailable and not applicable are distinct.
- Draft previews may show warnings, but critical unresolved mappings block final statement outputs.

**Implementation update:**
- Statement lines now retain source sheet/row references from each contributing Trial Balance row.
- Comparative lines retain separate current and comparative source references.
- Excel/PDF reporting now includes an Evidence & Review schedule with calculation/rule, period, source references, management explanation field, reviewer status and reviewer comments.
- Reviewer status defaults to Pending. Reviewer fields are blank and are not inferred by the system.
- Reviewer decisions are editable in Streamlit and stored in a local SQLite database at `data/review_workflow.sqlite3` (the `data/` folder is Git-ignored).
- Entity profiles, mapping candidates, approvals and mapping audit history are stored in `data/mapping_workflow.sqlite3`; saved reporting profiles can be resumed after restarting the app.
- Stable observation keys retain management explanations, reviewer status and reviewer comments across app reruns and local restarts for the same entity, period and source references.
- Calculated values, formulas and source references are read-only in the review editor. Only the three reviewer fields are persisted.
- Set `MIS_STUDIO_DATA_DIR` to a durable local folder when a different storage location is required. Hosted environments with ephemeral filesystems may not retain this local database across redeployments; no cloud database or paid service is used.
- CI and regression checks are required before this workstream is marked complete.

**Phase boundary:** Phase 3 produces draft management/statutory-layout previews, not a complete statutory financial statement package. Full statutory notes, cash flow, statement of changes in equity, OCI, CARO and all Schedule III disclosures remain separate future scope as described in `docs/PHASE3_REPORTING.md`. Comparisons currently cover the supplied current and immediately preceding TB; no missing periods are fabricated.

## Non-negotiable controls

- Local-first, free-first; Python standard library / existing dependencies only unless approved.
- No paid API, cloud service, hosted database or external AI classification.
- No silent classification, balancing, merging, adjustment or deletion.
- No automatic approval, suspense resolution or legal applicability determination.
- Keep client data, workbooks, credentials and generated reports out of public GitHub.
- Use Decimal for monetary calculations and explicit rounding rules.
- Version calculation logic and mapping decisions.
- This is management reporting software, not an audit opinion, assurance conclusion, credit rating or legal opinion.

## Acceptance criteria

1. TB rows retain original source sheet, row, account code/name and signed debit/credit values.
2. Mapping suggestions explain the matched rule and confidence; all remain Suggested until approved.
3. Suspense / ambiguous accounts remain blocked from ordinary statement mapping.
4. Approved mappings are entity- and reporting-profile-specific, versioned and auditable.
5. Statement totals reconcile to mapped TB balances; unresolved differences remain visible and never auto-balance.
6. Ratios and commentary disclose formulas, inputs, limitations and period basis.
7. Ageing respects the locked seven-column party-wise contract.
8. Automated tests cover normal balances, contra accounts, negative balances, missing periods, ambiguous accounts, suspense, mapping history and calculation edge cases.

## Delivery order

1. P3.1a taxonomy and SQLite schema.
2. P3.1b deterministic mapping suggestion engine.
3. P3.1c mapping review and approval workflow.
4. P3.2 draft financial statements.
5. P3.3 ratios, trends and working-capital analysis.
6. P3.4 reporting evidence and review integration.

Phase 1 workbook validation remains a prerequisite for production use. Phase 3 development may proceed against synthetic fixtures while workbook integration issues are closed separately.
