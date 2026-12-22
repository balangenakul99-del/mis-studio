# MIS Studio — Account Mapping Engine Design

**Status:** Design baseline v1.0  
**Scope:** Multi-framework, multi-entity account classification  
**Decision:** Support both Indian Accounting Standards (Ind AS) and Accounting Standards (AS), plus non-company entity profiles.  
**Important:** This design is an MIS product architecture, not a legal opinion or a substitute for entity-specific professional review.

## 1. Design objective

Build a reusable mapping engine that converts imported ledger / Trial Balance accounts into a governed, reviewable classification model. The engine must support financial statement presentation, note and sub-note grouping, and management reporting without hardcoding one Schedule III format into the ledger import process.

The same ledger can have:
- one stable economic classification;
- one or more framework-specific financial-statement mappings;
- separate management-reporting classifications;
- effective-dated, approved mapping versions.

No account is silently auto-approved. Suggestions are reviewable; approval is explicit and auditable.

## 2. Key architectural principle: separate the dimensions

Do not store every meaning in a single `Note Grouping` field. Use distinct dimensions:

1. **Economic nature** — what the account represents (e.g. land, trade receivable, employee benefit expense).
2. **Financial statement element** — asset, liability, equity, income, expense, contra-account, clearing / suspense.
3. **Presentation classification** — current / non-current, operating / investing / financing, and other presentation attributes where relevant.
4. **Framework mapping** — statement, line item, note group and sub-note group under a selected reporting profile.
5. **MIS classification** — revenue stream, cost centre/function, direct/indirect cost, working-capital category, cash-flow category, KPI family, etc.
6. **Tax and compliance tags** — GST, TDS, income-tax, payroll, statutory dues and reconciliation relevance. These tags do not themselves determine accounting presentation.

A ledger may carry multiple tags. For example, GST Input CGST is generally a tax-related receivable / credit subject to recoverability and set-off analysis; it should not be classified as an expense merely because it is a GST account.

## 3. Entity and reporting profile selection

Entity legal form and accounting framework must be selected separately.

### 3.1 Entity legal forms

Initial entity profile options:
- Company incorporated under Companies Act, 2013;
- LLP;
- Partnership firm;
- Sole proprietorship;
- Trust / society / Section 8 or other not-for-profit entity;
- Co-operative or other statutory entity;
- Other / custom.

### 3.2 Reporting profiles

The profile selector must be conditional on legal form, applicable law, size / listing / regulatory status, and user-confirmed accounting basis.

Company profiles may include:
- Companies (Accounting Standards) Rules / Schedule III Division I, where applicable;
- Ind AS / Schedule III Division II, where applicable;
- Ind AS / Schedule III Division III for applicable NBFCs;
- other company-specific statutory presentation overlays, where applicable.

Non-company profiles must not be forced into Schedule III. Provide configurable presentation templates for LLPs, firms, proprietorships, trusts and other entities, with applicable accounting basis and presentation requirements confirmed by the user / professional reviewer.

**Important:** “Both” means the product supports both AS and Ind AS across eligible entities. It does not mean a company can freely choose either framework. Applicability is a controlled entity-level decision, supported by effective-dated rules and reviewer confirmation.

### 3.3 Entity profile fields

At minimum:
- legal name and entity type;
- jurisdiction;
- incorporation / constitution date;
- industry and sub-industry;
- listed status and securities / exchange details, if applicable;
- regulatory category (e.g. NBFC, bank, insurer, etc.);
- paid-up capital and turnover / other applicability indicators where relevant;
- accounting framework and Schedule III division, if applicable;
- financial year and reporting period;
- functional / presentation currency;
- framework effective date and profile version;
- reviewer confirmation and supporting notes.

Applicability should be assessed by a separate rule pack. The mapping engine must not infer Ind AS eligibility solely from account names or company size.

## 4. Canonical mapping data model

### 4.1 Account master
- account_id (internal stable ID);
- source_account_code;
- source_account_name;
- normalized_account_name;
- source_group / parent group;
- entity_id;
- source_system and source_file reference;
- first_seen_period / last_seen_period;
- active status.

### 4.2 Canonical classification
- economic_nature_code;
- financial_statement_element;
- normal_balance (debit / credit / variable);
- contra_account flag;
- monetary / non-monetary flag where relevant;
- current_noncurrent_rule (fixed / maturity-driven / reviewer-required);
- operating_investing_financing classification where relevant;
- function / nature-of-expense classification;
- cash_flow_treatment;
- working_capital_category;
- tax / compliance tags;
- requires_supplementary_data flag;
- classification rationale.

### 4.3 Framework mapping
- reporting_profile_id;
- framework and division;
- statement (Balance Sheet / Statement of Profit and Loss / cash flow / other);
- primary line item;
- note_grouping;
- sub_note_grouping;
- current / non-current bucket;
- presentation sign convention;
- disclosure attributes;
- applicability conditions;
- effective_from and effective_to;
- source reference / rule identifier;
- reviewer status.

### 4.4 Governance and audit
- mapping_status: Suggested, Needs Review, Approved, Rejected, Superseded;
- confidence_score and confidence_band;
- suggestion_method and rule_id;
- reviewer, reviewed_at, approval_note;
- mapping_version;
- previous_mapping_id;
- change_reason;
- audit event / timestamp.

Use SQLite initially for local persistence. Keep the schema portable so the storage layer can later move to another database without changing classification logic.

## 5. Suggestion and confidence engine

Use a deterministic, explainable rule sequence before considering any AI feature:

1. Previously approved mapping for the same entity and same account code;
2. Previously approved mapping for the same entity and normalized account name;
3. Approved industry mapping;
4. Exact normalized-name rule;
5. Account code / source group rule;
6. Keyword and phrase rule;
7. Fuzzy match against approved account dictionary;
8. Manual classification.

Every suggestion must show why it was proposed and which rule produced it. A confidence score is a review-priority indicator, not statistical assurance.

Suggested confidence bands:
- High (>= 0.95): exact approved dictionary / stable account-code match;
- Medium (0.80–0.949): strong phrase or industry rule;
- Low (< 0.80): ambiguous, fuzzy or incomplete evidence.

These thresholds are initial product defaults and must be configurable. Even High confidence remains Suggested until a reviewer approves it. Conflicting rules, framework ambiguity, or missing supporting attributes must downgrade confidence or force Needs Review.

## 6. Mandatory review cases

Never auto-approve:
- suspense, migration, opening balance, difference, rounding or unidentified accounts;
- accounts with ambiguous names (e.g. “Other”, “General”, “Control”, “Adjustment”);
- current / non-current classification that depends on maturity, operating cycle, enforceable right or settlement facts not in the TB;
- provisions and contingent-liability related accounts without supporting schedules;
- tax balances where recoverability, set-off, ageing or jurisdiction facts are missing;
- lease balances requiring current / non-current split or supporting lease schedule;
- related-party balances without counterparty data;
- exceptional / prior-period items without reviewer confirmation;
- accounts whose sign / balance conflicts with expected nature;
- framework or legal applicability not confirmed.

The supplied sample account **“Opening Balance / Migration Suspense — review required”** must remain blocked from ordinary statement mapping until reconciled and approved. It must not be pushed automatically to expense, income, retained earnings or another balancing line.

## 7. Note and sub-note taxonomy

Store note and sub-note values in framework-specific, effective-dated taxonomies. Do not use one universal list for all entities.

Examples (illustrative; exact labels and disclosures depend on applicable profile):
- Property, Plant and Equipment → Land / Buildings / Plant and Machinery / Furniture and Fixtures / Vehicles / Capital Work-in-Progress;
- Intangible Assets → Software / Other Intangible Assets / Intangible Assets Under Development;
- Inventories → Raw Materials / Work-in-Progress / Finished Goods / Stock-in-Trade / Stores and Spares;
- Trade Receivables → Secured / Unsecured, considered good / credit-impaired or other applicable disclosure buckets;
- Cash and Cash Equivalents → Cash on Hand / Balances with Banks;
- Borrowings → Term Loans / Working Capital Facilities / Lease Liabilities where applicable;
- Revenue from Operations → Sale of Products / Sale of Services / Other Operating Revenue, as relevant;
- Employee Benefits Expense → Salaries / Contributions / Gratuity / Leave Benefits / Other Benefits.

The taxonomy must be validated against the selected legal and accounting profile before release. Labels above are not a complete statutory note disclosure checklist.

## 8. Mapping workflow in the application

1. Import and preserve the raw TB unchanged.
2. Confirm entity legal form, reporting period and reporting profile.
3. Normalize account codes and names without overwriting source values.
4. Run deterministic suggestions.
5. Show a review grid with source account, proposed economic nature, statement element, note, sub-note, confidence, reason and status.
6. Allow filtering by unmapped / low confidence / conflicts / mandatory review.
7. Allow bulk approval only for selected non-blocked rows with a visible preview.
8. Require a reason for manual overrides and changes to previously approved mappings.
9. Save an immutable mapping version for the reporting run.
10. Reuse prior approved mappings in future periods, while flagging changed names, codes, balances or profile versions.
11. Export mapping register and unresolved items to Excel.
12. Block final financial statement generation where critical mappings remain unresolved; permit a clearly labelled draft preview if safe.

## 9. User interface requirements

Proposed pages / tabs:
- **Entity & Framework Setup** — legal form, framework, applicability confirmations.
- **Mapping Review** — searchable and filterable mapping grid.
- **Account Detail** — source evidence, rule explanation, mapping history and supporting data requirements.
- **Taxonomy Manager** — controlled note / sub-note and economic-nature dictionaries.
- **Mapping Exceptions** — suspense, conflicts, missing evidence, unusual balances.
- **Approval & History** — reviewer, timestamps, versions and change log.

Display separate status counts: Approved, Suggested, Needs Review, Blocked, Unmapped. Do not present warnings as errors unless they block a specific downstream calculation.

## 10. Downstream MIS use

The canonical classification should power:
- P&L and Balance Sheet grouping;
- working capital and liquidity analysis;
- revenue / cost / function analysis;
- debt and finance-cost analysis;
- tax and statutory reconciliation flags;
- cash-flow classification (with supporting movement data);
- KPI calculations and management commentary.

A TB alone does not provide receivable ageing, inventory ageing, maturity analysis, segment profitability, cash flow movements or operational KPIs. The mapping model must flag required supplementary schedules rather than fabricate these values.

## 11. Build sequence

**M1 — Taxonomy and schema**
- Define canonical economic-nature dictionary;
- define entity types and reporting profile model;
- create SQLite schema and migration version.

**M2 — Deterministic suggestion rules**
- implement exact / phrase / code / prior-approved rules;
- return reason, confidence and review status;
- implement hard-block rules for suspense and ambiguous accounts.

**M3 — Review and approval UI**
- build review grid, filters, account detail and manual override;
- persist approved mappings and history.

**M4 — Framework-specific presentation**
- create separate AS / Ind AS / Division I / II / III and non-company profile taxonomies as applicable;
- map canonical classifications into note and sub-note presentation.

**M5 — Tests and controlled sample**
- test the 154-account sample;
- test ambiguous names, unusual balances, contra accounts, current/non-current splits and suspense;
- verify no silent approval or auto-balancing.

## 12. Acceptance criteria

The mapping engine is ready for first release only when:
- legal form and reporting profile are separate selections;
- AS and Ind AS profiles are independently represented;
- non-company entities are not forced into Schedule III;
- every suggestion includes an explanation and traceable rule;
- no suggestion is silently approved;
- suspense / migration accounts remain blocked pending review;
- manual edits are versioned and auditable;
- previous approvals can be reused safely;
- unresolved mappings are visible and exportable;
- financial statements cannot silently absorb unmapped balances;
- automated tests cover normal, ambiguous and exception accounts.

## 13. Explicit exclusions from this phase

- AI-generated or opaque classifications;
- automatic legal determination of Ind AS applicability;
- statutory filing generation;
- automatic reconciliation or balancing entries;
- automatic resolution of suspense accounts;
- full disclosure checklist for every regulator / industry;
- cloud collaboration and multi-user permissions.

These may be considered later after the deterministic local workflow is reliable and professionally reviewed.
