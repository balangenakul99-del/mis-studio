# MIS Studio — Project Context

> This file is the durable working brief for ChatGPT, Codex and contributors. Read it before changing application code. Update it when an approved project decision changes.

## 1. Product objective

Build MIS Studio: a professional, India-first management information reporting application. It accepts a Trial Balance and supplementary financial/operational schedules, validates and classifies the data, calculates management metrics, and produces executive and detailed management reports with traceable supporting schedules.

MIS Studio is broader than a Trial Balance reformatting tool or statutory financial-statement generator. A Trial Balance supports core P&L, Balance Sheet and selected ratios; ageing, payroll, inventory, segment profitability, cash flow, tax reconciliations, forecasts and operational KPIs require supplementary schedules.

## 2. Non-negotiable constraints

- Local-first and free-first. Do not introduce paid APIs, subscriptions, hosted services or cloud dependencies without explicit approval.
- No live accounting-system writeback or statutory filing automation in the current scope.
- Never silently alter, balance, merge, classify or discard client data.
- Preserve source data, source row references and validation findings.
- Missing, blank, zero, not applicable and unavailable are distinct states.
- No client confidential data, credentials, PAN/GSTIN lists, payroll or customer/supplier schedules may be committed to the public GitHub repository. Use synthetic examples only.
- No AI-generated classification is part of the first deterministic mapping release.
- Do not claim an accounting, audit, assurance, credit-rating or legal conclusion.
- Build incrementally and test each stage. Do not claim a feature is tested until it has actually been run.

## 3. Target users and reporting scope

- Target entities: listed and unlisted companies, LLPs, partnership firms, sole proprietorships, trusts/societies/NPOs, co-operatives, statutory bodies and other entities.
- Industries: multi-industry core with sector-specific overlays.
- Reporting frequency: monthly, quarterly, half-yearly and annual.
- Report depth: executive/board-level and detailed finance-team reporting.
- India-first, informed by relevant international professional guidance.
- All report outputs must derive from one approved data snapshot and calculation engine.
- Commentary must be evidence-based, quantified and traceable; distinguish facts, calculations, estimates, forecasts, management explanations and hypotheses.
- Ratio thresholds must be configurable by industry/business model/risk appetite; do not hard-code universal thresholds.
- Financial health scores must disclose methodology and must not be represented as credit ratings or assurance opinions.
- Statutory reporting and internal MIS are distinct. Legal applicability must be effective-dated, entity-specific and reviewed by a qualified professional.

## 4. Research and blueprint baseline

The research and product blueprint have been documented in Notion:
- MIS Development — Project Master: https://app.notion.com/43ebb963ce9181a3b572c6d5b9e6dcb4
- Research & Professional References: https://app.notion.com/43ebb963ce918121a3cce979a9ee0f7c
- MIS Master Blueprint — Proposed Report Framework: https://app.notion.com/43ebb963ce918140b8e7f8a1b10a0c38

Research areas included ICAI management consultancy / business support guidance, IFAC reporting-process principles, the IFRS Foundation revised Management Commentary Practice Statement (June 2025; voluntary and not automatically mandatory in India), AICPA & CIMA non-financial KPI guidance, ICMAI and IMA management accounting frameworks, Companies Act 2013 Schedule III and amendments, and SEBI LODR requirements. Research is a product-design baseline, not a legal opinion or exhaustive compliance register. Recheck current MCA Gazette / SEBI sources and obtain professional review before shipping statutory compliance functionality.

## 5. The 24 management report modules

1. Executive summary and decisions required
2. Financial health dashboard
3. Key management indicators and trends
4. Priority observations and management action tracker
5. Revenue, gross profit and profitability
6. Expense composition and cost control
7. Comparative performance (MoM, QoQ, YoY, YTD)
8. Budget vs actual / variance
9. Balance Sheet analysis
10. Working capital and operating cycle
11. Cash flow, liquidity and cash forecasting
12. Debt, capital structure and repayment risk
13. Inventory and inventory efficiency
14. Receivables and collections
15. Payables and supplier funding
16. Product/branch/segment/customer profitability
17. Non-financial and operational KPIs
18. Financial risk and sensitivity
19. Tax/statutory balance and reconciliation flags
20. Accounting exceptions and red flags
21. Data quality, close controls and reporting integrity
22. Forecasts and scenario analysis
23. Recommendations/action plan
24. Outlook, conclusion and assumptions

## 6. Accounting framework and entity coverage decisions

- Support both Accounting Standards (AS) and Ind AS, as applicable.
- Support all entity types; legal form and accounting framework are separate dimensions.
- “Both” means the product supports AS and Ind AS where applicable. It does not mean an entity can freely choose its framework. Applicability is a controlled entity-level decision, effective-dated and professionally confirmed.
- For companies, support applicable Schedule III presentation profiles: Division I, Division II and Division III (applicable NBFCs), based on actual applicability.
- Non-company entities must not be forced into Schedule III. Use configurable presentation templates and the applicable accounting basis.
- Keep separate dimensions: economic nature; financial statement element; presentation classification; framework mapping; MIS classification; tax/compliance tags.

## 7. Mapping engine baseline

A detailed design is in `docs/MAPPING_ENGINE_DESIGN.md`. Core principles:
- Deterministic, explainable suggestions; human approval required.
- Suggestion priority: prior approved entity+account code; prior approved entity+normalised name; approved industry mapping; exact normalised name; account code/source group; keyword/phrase; fuzzy match; manual.
- Initial confidence bands: High >= 0.95, Medium 0.80–0.949, Low < 0.80. Confidence is review priority, not assurance. Even High remains Suggested until approved.
- Suspense, migration, opening-balance differences, rounding, unidentified accounts and ambiguous control/adjustment accounts are blocked from automatic approval.
- Preserve raw TB and source references. Manual overrides require reason. Mapping changes are versioned and auditable. Reuse prior approvals but flag changed account/profile context.
- Critical unresolved mappings block final statements; draft preview may be allowed with explicit warnings.
- SQLite is the initial local persistence layer.
- Do not automatically resolve suspense or infer legal framework applicability.

## 8. Client Data Collection Workbook — v1.3 contract

The client input workbook is a standardised data contract for the MIS import engine. It contains 37 client-facing sheets (24 original workbook sheets plus 13 statutory schedules), plus hidden technical metadata. The core sheet/column/formula/layout specification is in `docs/CLIENT_DATA_COLLECTION_WORKBOOK_SPEC.md`; the statutory schedule design and user guide are in `docs/STATUTORY_SCHEDULES_V1.3_DESIGN.md` and `docs/STATUTORY_SCHEDULES_V1.3_USER_GUIDE.md`.

### Delivery modes
1. Universal workbook: all 37 client-facing sheets included.
2. Customised workbook: generated from the universal master based on client entity type, industry and schedule applicability.

Both modes must use the same versioned schema, canonical sheet names and column definitions for any included schedule. A customised workbook must carry explicit metadata identifying the schema version and intentionally excluded schedules. A missing sheet must never be assumed to mean Not Applicable unless the workbook's configuration explicitly says so.

### Sheet status counts
- Mandatory: 4 sheets — Entity_Profile, Data_Availability, TB_Current, Cash_Bank.
- Conditional: 27 sheets — the 14 core conditional schedules plus GST_Books_Not_2B, GST_2B_Not_Books, GST_1_vs_3B, GST_Credit_Ledger, GST_2B_Amount_Mismatch, GST_RCM_Invoice, GST_RCM_Pending, GST_GSTIN_Master, PF_Contribution, PF_Short_NonDeduction, ESIC_Contribution, ESIC_Short_NonDeduction and PT_NonDeduction.
- Optional: 4 sheets — Budget_Forecast, Cash_Flow_Support, Segments, Operational_KPIs.
- Automatic: 1 sheet — Control_Totals.
- Instructions: 1 sheet — Instructions.
- Total: 37 client-facing sheets.

### Workbook layout contract
- Core register sheets: title row 1; note/instruction row 2; headings row 4; example row 5; actual data starts row 6. Importer MUST ignore row 5.
- Statutory GST/PF/ESIC/PT schedules: title row 1; note row 2; example marker row 4; headings row 6; actual data rows 7–306. Importer MUST ignore row 4 and grey check columns, and preserve the three audit columns separately.
- Form sheets (Entity_Profile, Data_Availability, Control_Totals): headings row 4; actual data starts row 5.
- Entity_Profile responses are in column B.
- Preserve sheet names and column headings exactly as defined in the workbook spec.
- Workbook must include template/schema version metadata.
- Formula cells should be protected from accidental overwriting where practical, but do not rely on sheet protection as a security boundary.
- Formulas must be prefilled sufficiently for practical client entry; Excel Table calculated-column behaviour may be used if it remains compatible with the importer.

### Formula and data safeguards
- v1.3 adds 13 conditional statutory schedules for GST, PF, ESIC and PT. Instructions!C4 is the default matching tolerance (10); Instructions!A8:C20 records applicability (Yes/No). A Review result is a prompt for examination, not an automatic violation. PF/ESIC due-date outputs are indicative and require checking current rules and notifications.
- Debtor_Ageing and Creditor_Ageing use the seven-column party-wise format: Name of the Party, Closing Balance, 0-45, 46-90, 91-180, 181-365, Remaining (Oldest). The five client-entered buckets must total Closing Balance; no date-based or invoice-level recalculation.
- Blank values must not be interpreted as zero unless the field definition explicitly says so. Formula blanks should remain blank when required inputs are missing.
- Preserve negative amounts and signs.
- No silent balancing or auto-reconciliation adjustments.
- Reconciliation differences remain visible.
- Formula results must be recalculated/verified by the importer or independently recomputed; do not trust cached workbook formula values alone.
- Keep source row / sheet provenance for imported data.
- Do not collect unnecessary sensitive personal data. Payroll should use Employee ID; avoid unnecessary government identifiers.
- Client workbooks are confidential. Do not upload them to public GitHub.

## 9. Existing MVP implementation

Current public repository: https://github.com/balangenakul99-del/mis-studio

Current known repository files:
- `app.py` — Streamlit MVP for Trial Balance upload, manual column mapping, numeric normalisation, validation, Note Grouping/Sub-note Grouping, control totals and downloadable review workbook.
- `requirements.txt`
- `.gitignore`
- `README.md`
- `sample_trial_balance.csv` — synthetic balanced sample only.
- `docs/MAPPING_ENGINE_DESIGN.md` — mapping-engine design.

Existing `app.py` behaviour:
- Upload Excel (.xlsx/.xlsm) or CSV, 25 MB cap.
- User selects worksheet and header row.
- Manual mapping for account name/code, opening/period/closing debit/credit, Note Grouping and Sub-note Grouping.
- Parses common amount formats with Decimal.
- Checks invalid numeric values, blank account names, duplicate account names, missing Note Grouping and closing TB imbalance.
- Does not merge duplicates, auto-balance or auto-classify Schedule III.
- Exports normalised CSV and an Excel review workbook.
- Profile fields are session-only; no persistent mapping database yet.
- Numeric parser currently records an error and substitutes zero for an invalid value in the preview. Do not treat that zero as valid; improve this by preserving raw value and blocking calculation when numeric errors exist.
- Opening/period movement-to-closing consistency checks are not yet implemented.
- No authentication or encryption-at-rest. Do not deploy with real client data until security, access control, retention and storage have been designed.

## 10. Technology and architecture

Free/local-first stack:
- Python (current user environment: Python 3.13.2; validate dependency compatibility)
- Streamlit
- Pandas
- OpenPyXL
- SQLite
- Plotly
- python-pptx, python-docx, ReportLab for future exports
- pytest

Preferred layering:
- Presentation: Streamlit pages/components
- Workflow/application services
- Domain models and calculation rules
- Ingestion and validation
- Mapping/taxonomy
- Reporting and exports
- Persistence (SQLite)

Use Decimal for financial calculations where appropriate. Keep raw source values and provenance. Avoid over-engineering and unnecessary dependencies.

## 11. Development roadmap and current priority

Previously planned stages:
- M1: canonical taxonomy/schema and SQLite mapping database.
- M2: deterministic suggestion engine.
- M3: mapping review/approval UI.
- M4: framework-specific presentation mappings.
- M5: sample tests and integration.

Workbook workstream:
1. Lock and document the 24-sheet core workbook contract.
2. Build universal Excel workbook generator.
3. Build customised workbook generator using the same schema.
4. Build workbook validator/importer that detects schema version, exact sheet names, row offsets, required sheets/columns, formula fields, data types and data quality.
5. Integrate supplementary schedules into one canonical data snapshot and reconciliation layer.
6. Add synthetic fixtures and automated tests.

Do not build the entire report engine before the workbook schema/import contract is stable.

## 12. Codex operating instructions

Before coding:
1. Read this file and `docs/CLIENT_DATA_COLLECTION_WORKBOOK_SPEC.md` and `docs/MAPPING_ENGINE_DESIGN.md`.
2. Inspect the actual repository and current working tree. Do not assume this context file is a substitute for inspecting code.
3. Report the intended files and implementation steps.
4. Preserve existing working TB import functionality.

When implementing:
- Make small, coherent changes.
- Keep universal and customised templates schema-compatible.
- Use exact sheet names and headers from the workbook specification.
- Add tests for row 5 exclusion, form/register row offsets, missing/extra sheets, missing columns, blank-vs-zero, formula recomputation, party-wise ageing bucket total validation, sign preservation and reconciliation differences.
- Do not use actual client information in fixtures.
- Do not silently change the specification; document proposed changes and ask before changing locked column names or semantics.
- Run tests and report actual commands/results. If unable to run, state that clearly.
- Never commit client data, secrets or generated client workbooks.


## 10. Phase 3 — Financial MIS Engine (active)

Approved development branch: `feature/phase3-financial-mis-engine`, created from `feature/gst-pf-esic-pt-schedules`. Do not merge into `main` without user approval.

The Phase 3 plan is in `docs/PHASE3_FINANCIAL_MIS_PLAN.md`. The first implementation slice (P3.1a) establishes the canonical economic-nature taxonomy and versioned SQLite persistence schema in `mis/mapping/`. It is deliberately separate from statutory presentation taxonomies. The existing `docs/MAPPING_ENGINE_DESIGN.md` remains the detailed mapping-engine design baseline.

Phase 3 controls: local/free-first; deterministic and explainable mapping only; suggestions remain Suggested until explicit approval; suspense and ambiguous balances require review; entity legal form and accounting framework remain separate; no automatic framework applicability, balancing or suspense resolution. Debtor/Creditor ageing remains exactly the seven-column party-wise schedule already specified above.

Phase 1 workbook integration testing is not yet confirmed clean. Phase 3 development should use synthetic fixtures until the client workbook import workflow is validated end-to-end. Never commit client data.
