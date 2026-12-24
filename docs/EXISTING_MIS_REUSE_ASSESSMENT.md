# Existing MIS / Accounting Software Reuse Assessment

Date: 2026-12-24
Target: MIS Studio Phase 3
Status: Research assessment — no production code changes recommended from this review

## Executive decision

Do not replace MIS Studio with either project and do not port their accounting engines wholesale.

Use:
- **ERPNext** as the primary reference for accounting/report architecture, fiscal-period handling, account hierarchies, financial statement presentation, and edge-case behaviour.
- **Hisaabo** as a secondary reference for India-first workflows, virtual double-entry derivation, fixed-point INR arithmetic, comparative reports, and API/report separation.
- **MIS Studio's own implementation** for client Trial Balance ingestion, source provenance, CA review, statutory schedules, mapping approvals, and management analysis.

The two external projects solve a different core problem: they are accounting systems deriving reports from transaction ledgers. MIS Studio is a review and management-reporting layer that imports existing client books / trial balances and supporting schedules. That difference matters.

## Repository comparison

### 1. Hisaabo

Repository: https://github.com/hisaabo/hisaabo
Reviewed revision: `1ef5a88c19061ae59a4b158d3ec548eb083b691d`

Relevant source:
- [Report router](https://github.com/hisaabo/hisaabo/blob/1ef5a88c19061ae59a4b158d3ec548eb083b691d/packages/api/src/routers/reports.ts)
- [Virtual ledger derivation](https://github.com/hisaabo/hisaabo/blob/1ef5a88c19061ae59a4b158d3ec548eb083b691d/packages/api/src/lib/derive-ledger.ts)
- [Money arithmetic](https://github.com/hisaabo/hisaabo/blob/1ef5a88c19061ae59a4b158d3ec548eb083b691d/packages/shared/src/money.ts)
- [Exact decimal helpers](https://github.com/hisaabo/hisaabo/blob/1ef5a88c19061ae59a4b158d3ec548eb083b691d/packages/shared/src/decimal.ts)

What is useful:
- Trial Balance aggregates debit and credit movements by account code and retains both sides, rather than displaying only a net figure.
- Reports are built from a shared virtual ledger derivation function; this avoids separate, inconsistent accounting rules for each report.
- P&L distinguishes credit-normal income from debit-normal expenses.
- Comparative Trial Balance and comparative P&L merge account codes across both periods and calculate movement.
- INR money helpers use integer paise / BigInt-backed decimal parsing to reduce floating-point errors.
- The source demonstrates an India-specific chart of accounts and GST-aware transaction logic.

Important limitations for MIS Studio:
- Hisaabo derives accounting entries from invoices, payments, expenses and journals. MIS Studio imports already-posted books / TB data; it does not own the client's source transactions.
- Its Trial Balance report uses a business CoA and ledger entries, not an imported TB with workbook-row provenance and mapping review.
- Its Balance Sheet implementation explicitly assumes no year-end closing entries and computes accumulated income/expense as net income. That assumption must not be imported into a CA MIS engine without a separate closing-entry model.
- Its ageing logic is invoice/due-date based and uses different buckets (current, 31–60, 61–90, 90+). MIS Studio's agreed party-wise seven-column ageing input is a different contract and must remain unchanged.
- Some report aggregation paths use JavaScript number / parseFloat arithmetic. Reuse the fixed-point principles, not every implementation detail.

Licence:
- Hisaabo uses the custom **O'Saasy License v1.0**, not a standard OSI-approved permissive licence.
- It expressly permits personal/internal business self-hosting and publishing/distribution with notices, but prohibits using the software or derivatives to offer a competing hosted/managed SaaS. It also describes building products that are not substantially similar hosted services.
- MIS Studio is currently local-first / self-hosted, but direct code reuse should still preserve the licence notice and be reviewed before any hosted offering or broader redistribution. Because its implementation is TypeScript/Drizzle and MIS Studio is Python/Streamlit, a port would also incur meaningful translation and testing work.
- Recommendation: use as an architectural and workflow reference; do not port the full report router or ledger engine.

### 2. ERPNext

Repository: https://github.com/frappe/erpnext
Licence: GPL-3.0
Relevant source:
- [Trial Balance](https://github.com/frappe/erpnext/blob/develop/erpnext/accounts/report/trial_balance/trial_balance.py)
- [Balance Sheet](https://github.com/frappe/erpnext/blob/develop/erpnext/accounts/report/balance_sheet/balance_sheet.py)
- [Financial statement helpers](https://github.com/frappe/erpnext/blob/develop/erpnext/accounts/report/financial_statements.py)

What is useful:
- Mature reporting structure around fiscal-year validation, date ranges and monthly / quarterly / half-yearly / yearly periods.
- Account hierarchy and root-type based grouping, with parent aggregation and zero-row filtering.
- Opening balance and previous-year closing checks are explicit.
- Balance Sheet separates assets, liabilities and equity and surfaces provisional profit/loss and unclosed prior-year differences rather than pretending the opening position is clean.
- Comparative / accumulated reporting and presentation-currency handling provide useful design patterns.
- Accounting dimensions and report filters show how source dimensions can be carried into analysis.

Important limitations for MIS Studio:
- ERPNext is a complete accounting/ERP application, not a small reporting library.
- Report code is tightly coupled to Frappe, its database/query builder, permissions, GL Entry, fiscal-year doctypes, company/account doctypes, and utility functions. Copying individual report files would not make them runnable in MIS Studio.
- Its account tree and posting model assume ERPNext's own ledger schema; MIS Studio must preserve imported source TB rows and map them through a separate approval layer.
- GPL-3.0 obligations apply to derivative code distributed to users. Do not copy or port ERPNext implementation code into MIS Studio unless the project owners intentionally accept the applicable GPL obligations and compatibility review.

Recommendation: use ERPNext as the strongest reference for accounting edge cases and statement architecture. Independently implement the relevant behaviour in MIS Studio against our own tested data contracts; do not copy source files.

## Reuse-versus-build decision matrix

| MIS Studio area | Decision | Reason |
|---|---|---|
| Trial Balance aggregation | Adapt design, implement against imported TB | Existing systems aggregate GL transactions; our source is imported TB and must retain row provenance |
| Account taxonomy / mapping | Keep MIS Studio governed mapping layer; use ERPNext account hierarchy and Hisaabo CoA as references | Need reviewable, entity-specific mapping; no automatic approval |
| P&L / Balance Sheet | Adapt ERPNext structure and validation ideas | Need period, opening-balance and statement reconciliation controls |
| Double-entry ledger derivation | Do not build now | MIS Studio receives already-posted TB; journal reconstruction is not needed for Phase 3 |
| INR calculations | Reuse principles; use Python Decimal already available | Avoid importing TypeScript BigInt utility or introducing a new dependency |
| Comparative reports | Adapt Hisaabo/ERPNext report patterns | Useful for period alignment, missing accounts and variance handling |
| Debtor/creditor ageing | Retain our agreed seven-column party-wise contract | External invoice ageing does not match the required input model |
| GST/PF/ESIC schedules | Keep our v1.3 implementation | Already tailored to CA review and source-workbook import |
| CA observations / evidence / approval | Build in MIS Studio | Neither external report engine supplies our required workbook provenance and CA sign-off workflow |
| Streamlit dashboard | Keep existing interface and improve incrementally | Replacing the UI stack would add migration cost without improving the core accounting logic |

## Recommended change to Phase 3

1. **Pause further expansion of the new mapping suggestion rules** until we compare them with a real anonymised sample of account names and the client's TB layout.
2. Keep the taxonomy/schema foundation as a proposal, not an assumed final chart of accounts.
3. Build a source-preserving TB normalisation layer first: raw account code/name, debit, credit, signed balance, source file/sheet/row, period, currency, and import validation.
4. Add explicit debit/credit convention handling and TB control totals before classification.
5. Use a governed mapping workflow with suggestions, manual overrides, approval history and effective dates.
6. Generate draft P&L / Balance Sheet only from approved mappings; surface unclassified and suspense balances and never auto-balance.
7. Add comparative periods and ratios after statement totals reconcile.
8. Preserve the seven-column ageing input contract exactly.

## Questions to resolve before copying any code

- Whether MIS Studio will remain local/self-hosted or ever become a hosted product.
- Whether the project intends to distribute under its current licence or change its licence.
- Whether actual source data is a signed balance, separate debit/credit columns, or both.
- Which accounting framework and presentation profile apply to each entity; never infer this from entity legal form.

## Sources reviewed

- Hisaabo repository and README: https://github.com/hisaabo/hisaabo
- Hisaabo O'Saasy licence: https://github.com/hisaabo/hisaabo/blob/main/LICENSE
- Hisaabo reports router, ledger derivation and money helpers linked above.
- ERPNext repository: https://github.com/frappe/erpnext
- ERPNext GPL-3.0 licence and accounting report sources linked above.

This assessment is an engineering reuse review, not a legal opinion. Confirm licence compatibility before incorporating third-party source code.
