# Phase 3.3 — Schedule III, Comparative Reporting, Ratios and Exports

Status: implemented as a draft reporting layer on the Phase 3 financial statement engine.

## 1. Schedule III presentation profiles

The Streamlit profile requires explicit entity type, accounting framework and presentation profile:

| Profile | Intended scope |
|---|---|
| Division I | Companies applying Companies (Accounting Standards) Rules, 2006 |
| Division II | Companies applying Companies (Indian Accounting Standards) Rules, 2015 |
| Division III | NBFCs whose financial statements are drawn up under Ind AS |
| Management MIS | Internal reporting layout; not a Schedule III statutory presentation |

The app validates the framework/division pairing and requires NBFC + Ind AS for Division III. Division I can be selected for an NBFC applying the Accounting Standards framework, subject to professional confirmation.

Each account mapping requires a human-selected face line. The line choices are narrowed by the selected economic-nature classification. Current/non-current is separately selected through the corresponding Schedule III line for Divisions I and II; the application does not infer maturity from account names. Division III follows its NBFC financial/non-financial presentation groups.

The face preview displays the selected line, reviewed note grouping, current-period amount, comparative amount (if available), and control subtotals. Current-period profit/loss is displayed as a separate presentation-only component of equity so the face total can reconcile to the trial balance; no journal or balancing adjustment is posted.

## 2. Comparative financial statements

The current and immediately preceding Trial Balance snapshots must each pass the normaliser with **Ready** status. The same approved mapping profile is applied to both periods. Line comparisons are matched by statement, classification, face line, note/sub-note grouping and current/non-current split.

For each line, the engine calculates:
- Current-period amount
- Previous-period amount
- Absolute variance
- Percentage variance, only where the previous-period amount is non-zero

It does not silently map newly appearing or differently coded prior-period accounts. Unmapped comparative accounts remain exceptions. If the comparative TB is absent or not Ready, comparative statements and average-balance ratios are withheld. For Schedule III, the user must confirm the first-financial-statements-after-incorporation exception where no comparative period is supplied; otherwise the output carries an explicit missing-comparative warning.

## 3. Ratios and KPIs

The initial ratio set is intentionally limited to data that can be supported by approved TB classifications:

- Net profit margin
- Debt–equity ratio (classified borrowings divided by equity including current-period result)
- Return on assets (using average total assets; requires both periods)
- Asset turnover (using average total assets; requires both periods)
- Interest coverage (available only where income-tax expense is separately mapped)
- Current ratio (requires every asset/liability line to have a reviewed current/non-current split)
- Net working capital (same split requirement)
- Total expenses to revenue

Ratios are suppressed when mapping exceptions remain. Zero denominators and missing required inputs return “Not available”, not zero. No industry benchmark or favourable/adverse conclusion is assumed.

## 4. Rule-based analytical commentary

The commentary engine flags:
- Statement line movements meeting a 10% absolute comparative variance threshold;
- New current-period balances where the comparative amount is nil;
- Ratio movements greater than 0.05 units; currency KPIs use a threshold of the greater of one unit of the selected source currency or 5% of the comparative value.

The wording asks the reviewer to investigate the movement. It does not infer causation, materiality, fraud, financial distress or whether a movement is favourable. The thresholds are transparent software defaults, not accounting or audit materiality.

## 5. Report exports

The app provides:
- Excel workbook with Summary, Balance Sheet, Profit and Loss, Comparatives, Ratios, Commentary, Exceptions and (where applicable) Schedule III Face sheets.
- PDF report containing the same available reporting sections.

Exports are marked **DRAFT — NOT FOR FILING OR SIGN-OFF**. Amounts are not converted between currencies; the selected currency is a display label. No automatic Schedule III rounding is applied; source precision is retained. The output does not generate other comprehensive income (OCI) or total comprehensive income, a cash flow statement, statement of changes in equity, complete statutory notes, CARO disclosures, promoter shareholding disclosures, ageing schedules or the full set of 2021 Schedule III amendment disclosures. Those require additional source schedules and applicability checks.

## 6. Important scope and professional review

This is not a complete statutory financial statement generator. The face layouts are a first-pass structured presentation of the major Schedule III headings, not a full reproduction of every note/disclosure requirement. The user must review the applicable Accounting Standards, regulator-specific rules, industry-specific presentation, current/non-current basis, note references, rounding policy, materiality, and all Schedule III disclosures before use.

The Schedule III disclosure requirements are additional to the applicable Accounting Standards. Comparatives are generally required for the immediately preceding reporting period except for the first financial statements laid before the company after incorporation. The NBFC Division III has its own financial/non-financial asset and liability presentation and additional NBFC disclosures.

## 7. Official source basis

1. India Code — Companies Act, 2013, Schedule III (Divisions I, II and III): https://www.indiacode.nic.in/bitstream/123456789/2114/5/A2013-18.pdf
2. Ministry of Corporate Affairs — G.S.R. 207(E), 24 March 2021, Schedule III amendment effective 1 April 2021: https://www.mca.gov.in/Ministry/pdf/ScheduleIIIAmendmentNotification_24032021.pdf
3. Ministry of Corporate Affairs — Companies Act portal and notified Act/rules: https://www.mca.gov.in/content/mca/global/en/acts-rules/companies-act.html

The software does not determine whether a company is required to apply Ind AS, AS or a sector-specific framework. That applicability is a user-confirmed professional decision and must be checked against current law and notifications.
