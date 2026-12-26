# MIS Studio — Phase 4 Complete MIS Reporting Package

Status: **Planning baseline — implementation not yet verified**
Branch: `feature/phase4-complete-mis-reporting`
Base: Phase 3 verified draft financial MIS engine (`4c18dfa82b7be5b93d9197126493183cd9f4f161`)

## Objective

Extend the Phase 3 governed financial statement engine into a broader, evidence-linked management reporting package. Reuse the Phase 3 approved data snapshot, mapping controls, Decimal calculations, source provenance and reviewer workflow. Do not create parallel accounting logic or weaken existing controls.

Phase 4 outputs remain draft management / financial reporting tools. They are not statutory filing automation, audit opinions, assurance conclusions, legal opinions or credit ratings.

## Workstreams and delivery order

### P4.0 — Baseline and common reporting snapshot
- Inspect and document the existing import, normalisation, mapping, statement and export interfaces before changes.
- Define one immutable report-run context: entity/profile, reporting period, currency, source workbook/TB identifiers, approved mapping version, included schedules, calculation version and generation timestamp.
- Ensure every new report module consumes the same validated snapshot and carries source references.
- Keep client data, generated reports and local databases out of GitHub.

### P4.1 — Cash flow and equity movement
- Design an indirect-method cash flow statement using supplied comparative Balance Sheets and supporting schedules.
- Separate operating, investing and financing movements; identify non-cash items and reclassifications explicitly.
- Do not infer cash movements from incomplete TB data. Suppress or mark unavailable any line without required support.
- Add statement of changes in equity from explicit opening/closing equity movements and supplied movement schedules.
- Add OCI only where the applicable framework and source schedules support it; otherwise show unavailable/not applicable, never zero by assumption.
- Add reconciliation checks and source-to-line evidence.

### P4.2 — Notes and Schedule III disclosure framework
- Build a versioned disclosure register with applicability, required source fields, calculation rule, evidence references, review status and reason for Not Applicable / Not Available.
- Prioritise disclosures supported by existing workbook schedules: trade receivables/payables ageing, inventory, borrowings, fixed assets/CWIP, related parties, ratios and statutory dues/reconciliation flags.
- Add promoter shareholding and other disclosures only after required source data and entity applicability are explicitly supplied.
- Keep Divisions I, II and III distinct; do not assume disclosure applicability from a company name or legal form.
- Verify current legal requirements against official MCA notifications and applicable Accounting Standards before enabling any statutory-facing rule. All legal rule packs require professional review and effective dates.

### P4.3 — Management analysis modules
- Budget vs actual and variance analysis.
- Cash, liquidity and cash forecasting using explicit assumptions and time buckets.
- Debt, repayment and covenant tracking from supplied facilities / repayment schedules.
- Inventory movement, ageing and efficiency using supplied inventory schedules.
- Segment / branch / product / customer profitability only where dimensions reconcile to the financial control totals.
- Operational and non-financial KPIs with unit, owner, period, source and definition.
- Tax/statutory balance and reconciliation dashboards using the existing GST/PF/ESIC/PT schedules.
- Management action tracker linked to evidence and reviewer decisions.
- Forecasts and scenarios must be labelled as estimates, expose assumptions and never be mixed with actuals.

### P4.4 — Unified report composition and exports
- Compose an executive/board summary and a detailed finance-team report from the same approved report-run context.
- Add editable Word and PowerPoint exports using existing or already-approved dependencies; preserve Excel/PDF outputs.
- Keep all outputs consistent in period, entity, currency, mapping version and calculation version.
- Mark drafts clearly and include assumptions, exceptions, missing schedules and review status.
- Do not add paid services, hosted dependencies or new packages without approval.

## Non-negotiable controls

- Preserve all Phase 3 mapping approval, source provenance and reviewer workflow safeguards.
- No silent balancing, journal creation, classification, legal applicability determination or data imputation.
- Missing, blank, zero, unavailable and not applicable remain distinct.
- Use Decimal for monetary arithmetic and explicit rounding.
- No automatic favourable/adverse, fraud, materiality or assurance conclusions.
- No client data, credentials, payroll identifiers or generated client reports in the public repository.
- No changes to `main`, merge, PR or deployment without explicit user approval.

## Acceptance criteria

1. A single report-run context identifies all source snapshots, period, profile, mapping/calculation versions and included schedules.
2. Cash flow, equity and OCI lines are calculated only when required source data exists; unsupported lines remain visibly unavailable.
3. Disclosure register records applicability, data requirements, source evidence, calculation and reviewer state.
4. Management modules reconcile to financial control totals where relevant and disclose non-reconciling dimensions.
5. Forecasts and scenarios are separated from historical actuals and retain their assumptions.
6. Word, PowerPoint, Excel and PDF outputs use the same report-run context and carry draft/review labels.
7. Automated tests cover missing schedules, blank-vs-zero, negative values, non-cash movements, period alignment, reconciliation differences, and source provenance.
8. Existing Phase 3 tests and workbook QA continue to pass.

## Scope boundaries

- Do not attempt every statutory disclosure in one unreviewed ruleset. Deliver disclosure coverage in documented, versioned increments.
- Do not reconstruct journals or transaction ledgers from a Trial Balance.
- Do not implement live accounting-system writeback or statutory filing.
- Do not make a report appear complete when required schedules are absent.
- The seven-column party-wise Debtor_Ageing and Creditor_Ageing contract remains locked and unchanged.
- Phase 4 begins with architecture and source-contract inspection; implementation order may be refined only when repository evidence shows a dependency or blocker.
