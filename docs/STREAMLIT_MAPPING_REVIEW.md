# Streamlit account mapping and draft statements

## Workflow

1. Upload and validate the v1.3 client workbook.
2. The current-period Trial Balance must pass the normaliser with status **Ready**. Review or incomplete snapshots cannot enter mapping.
3. Confirm the accounting framework, presentation profile, currency, financial-year start, entity name and reviewer. The app does not infer Schedule III division or framework from the workbook.
4. Review the deterministic suggestion for every ledger. Select a classification or leave it unclassified for manual follow-up. Suspense, migration, rounding and unidentified balances remain blocked.
5. Create candidates, then save classification changes with a reviewer identity and substantive reason. These changes are written to the mapping audit trail.
6. Approve each mapping individually with reviewer identity and a review note. Only approved mappings feed the draft Balance Sheet and Statement of Profit and Loss.
7. Inspect all exceptions and the Balance Sheet difference. No balancing plug is inserted.

## Data handling

- The uploaded workbook is not modified.
- Mapping data is created only after the user opts in and confirms a reporting profile.
- The SQLite database is created under a Python temporary directory associated with the active Streamlit session. It is not a permanent application database or shared repository database.
- Use **Reset and delete session mapping data** to remove the temporary database and restart mapping.
- Do not use a shared/public deployment for confidential client data until deployment access controls, retention, and infrastructure have been independently reviewed. A temporary directory is not a substitute for a formal data-protection design.

## Current limitations

- This is a draft classification and statement preview, not a statutory financial statement generator or audit conclusion.
- Framework/presentation selection is explicit, but profile-specific Schedule III note disclosures, current/non-current classification, supplementary schedules and statutory validation are not yet implemented.
- Classification suggestions are deterministic hints only. Reviewers remain responsible for checking ledgers, supporting schedules, agreements and underlying evidence.
- Comparative financial statement generation is not yet included in this UI.
- Account-level note groups and sub-note groups are not yet editable in this UI.
- No automatic journal, reclassification, or balancing entry is posted.
