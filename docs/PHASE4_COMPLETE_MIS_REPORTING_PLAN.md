# MIS Studio — Phase 4 MIS Reporting Engine

Status: **Approved scope — implementation in progress**
Branch: `feature/phase4-complete-mis-reporting`
Base: Phase 3 verified draft financial MIS engine (`4c18dfa82b7be5b93d9197126493183cd9f4f161`)

## Objective

Build the downloadable professional MIS reporting engine on top of the existing workbook/import, statutory-analysis and financial-MIS foundations. Phase 4's agreed deliverables are four consistent report formats:

1. Professional MIS PowerPoint report.
2. Detailed analytical Excel MIS report.
3. Management report in editable Word format.
4. PDF MIS report.

The engine must reuse existing validated data, calculations, approved mappings, source provenance and reviewer decisions. It must not create parallel accounting logic or weaken controls.

## Roadmap context and dependencies

The agreed project sequence is:
- Phase 1 — end-to-end client workbook integration testing.
- Phase 2 — statutory analysis (GST/GSTIN, PF, ESIC, PT and related observations).
- Phase 3 — financial MIS analysis (Trial Balance, statements, expenses/revenue, ageing, ratios and comparisons).
- Phase 4 — MIS reporting engine (the four outputs above).
- Phase 5 — finalisation, including integration, quality, review/audit trail, validation, report customisation and client-wise data management.

Phase 3's draft financial MIS engine is implemented. Repository evidence does not yet establish that Phase 1 integration acceptance and Phase 2 statutory analysis are fully complete. Phase 4 may proceed against verified Phase 3 outputs and synthetic fixtures, but must not represent missing Phase 1/2 outputs as complete. Statutory sections must remain explicitly unavailable until their analysis inputs and rules are verified.

## Workstreams and delivery order

### P4.0 — Inspect existing interfaces and establish report contract
- Inspect the current Streamlit flow, normalised/imported data structures, financial statement outputs, statutory schedule outputs, exports and dependency versions.
- Document stable interfaces and gaps before implementation.
- Define a report-run context identifying entity, period, currency, source workbook/TB identifiers, approved mapping/profile version, included schedules, calculation version and generation timestamp.
- Ensure one report run supplies all four formats from the same data snapshot.
- Use synthetic fixtures only in repository tests.

### P4.1 — Report content model and composition
- Define a shared, format-neutral report model with executive summary, financial performance, comparisons, expenses, balance sheet, working capital, cash/liquidity, debt, ratios, segments, budgets/forecasts, statutory/tax status, exceptions, recommendations and outlook.
- Include only sections supported by validated source data; otherwise disclose Not Available / Not Applicable and the reason.
- Support monthly, quarterly, half-yearly and annual reporting where comparable data exists.
- Support executive/board-level and detailed finance-team views.
- Support multi-industry reporting through configurable sections; do not infer sector-specific applicability.
- Preserve calculation formulas, source references, assumptions, reviewer status and report version.

### P4.2 — Excel analytical report
- Produce a structured, downloadable workbook with executive summary, financial statements, comparative analysis, ratios, schedules, exceptions and evidence/review.
- Preserve source traceability and explicit formulas/definitions.
- Reuse existing Excel export functionality where possible.

### P4.3 — PDF and Word management reports
- Produce a polished PDF report and an editable DOCX report from the shared report model.
- Keep headings, tables, periods, values, caveats and review labels consistent with the Excel report.

### P4.4 — Professional MIS PowerPoint
- Produce a concise board/executive presentation with key movements, charts/tables, risks requiring review, management actions and outlook.
- Every headline metric must trace to the shared report model and source evidence.
- Do not infer causation, materiality, fraud, favourable/adverse conclusions or assurance opinions.

### P4.5 — Cross-format consistency and acceptance
- Generate all four formats from one report-run context and snapshot.
- Verify entity, period, currency, values, formulas, rounding, assumptions, missing-data labels and review state across outputs.
- Add automated tests for blank versus zero, unavailable/not applicable, negative values, missing schedules, period alignment, reconciliation differences, source provenance and output consistency.
- Existing Phase 3 tests and workbook QA must continue to pass.

## Non-negotiable controls

- Local-first and free-first; use existing dependencies and standard library where practical. No paid API, cloud service, hosted database or new dependency without approval.
- Preserve Phase 3 mapping approval, source provenance and reviewer workflow safeguards.
- No silent balancing, journal creation, classification, legal applicability determination or data imputation.
- Blank, zero, unavailable and not applicable remain distinct.
- Use Decimal for monetary calculations and explicit rounding.
- Forecasts/scenarios are estimates, expose assumptions and never mix with actuals.
- No automatic favourable/adverse, fraud, materiality or assurance conclusions.
- No client data, credentials, payroll identifiers, generated client reports or local databases in public GitHub.
- No changes to `main`, merge, PR or deployment without explicit user approval.
- The seven-column party-wise Debtor_Ageing and Creditor_Ageing contract remains locked.

## Acceptance criteria

1. One immutable report-run context identifies the source snapshot, entity, period, currency, profile/mapping and calculation versions.
2. All four deliverables are generated from that same report model and snapshot.
3. Executive and detailed views are supported without duplicating calculations.
4. Period comparisons appear only when comparable source periods exist.
5. Unsupported statutory, cash flow, forecast or sector-specific sections are clearly identified as unavailable/not applicable, never fabricated.
6. All material metrics retain formulas/definitions and source references.
7. Cross-format QA demonstrates consistent values, periods, labels and review status.
8. Existing regression tests and workbook QA pass.

## Current implementation status

- P4.0 inspection and interface mapping: completed; see `docs/PHASE4_INTERFACE_MAP.md`.
- P4.1 shared report model: immutable `ReportRunContext` and isolated `ReportPackage` implemented with unit tests; report frames include `Report Scope & Availability`; executive, detailed and combined audience views are supported. The app fingerprints all source/report/reviewer inputs and stores the four generated files together in session state so separate downloads retain one report-run ID; changed inputs invalidate the cached run.
- P4.2 Excel: adapter now renders the shared package and embeds report-run metadata; wired into the Streamlit download flow.
- P4.3 PDF/Word: PDF and editable DOCX renderers now render the same package and run ID; DOCX uses standard-library OOXML generation with no new dependency.
- P4.4 PowerPoint: editable PPTX renderer now renders the same package, includes provenance slides, editable grid-cell report tables, a paired current-vs-comparative horizontal bar chart when comparable data exists, prioritised key metrics/source evidence, and split dense sections; it is wired to Streamlit.
- P4.5 consistency QA: Excel/PDF smoke tests, DOCX/PPTX package/XML/relationship tests, shared run-ID/value checks, report-scope tests, audience-view tests, report-input fingerprint tests, Word/PDF width checks, PowerPoint editable-table/chart checks, and Excel formula-injection protection are added. GitHub Actions run 273 passed compilation, all unit tests (including the new formula-injection regression), v1.3 workbook generation and workbook QA. Opening in desktop Office applications remains pending; CI validates OOXML structure and generated file contents but does not claim Microsoft Office desktop acceptance.

This plan records the original agreed Phase 4 scope. The broader cash-flow, equity-statement and statutory-disclosure expansion from the earlier provisional draft is not part of Phase 4 unless separately approved.
