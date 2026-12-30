"""Duplicate detection. Flags matches for a human; never rejects anything."""
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.tables import Invoice
from app.services.verification import FAIL, PASS, REVIEW, Check


def classify(a: Invoice, b: Invoice) -> tuple[str, str] | None:
    """Return (kind, reason) if invoice b looks like a duplicate of invoice a."""
    if a.file_sha256 == b.file_sha256:
        return "exact", "the uploaded file is identical"

    def same(field: str) -> bool:
        value = getattr(a, field)
        return value is not None and value == getattr(b, field)

    vendor = same("vendor_name_norm") or same("vendor_tax_id_norm")
    number, day, amount = same("invoice_number_norm"), same("invoice_date"), same("grand_total")
    if vendor and number and day and amount and same("currency"):
        return "exact", "vendor, invoice number, date and amount all match"
    if vendor and number:
        return "potential", "vendor and invoice number match but date, amount or currency differ"
    if vendor and day and amount:
        return "potential", "vendor, date and amount match under a different invoice number"
    if vendor and same("invoice_number_fuzzy"):
        return "potential", "invoice numbers differ only by characters that scans often confuse"
    if number and day and amount:
        return "potential", "number, date and amount match under a different vendor name"
    return None


def find_duplicates(session: Session, invoice: Invoice) -> list[Check]:
    conditions = [Invoice.file_sha256 == invoice.file_sha256]
    for column in (Invoice.vendor_name_norm, Invoice.vendor_tax_id_norm,
                   Invoice.invoice_number_norm, Invoice.invoice_number_fuzzy):
        value = getattr(invoice, column.key)
        if value is not None:
            conditions.append(column == value)
    others = session.scalars(select(Invoice).where(Invoice.id != invoice.id, or_(*conditions))
                             .order_by(Invoice.created_at))
    checks = []
    for other in others:
        match = classify(invoice, other)
        if not match:
            continue
        kind, reason = match
        note = ""
        if other.payment_status == "paid":
            note = " WARNING: the matching invoice is recorded as PAID."
        elif other.approval_status == "approved":
            note = " The matching invoice is already APPROVED."
        checks.append(Check(
            f"DUPLICATE_{kind.upper()}", FAIL if kind == "exact" else REVIEW,
            f"{kind.capitalize()} duplicate of '{other.original_filename}': {reason}.{note}",
            other.id))
    return checks or [Check("DUPLICATE", PASS, "No duplicate found among stored invoices.")]
