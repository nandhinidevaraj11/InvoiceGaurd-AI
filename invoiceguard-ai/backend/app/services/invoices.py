"""Business rules for the invoice life cycle. Routes stay thin."""
import hashlib
import logging
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.database.session import lock_duplicates
from app.models.tables import Invoice, LineItem, ReviewHistory, VerificationResult
from app.schemas.invoice import Detail, InvoiceData, InvoiceUpdate, Result
from app.services import duplicates, verification
from app.utils import normalize
from app.utils.files import validate_upload

log = logging.getLogger("invoiceguard")
STALE_AFTER = timedelta(minutes=5)


def get(session: Session, invoice_id: uuid.UUID, for_update: bool = False) -> Invoice:
    query = select(Invoice).where(Invoice.id == invoice_id)
    if for_update:
        query = query.with_for_update().execution_options(populate_existing=True)
    invoice = session.scalar(query)
    if not invoice:
        raise AppError(404, "Invoice not found.")
    return invoice


def detail(session: Session, invoice: Invoice) -> Detail:
    session.refresh(invoice)
    results = session.scalars(select(VerificationResult).where(
        VerificationResult.invoice_id == invoice.id,
        VerificationResult.run_id == invoice.latest_run_id)).all()
    out = Detail.model_validate(invoice)
    out.results = [Result.model_validate(r) for r in results]
    return out


def history(session: Session, invoice: Invoice, actor: str, action: str,
            reason: str | None = None, changes: dict | None = None) -> None:
    session.add(ReviewHistory(invoice_id=invoice.id, actor=actor, action=action,
                              reason=reason or None, changes=changes))


def upload(session: Session, storage, filename: str, data: bytes, actor: str,
           max_mb: int) -> Invoice:
    ext, mime = validate_upload(filename, data, max_mb)
    invoice_id = uuid.uuid4()
    path = f"{invoice_id}/original.{ext}"  # never built from the user's filename
    try:
        storage.save(path, data, mime)
    except AppError:
        raise
    except Exception as exc:
        log.warning("storage upload failed: %s", type(exc).__name__)
        raise AppError(502, "The file could not be stored. Try again.")
    invoice = Invoice(id=invoice_id, original_filename=filename[-200:], file_path=path,
                      mime_type=mime, file_sha256=hashlib.sha256(data).hexdigest(),
                      uploaded_by=actor)
    try:
        session.add(invoice)
        session.flush()
        history(session, invoice, actor, "uploaded")
        session.commit()
    except Exception:
        session.rollback()
        storage.delete(path)
        raise
    return invoice


def run_checks(session: Session, invoice: Invoice) -> str:
    """Verify and look for duplicates. The caller must hold the duplicate lock and commit."""
    session.flush()
    data = InvoiceData.model_validate(invoice)
    checks = verification.verify(data, invoice.field_confidence, invoice.unreadable_fields)
    checks += duplicates.find_duplicates(session, invoice)
    run_id = uuid.uuid4()
    session.add_all(VerificationResult(
        invoice_id=invoice.id, run_id=run_id, rule_code=c.rule_code, status=c.status,
        message=c.message, matched_invoice_id=c.matched_invoice_id) for c in checks)
    invoice.latest_run_id = run_id
    invoice.verification_status = verification.overall(checks)
    session.flush()
    return invoice.verification_status


def apply_data(session: Session, invoice: Invoice, data: InvoiceData) -> None:
    for name in InvoiceData.model_fields:
        if name != "line_items":
            setattr(invoice, name, getattr(data, name))
    invoice.vendor_name_norm = normalize.vendor_name(data.vendor_name)
    invoice.vendor_tax_id_norm = normalize.identifier(data.vendor_tax_id)
    invoice.invoice_number_norm = normalize.identifier(data.invoice_number)
    invoice.invoice_number_fuzzy = normalize.fuzzy_number(data.invoice_number)
    invoice.line_items.clear()
    session.flush()  # delete old rows before reusing their positions
    invoice.line_items.extend(
        LineItem(position=i, **line.model_dump()) for i, line in enumerate(data.line_items, 1))


def extract(session: Session, storage, extractor, invoice_id: uuid.UUID, actor: str) -> Invoice:
    # 1. Claim the invoice in a short transaction so it cannot be processed twice at once.
    invoice = get(session, invoice_id, for_update=True)
    if invoice.approval_status == "approved":
        raise AppError(409, "Approved invoices are locked.")
    if (invoice.processing_status == "processing"
            and datetime.now(timezone.utc) - invoice.updated_at < STALE_AFTER):
        raise AppError(409, "This invoice is already being processed.")
    invoice.processing_status = "processing"
    invoice.version += 1
    session.commit()
    claimed = invoice.version
    # 2. Call the outside services without holding any database lock.
    try:
        result = extractor.extract(storage.load(invoice.file_path), invoice.mime_type)
    except Exception as exc:
        invoice = get(session, invoice_id, for_update=True)
        invoice.processing_status = "failed"
        history(session, invoice, actor, "extraction_failed")
        session.commit()
        if isinstance(exc, AppError):
            raise
        log.warning("extraction failed id=%s error=%s", invoice_id, type(exc).__name__)
        raise AppError(502, "Extraction failed. Try again.")
    # 3. Save and check under the duplicate lock.
    lock_duplicates(session)
    invoice = get(session, invoice_id, for_update=True)
    if invoice.version != claimed:
        raise AppError(409, "The invoice changed during extraction. Reload and try again.")
    apply_data(session, invoice, result.data)
    invoice.field_confidence = result.confidence
    invoice.unreadable_fields = result.unreadable
    invoice.raw_extraction = result.raw
    invoice.processing_status = "extracted"
    invoice.approval_status = "pending"
    run_checks(session, invoice)
    history(session, invoice, actor, "extracted")
    session.commit()
    return invoice


def _editable(session: Session, invoice_id: uuid.UUID, version: int) -> Invoice:
    lock_duplicates(session)
    invoice = get(session, invoice_id, for_update=True)
    if invoice.version != version:
        raise AppError(409, "Someone else changed this invoice. Reload before saving.")
    if invoice.processing_status == "processing":
        raise AppError(409, "Wait for extraction to finish.")
    return invoice


def update(session: Session, invoice_id: uuid.UUID, body: InvoiceUpdate, actor: str) -> Invoice:
    invoice = _editable(session, invoice_id, body.version)
    if invoice.approval_status == "approved":
        raise AppError(409, "Approved invoices are locked. Send it to manual review first.")
    before = InvoiceData.model_validate(invoice).model_dump(mode="json")
    data = InvoiceData(**body.model_dump(exclude={"version"}))
    after = data.model_dump(mode="json")
    changes = {k: [before[k], after[k]] for k in after if before[k] != after[k]}
    if not changes:
        return invoice
    apply_data(session, invoice, data)
    # A person has now supplied these values, so AI doubts about them no longer apply.
    touched = lambda name: name in changes or (
        "line_items" in changes and name.startswith("line "))
    invoice.field_confidence = {k: v for k, v in invoice.field_confidence.items() if not touched(k)}
    invoice.unreadable_fields = [f for f in invoice.unreadable_fields if not touched(f)]
    invoice.processing_status = "extracted"  # allows manual entry if the AI failed
    invoice.approval_status = "pending"
    invoice.version += 1
    run_checks(session, invoice)
    history(session, invoice, actor, "edited", changes=changes)
    session.commit()
    return invoice


def reverify(session: Session, invoice_id: uuid.UUID) -> Invoice:
    lock_duplicates(session)
    invoice = get(session, invoice_id, for_update=True)
    if invoice.processing_status != "extracted":
        raise AppError(409, "Extract or enter the invoice details first.")
    run_checks(session, invoice)
    session.commit()
    return invoice


def review(session: Session, invoice_id: uuid.UUID, action: str, reason: str,
           version: int, actor: str) -> Invoice:
    invoice = _editable(session, invoice_id, version)
    reason = reason.strip()
    if invoice.payment_status == "paid":
        raise AppError(409, "This invoice is recorded as paid and can no longer be reviewed.")
    if action != "approve" and len(reason) < 3:
        raise AppError(422, "Give a reason.")
    if action == "approve":
        if invoice.approval_status == "approved":
            raise AppError(409, "This invoice is already approved.")
        if invoice.processing_status != "extracted":
            raise AppError(409, "Extract or enter the invoice details first.")
        if not (invoice.vendor_name_norm and invoice.invoice_number_norm
                and invoice.grand_total is not None):
            raise AppError(422, "Vendor name, invoice number and grand total are needed to approve.")
        status = run_checks(session, invoice)  # fresh: other invoices may have arrived
        if status != "pass" and len(reason) < 10:
            session.commit()  # keep the new results visible to the clerk
            raise AppError(422, "This invoice has warnings. Give a reason of at least "
                                "10 characters to override them.")
    invoice.approval_status = {"approve": "approved", "reject": "rejected",
                               "manual_review": "manual_review"}[action]
    invoice.version += 1
    history(session, invoice, actor, action, reason,
            {"verification_status": invoice.verification_status})
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise AppError(409, "A matching invoice is already approved. It cannot be approved twice.")
    return invoice


def set_payment(session: Session, invoice_id: uuid.UUID, status: str, reason: str,
                version: int, actor: str) -> Invoice:
    invoice = _editable(session, invoice_id, version)
    if invoice.approval_status != "approved":
        raise AppError(409, "Only approved invoices can be recorded as paid.")
    invoice.payment_status = status
    invoice.version += 1
    history(session, invoice, actor, f"marked_{status}", reason.strip())
    session.commit()
    return invoice


def list_invoices(session: Session, q: str, approval: str, verification_status: str,
                  limit: int, offset: int) -> tuple[list[Invoice], int]:
    query = select(Invoice)
    if q:
        needle = q.lower()
        query = query.where(or_(*(func.lower(c).contains(needle, autoescape=True) for c in
                                  (Invoice.vendor_name, Invoice.invoice_number,
                                   Invoice.original_filename))))
    if approval:
        query = query.where(Invoice.approval_status == approval)
    if verification_status:
        query = query.where(Invoice.verification_status == verification_status)
    total = session.scalar(select(func.count()).select_from(query.subquery()))
    items = session.scalars(query.order_by(Invoice.created_at.desc())
                            .limit(limit).offset(offset)).all()
    return list(items), total


def stats(session: Session) -> dict:
    def count(*where):
        return session.scalar(select(func.count(Invoice.id)).where(*where))

    duplicate_count = session.scalar(
        select(func.count(func.distinct(Invoice.id))).join(
            VerificationResult, (VerificationResult.invoice_id == Invoice.id)
            & (VerificationResult.run_id == Invoice.latest_run_id))
        .where(VerificationResult.rule_code.like("DUPLICATE\\_%")))
    return {
        "total": count(),
        "processed": count(Invoice.processing_status == "extracted"),
        "pending_review": count(Invoice.processing_status == "extracted",
                                Invoice.approval_status.in_(["pending", "manual_review"])),
        "approved": count(Invoice.approval_status == "approved"),
        "rejected": count(Invoice.approval_status == "rejected"),
        "potential_duplicates": duplicate_count,
        "recent_activity": session.scalars(select(ReviewHistory).order_by(
            ReviewHistory.created_at.desc()).limit(8)).all(),
    }
