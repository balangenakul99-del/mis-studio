# MIS Studio

A free-first, India-oriented management information system (MIS) reporting application. The first milestone focuses on Trial Balance ingestion, source-column mapping, validation and review exports.

## Current MVP

- Upload Excel (.xlsx/.xlsm) or CSV Trial Balance files.
- Select a worksheet and header row.
- Map account name/code, opening balances, period movements, closing balances, Note Grouping and Sub-note Grouping.
- Normalize numeric values and identify invalid amounts, blank account names, duplicate account names, missing note groupings and closing Trial Balance imbalance.
- Download normalized CSV and an Excel review workbook.

The application does not silently merge duplicate accounts, auto-balance a Trial Balance, or assign Schedule III classifications without review.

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
- The current MVP does not provide user authentication, encryption-at-rest, multi-user isolation, persistent storage or a formal retention/deletion workflow.

## Roadmap

1. Import and normalization (current)
2. Validation and exception review
3. Versioned account mapping and approval
4. P&L and Balance Sheet generation
5. KPI and comparative analysis
6. Report review and exports (Excel, Word, PowerPoint and PDF)

## Important limitation

This is a development-stage management reporting tool, not an accounting system, statutory filing utility, audit tool, assurance opinion or substitute for professional review. Statutory and regulatory rule packs require current source verification and entity-specific applicability review.
