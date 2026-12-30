"""ORM mapping of database/schema.sql (the SQL file is the source of truth)."""
import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import ForeignKey, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


def pk() -> Mapped[uuid.UUID]:
    return mapped_column(primary_key=True, default=uuid.uuid4)


def fk() -> Mapped[uuid.UUID]:
    return mapped_column(ForeignKey("invoices.id", ondelete="CASCADE"))


class Invoice(Base):
    __tablename__ = "invoices"
    id: Mapped[uuid.UUID] = pk()
    original_filename: Mapped[str]
    file_path: Mapped[str]
    mime_type: Mapped[str]
    file_sha256: Mapped[str]
    vendor_name: Mapped[str | None]
    vendor_address: Mapped[str | None]
    vendor_tax_id: Mapped[str | None]
    vendor_name_norm: Mapped[str | None]
    vendor_tax_id_norm: Mapped[str | None]
    invoice_number: Mapped[str | None]
    invoice_number_norm: Mapped[str | None]
    invoice_number_fuzzy: Mapped[str | None]
    invoice_date: Mapped[date | None]
    due_date: Mapped[date | None]
    currency: Mapped[str | None]
    po_number: Mapped[str | None]
    subtotal: Mapped[Decimal | None]
    tax_total: Mapped[Decimal | None]
    discount: Mapped[Decimal | None]
    grand_total: Mapped[Decimal | None]
    amount_paid: Mapped[Decimal | None]
    amount_due: Mapped[Decimal | None]
    field_confidence: Mapped[dict] = mapped_column(JSONB, default=dict)
    unreadable_fields: Mapped[list] = mapped_column(JSONB, default=list)
    raw_extraction: Mapped[dict | None] = mapped_column(JSONB)
    processing_status: Mapped[str] = mapped_column(default="uploaded")
    verification_status: Mapped[str] = mapped_column(default="not_run")
    approval_status: Mapped[str] = mapped_column(default="pending")
    payment_status: Mapped[str] = mapped_column(default="unpaid")
    latest_run_id: Mapped[uuid.UUID | None]
    version: Mapped[int] = mapped_column(default=1)
    uploaded_by: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())
    line_items: Mapped[list["LineItem"]] = relationship(
        cascade="all, delete-orphan", order_by="LineItem.position")


class LineItem(Base):
    __tablename__ = "invoice_line_items"
    id: Mapped[uuid.UUID] = pk()
    invoice_id: Mapped[uuid.UUID] = fk()
    position: Mapped[int]
    description: Mapped[str | None]
    quantity: Mapped[Decimal | None]
    unit_price: Mapped[Decimal | None]
    tax_rate: Mapped[Decimal | None]
    tax_amount: Mapped[Decimal | None]
    line_total: Mapped[Decimal | None]


class VerificationResult(Base):
    __tablename__ = "invoice_verification_results"
    id: Mapped[uuid.UUID] = pk()
    invoice_id: Mapped[uuid.UUID] = fk()
    run_id: Mapped[uuid.UUID]
    rule_code: Mapped[str]
    status: Mapped[str]
    message: Mapped[str]
    matched_invoice_id: Mapped[uuid.UUID | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class ReviewHistory(Base):
    __tablename__ = "invoice_review_history"
    id: Mapped[uuid.UUID] = pk()
    invoice_id: Mapped[uuid.UUID] = fk()
    actor: Mapped[str]
    action: Mapped[str]
    reason: Mapped[str | None]
    changes: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(server_default=func.clock_timestamp())
