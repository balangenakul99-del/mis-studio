# Audited Account Mapping Workflow

## Lifecycle

1. Import creates an account record and a non-approved mapping candidate.
2. Deterministic rules may suggest an economic-nature classification. The source account name and code remain unchanged.
3. A reviewer inspects the source account, balance sign, supporting records and classification.
4. Approval requires a named reviewer, a non-empty approval note and a reporting profile whose applicability has been confirmed.
5. Approval writes reviewer, review timestamp and note to the mapping, and appends an immutable-style before/after audit event.
6. Rejected mappings remain in the audit trail and are not sent to the statement builder.

## Hard controls

- Mapping creation cannot set status to Approved.
- Suspense / unidentified / migration classification is permanently excluded from approval.
- Unknown classifications are rejected.
- Reporting profile must belong to the selected entity.
- A mapping cannot be exported to statement generation unless its latest version is Approved and profile applicability is confirmed.
- Approval requires reviewer identity and a substantive note.
- Rejection requires reviewer identity and a reason.
- No source balance is modified.

## API

See `mis.mapping.workflow`:
- `create_mapping(...)`
- `approve_mapping(...)`
- `reject_mapping(...)`
- `list_mappings(...)`
- `approved_mappings_for_statements(...)`

The exported mapping dictionary uses the same account-key convention as the statement builder. This is a persistence and governance foundation; interactive Streamlit review is a subsequent integration step.
