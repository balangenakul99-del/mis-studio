# Phase 4 — Existing Reporting Interface Map

Branch: `feature/phase4-complete-mis-reporting`
Inspection baseline: Phase 3 head `4c18dfa82b7be5b93d9197126493183cd9f4f161`
Inspection updated: 2026-12-26

## Existing data path

1. `app.py` generates and downloads the v1.3 blank workbook.
2. `import_client_workbook()` validates the uploaded workbook and returns the client import result, including entity profile, schedule status, extracted schedules, independently recalculated schedules, audit records, findings and source workbook SHA-256.
3. `normalize_client_workbook_trial_balances()` creates current and optional comparative TB snapshots with source rows, source workbook hashes, normaliser status and findings.
4. `render_mapping_review()` obtains an explicitly confirmed reporting profile, human-reviewed/approved mappings and builds:
   - `FinancialStatements` via `build_financial_statements()`;
   - optional comparative statements via `build_comparative_statements()`;
   - ratios via `analyse_ratios()`;
   - rule-based commentary via `generate_commentary()`.
5. `build_report_frames()` converts these results into format-neutral pandas frames: Summary, Balance Sheet, Profit and Loss, Comparatives, Ratios, Commentary, Evidence & Review and Exceptions. The UI may append Schedule III Face.
6. `export_excel()` and `export_pdf()` render the frames into downloadable files.

## Reusable components and current gaps

| Area | Existing capability | Phase 4 gap |
|---|---|---|
| Import/provenance | v1.3 importer, source workbook SHA-256, source sheet/row refs, schedule status | No durable immutable report-run manifest tying all sources and versions together |
| Financial statements | Draft BS/P&L from approved mappings | Existing output must be reused; do not introduce a second calculation engine |
| Comparatives | Current vs immediately preceding supplied TB | No inferred missing periods; report must label absent comparisons |
| Ratios/commentary | Formula-labelled ratios and investigation prompts | Not a complete operational/sector KPI analysis layer |
| Evidence/review | Local SQLite reviewer decisions; source refs and review status | Export captures the current review snapshot in the shared report package |
| Excel | Existing multi-sheet Excel export | Enhance from shared report model; preserve current fields |
| PDF | Existing ReportLab PDF export | Enhance from shared report model; layout/long-table QA needed |
| Word | Dependency-free editable DOCX renderer in `mis/reporting/office.py`; exposed by `render_word()` | OOXML compatibility and content-consistency QA pending |
| PowerPoint | Dependency-free editable PPTX renderer in `mis/reporting/office.py`; provenance slides plus section slides, prioritised metric/evidence columns, dense tables split across slides | OOXML compatibility and content-consistency QA pending |
| Statutory analysis | Importer extracts schedules and recomputes supported arithmetic checks | Phase 2 analysis acceptance not evidenced; do not invent conclusions in reports |
| Streamlit integration | Financial reporting UI is inside `render_mapping_review()` | Add report generation from a single captured context/snapshot, not separate recalculations |

## Report-run context contract

P4.0 adds `mis.reporting.context.ReportRunContext`, a frozen standard-library dataclass. It records:
- entity and reporting period metadata;
- currency and confirmed presentation profile;
- source workbook SHA-256 and source snapshot identifiers;
- mapping profile/version and calculation version;
- included schedules, report view and timezone-aware generation timestamp.

The context is metadata only; it does not duplicate or mutate the validated source snapshot. Its stable SHA-256 run ID identifies the exact context and is not a security signature. `ReportPackage` binds the context to copied pandas section frames; renderers receive fresh copies so one renderer cannot mutate another renderer's data. Excel, PDF, Word and PowerPoint adapters now render from that same package. The package supports executive, detailed and combined views; executive view consistently limits all four formats to headline summary, comparative analysis, ratios, commentary and report-scope availability, while detailed/combined views retain the full schedule set. `build_report_frames()` also adds `Report Scope & Availability`, explicitly distinguishing included, partial, unavailable and not-generated areas (including statutory/tax, cash flow, segments, budgets and outlook).

## Gaps and guardrails

- The current Streamlit upload/import result is session-scoped. Do not imply durable snapshot retention.
- The mapping workflow stores local profile/mapping data; reviewer decisions are stored separately in a local SQLite database. Capture the selected profile and reviewer state consistently at report generation.
- Phase 1 integration acceptance and Phase 2 statutory analysis completion are not proven by this repository inspection. P4 can build against verified Phase 3 statements and synthetic fixtures, but unsupported statutory sections must say Not Available / Not Applicable with a reason.
- Existing Excel/PDF functions should be reused and adapted around the shared report model. Do not duplicate financial calculations in renderers.
- Word and PowerPoint require dependencies not currently listed in `requirements.txt`. The implementation must first evaluate available installed packages and standard-library alternatives; adding dependencies requires user approval.
- No actual client workbook, payroll identifier, client report or local database belongs in tests or GitHub.

## Immediate implementation sequence

1. Introduce and test the immutable report-run context (completed).
2. Build and test the format-neutral report package with renderer isolation (completed).
3. Add Excel and PDF adapters with a shared Report Run ID and metadata sheet/section (implemented).
4. Add standard-library Word and PowerPoint OOXML renderers and tests (implemented; Office application compatibility pending).
5. Wire Streamlit to render all four downloads from one report package (implemented).
6. Add cross-format value/period/source/review consistency tests and complete regression QA (in progress); audience-view filtering is implemented and covered by package tests.
