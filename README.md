# MIS Studio

A free-first, India-oriented management information system (MIS) reporting application. The project is in Phase 4 development: a shared report-run engine that produces four draft management-report formats from the existing reviewed financial MIS model.

## Current capabilities

- Generate and validate the universal/custom Client Data Collection Workbook v1.3, including the conditional GST, PF, ESIC and PT schedules.
- Import client workbooks and inspect schedule availability, row provenance, validation findings and independently recomputed formula outputs.
- Normalize Trial Balances while retaining source rows, workbook hashes and integrity findings.
- Review canonical account classifications and Schedule III presentation mappings; approvals remain human-controlled and are retained in a local audit trail.
- Prepare draft Balance Sheet and Profit and Loss outputs, comparative analysis, ratios, rule-based commentary, exceptions and evidence/reviewer schedules.
- Generate Excel, PDF, editable Word and PowerPoint reports from one shared report-run snapshot.
- Select **Executive / board**, **Detailed finance team** or **Combined** report views. All four downloads retain the same report-run ID until report inputs change.

The application does not silently merge duplicate accounts, auto-balance a Trial Balance, create journals, or approve account classifications without review. Reports are drafts, not statutory filings or assurance conclusions.

## Run locally (Windows)

Use Python 3.11 or 3.12 in a virtual environment:

```bat
py -3.12 -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
streamlit run app.py
```

If the Python launcher does not have 3.12 installed, install a supported Python version or use the matching `py` command available on your computer.

## Data protection

- Never commit client Trial Balances, ledgers, credentials, API keys or generated client reports to GitHub.
- The repository is intended to contain application code and synthetic examples only.
- A Streamlit Community Cloud deployment processes uploaded files in a hosted environment. Do not use it for confidential client data until hosting, access, retention and security requirements have been assessed. Local execution is preferable for sensitive working papers.
- Entity profiles, mapping candidates, approvals and mapping audit history are stored in `data/mapping_workflow.sqlite3` (Git-ignored). Reviewer explanations, statuses and comments are stored in `data/review_workflow.sqlite3` (Git-ignored). Both databases remain local and persist across app restarts.
- Use **Switch reporting profile** to change the active profile; this does not delete stored data. Back up the `data/` folder securely. Do not put client databases in GitHub or shared/untrusted folders.
- The application does not provide user authentication, encryption-at-rest, multi-user access controls or a formal infrastructure-level retention/deletion guarantee. Local SQLite files are not a security boundary; restrict operating-system access and use approved encrypted storage/backups for confidential client data.

## Client workbook import preview (M2.4)

The Streamlit app includes a separate **Client Data Collection Workbook** workflow. Upload a generated v1.3 workbook and select **Validate and preview client workbook** to:

- verify schema metadata, included sheets and exact headings;
- review the entity profile and explicit schedule availability;
- inspect extracted row counts and source-row provenance;
- review blocking errors and warnings;
- inspect raw schedule rows and independently recomputed formula outputs.

This workflow does not modify the uploaded workbook. Client information remains in the running app session. If the user opts into account mapping, profile and mapping decisions are saved in the local ignored SQLite database and can be resumed in a later session. Do not use a public deployment for confidential client data.

## Project phases

1. **Phase 1 — Client workbook integration:** importer and v1.3 workbook are implemented; end-to-end acceptance remains to be completed.
2. **Phase 2 — Statutory analysis:** GST/GSTIN, PF, ESIC and PT analysis acceptance remains pending. Imported schedules and arithmetic checks must not be mistaken for compliance conclusions.
3. **Phase 3 — Financial MIS engine:** implemented on the feature branch, including source-preserving TB normalisation, human-approved taxonomy mappings, draft statements, Schedule III layouts, comparisons, ratios, commentary and reviewer evidence.
4. **Phase 4 — MIS reporting engine:** four formats and audience views are implemented on the feature branch; cross-format regression and Office-application compatibility checks remain in progress.
5. **Phase 5 — Finalisation:** integration acceptance, report customisation, client-wise data management and final review controls remain future work.

Phase 3 scope: `docs/PHASE3_FINANCIAL_MIS_PLAN.md`. Phase 4 scope and acceptance status: `docs/PHASE4_COMPLETE_MIS_REPORTING_PLAN.md`.

## Important limitation

This is a development-stage management reporting tool, not an accounting system, statutory filing utility, audit tool, assurance opinion or substitute for professional review. Statutory and regulatory rule packs require current source verification and entity-specific applicability review.


## Client Data Collection Workbook v1.3

The repository now includes:
- `PROJECT_CONTEXT.md` — durable product decisions and Codex instructions.
- `docs/CLIENT_DATA_COLLECTION_WORKBOOK_SPEC.md` — locked 24-sheet core workbook contract.
- `tools/generate_client_workbook.py` — universal and customised workbook generator.

Generate the universal 37-sheet workbook from the project root:

```bat
python tools\generate_client_workbook.py
```

Generate a customised workbook with selected schedules (mandatory sheets and control/guide sheets are retained automatically):

```bat
python tools\generate_client_workbook.py --mode custom --include-sheets Salary_Register,Debtor_Ageing,Creditor_Ageing,GST
```

The generator writes `MIS_Studio_Client_Data_Collection_v1.3.xlsx` by default. Custom mode writes `MIS_Studio_Client_Data_Collection_Custom_v1.3.xlsx`. Use `--output` to choose another path.

The workbook contains 37 client-facing sheets plus a hidden technical metadata sheet identifying schema/version and universal/custom mode. v1.3 adds 13 conditional GST, PF, ESIC and PT schedules with separate yellow input, grey check and audit columns. The applicability register is in Instructions!A8:C20, and the default matching tolerance is Instructions!C4. See `docs/STATUTORY_SCHEDULES_V1.3_USER_GUIDE.md` for the full schedule guide. Salary_Register v1.1 uses the detailed 58-column payroll layout, with independently recomputed Actual Gross, Gross Income, Gross Deduction and Net Amount. Debtor_Ageing and Creditor_Ageing use a seven-column party-wise layout; the five client-entered ageing buckets are checked against Closing Balance, with no invoice-level or date-based recalculation. Formula outputs are Excel formulas; the MIS importer independently recomputes them rather than trusting cached formula results. Payroll bank and statutory identifiers are confidential personal data; protect the workbook and share only through approved secure channels.


### Client workbook QA

Run the repeatable workbook and calculation checks from the project root:

```bat
python tools\qa_client_workbook.py
```

To check a specific workbook:

```bat
python tools\qa_client_workbook.py MIS_Studio_QA_Test.xlsx
```

The QA script verifies the required formula cells and independently tests salary, ageing boundaries, cash/bank sign conventions and other schedule arithmetic. It does not rely on Excel formula cached values.
