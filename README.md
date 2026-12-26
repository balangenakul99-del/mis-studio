# MIS Studio

A free-first, India-oriented management information system (MIS) reporting application. The first milestone focuses on Trial Balance ingestion, source-column mapping, validation and review exports.

## Current MVP

- Upload Excel (.xlsx/.xlsm) or CSV Trial Balance files.
- Select a worksheet and header row.
- Map account name/code, opening balances, period movements, closing balances, Note Grouping and Sub-note Grouping.
- Normalize numeric values and identify invalid amounts, blank account names, duplicate account names, missing note groupings and closing Trial Balance imbalance.
- Download normalized CSV and an Excel review workbook.

The application does not silently merge duplicate accounts, auto-balance a Trial Balance, or approve account classifications without review.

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

## Roadmap

1. Import and normalization
2. Validation and exception review
3. **Financial MIS engine** — source-preserving TB normalisation, canonical account taxonomy, audited mapping approval, draft statements, Schedule III Division I/II/III face layouts, comparative statements, ratios, rule-based commentary, and Excel/PDF exports.
4. Further reporting work — notes/disclosures, cash flow, statement of changes in equity, additional audit/MIS schedules, and Word/PowerPoint exports.

Phase 3 scope and delivery order: `docs/PHASE3_FINANCIAL_MIS_PLAN.md`. Current implementation and limitations: `docs/PHASE3_REPORTING.md`.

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
