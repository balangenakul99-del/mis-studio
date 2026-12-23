"""Canonical schema definitions for MIS Studio v1.3 statutory schedules.

The generator and importer share these definitions so client-input, check, and
audit columns cannot silently drift apart.
"""
from __future__ import annotations

AUDIT_FIELDS = ("Auditor's Observation", "Auditee's Comment", "Status")

INVOICE = ("Invoice Date", "Party Name", "GSTIN", "Invoice No.")
TAXES = ("Taxable Value", "IGST", "CGST", "SGST")
EMPLOYEE = ("Salary Month", "Employee Name", "Gross Amount", "Type (Non-deduction/Short deduction)")

# Each entry is (client input columns, check columns, explanatory note).
STATUTORY_SHEETS = {
    "GST_Books_Not_2B": (
        INVOICE + TAXES,
        ("GSTIN check: length is 15",),
        "Invoices recorded in books but not appearing in GSTR-2B. Review the reason; this is not automatically an ITC disallowance.",
    ),
    "GST_2B_Not_Books": (
        INVOICE + TAXES,
        ("GSTIN check: length is 15",),
        "Invoices appearing in GSTR-2B but not recorded in books. Review booking and period differences.",
    ),
    "GST_1_vs_3B": (
        ("Month",) + tuple(f"{return_name} {tax}" for return_name in ("GSTR-1", "GSTR-3B") for tax in ("IGST", "CGST", "SGST")),
        ("Difference: total GSTR-1 less total GSTR-3B", "Check: Review if above tolerance"),
        "Compare return totals. Review flags are not statutory violation conclusions.",
    ),
    "GST_Credit_Ledger": (
        ("Month", "Source (Portal/Books)", "Tax Head (IGST/CGST/SGST)", "Opening", "Addition", "Utilisation"),
        ("Closing = Opening + Addition - Utilisation", "Books less Portal closing (on Books rows)"),
        "Enter portal and books balances separately for each month and tax head.",
    ),
    "GST_2B_Amount_Mismatch": (
        INVOICE + tuple(f"{source} {field}" for source in ("Books", "Portal") for field in ("Invoice Value", "CGST", "SGST", "IGST")),
        ("GST difference: books tax less portal tax", "Check: Review if above tolerance"),
        "Compare invoice values and tax amounts between books and GSTR-2B.",
    ),
    "GST_RCM_Invoice": (
        INVOICE + ("Invoice Value",),
        ("GSTIN check: length is 15",),
        "Record invoices subject to reverse-charge review.",
    ),
    "GST_RCM_Pending": (
        ("Invoice Date", "Party / Ledger Name", "Invoice No.", "Gross Total"),
        (),
        "Record reverse-charge items pending accounting in books.",
    ),
    "GST_GSTIN_Master": (
        ("Party Name", "Wrong GSTIN (blank if missing)", "Correct GSTIN"),
        ("Check: length, missing in master, or PAN (characters 3-12) differs",),
        "Record incorrect or missing GSTIN master details for correction.",
    ),
    "PF_Contribution": (
        ("Wage Month", "Employee Contribution", "Employer Contribution", "Admin Charges", "Challan Amount", "Date of Payment"),
        ("Due Date: 15th of following month", "Challan difference", "Payment check: on time/late/not paid"),
        "Monthly PF contribution and challan reconciliation. Due-date output is indicative and requires review.",
    ),
    "ESIC_Contribution": (
        ("Wage Month", "Employee Contribution", "Employer Contribution", "Challan Amount", "Date of Payment"),
        ("Due Date: 15th of following month", "Challan difference", "Payment check: on time/late/not paid"),
        "Monthly ESIC contribution and challan reconciliation. Due-date output is indicative and requires review.",
    ),
    "ESIC_Short_NonDeduction": (
        EMPLOYEE,
        (),
        "Record employee-wise ESIC short-deduction or non-deduction observations.",
    ),
    "PF_Short_NonDeduction": (
        EMPLOYEE,
        (),
        "Record employee-wise PF short-deduction or non-deduction observations.",
    ),
    "PT_NonDeduction": (
        ("Salary Month", "Employee Name", "PT Amount Not Deducted"),
        (),
        "Record employee-wise Professional Tax non-deduction observations.",
    ),
}


def statutory_headers(sheet_name: str) -> tuple[str, ...]:
    """Return exact client-input, check, and audit headings for a statutory sheet."""
    inputs, checks, _note = STATUTORY_SHEETS[sheet_name]
    return inputs + checks + AUDIT_FIELDS


def statutory_input_headers(sheet_name: str) -> tuple[str, ...]:
    """Return only yellow client-input headings."""
    return STATUTORY_SHEETS[sheet_name][0]


def statutory_check_headers(sheet_name: str) -> tuple[str, ...]:
    """Return only grey formula/check headings."""
    return STATUTORY_SHEETS[sheet_name][1]
