# Streamlit account mapping and draft statements

## Workflow

1. Upload and validate the v1.3 client workbook.
2. The current-period Trial Balance must pass the normaliser with status **Ready**. Review or incomplete snapshots cannot enter mapping.
3. Confirm entity type, accounting framework, presentation profile, currency label, financial-year start, entity name and reviewer. Division I is paired with the Accounting Standards framework; Division II with Ind AS; Division III requires an Ind AS NBFC. The app does not infer applicability from the workbook.
4. Review the deterministic suggestion for every ledger. Select a classification or leave it unclassified for manual follow-up. Suspense, migration, rounding and unidentified balances remain blocked.
5. For Schedule III, select a face line and current/non-current status where applicable, plus note grouping. Save classification changes with a reviewer identity and substantive reason. These changes are written to the mapping audit trail.
6. Approve each mapping individually with reviewer identity and a review note. Only approved mappings feed the draft Balance Sheet and Statement of Profit and Loss.
7. Upload the immediately preceding-period TB for comparatives. If no comparative is provided, the Schedule III exception for first financial statements after incorporation must be explicitly confirmed.
8. Inspect exceptions, Schedule III face lines, ratios, commentary and the Balance Sheet difference. No balancing plug is inserted.

## Data handling

- The uploaded workbook is not modified.
- Mapping data is created only after the user opts in and confirms a reporting profile.
- The SQLite database is created under a Python temporary directory associated with the active Streamlit session. It is not a permanent application database or shared repository database.
- Use **Reset and delete session mapping data** to remove the temporary database and restart mapping.
- Do not use a shared/public deployment for confidential client data until deployment access controls, retention, and infrastructure have been independently reviewed. A temporary directory is not a substitute for a formal data-protection design.

## Current limitations

- This is a draft classification and statement preview, not a statutory financial statement generator or audit conclusion.
- The Schedule III face layouts cover the major face lines only; full note disclosures, statement of changes in equity, cash flow, CARO and all statutory/regulatory disclosure requirements are not automated.
- Amounts are not currency-converted or Schedule III-rounded; the selected currency is a display label and source precision is retained.
- Comparative reporting requires a Ready immediately preceding-period TB and uses the same approved mapping profile.
- Ratios are limited to the defined formulas in `docs/PHASE3_REPORTING.md`; unsupported ratios are marked unavailable.
- Analytical commentary is threshold-based and does not infer causes or favourable/adverse outcomes.
- No automatic journal, reclassification, or balancing entry is posted.
