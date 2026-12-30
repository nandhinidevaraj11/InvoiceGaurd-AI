import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer


def plain(value: Decimal) -> str:
    """Money travels as a string so the browser never does float maths on it."""
    text = format(value, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    whole, _, frac = text.partition(".")
    return f"{whole}.{frac.ljust(2, '0')}"


Money = Annotated[
    Decimal,
    Field(max_digits=18, decimal_places=6, gt=Decimal("-1e12"), lt=Decimal("1e12")),
    PlainSerializer(plain, return_type=str, when_used="json"),
]
Text = Annotated[str, Field(max_length=500)]


class Line(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")
    description: Text | None = None
    quantity: Money | None = None
    unit_price: Money | None = None
    tax_rate: Money | None = None
    tax_amount: Money | None = None
    line_total: Money | None = None


class InvoiceData(BaseModel):
    """The editable content of an invoice."""
    model_config = ConfigDict(from_attributes=True)
    vendor_name: Text | None = None
    vendor_address: Text | None = None
    vendor_tax_id: Text | None = None
    invoice_number: Text | None = None
    invoice_date: date | None = None
    due_date: date | None = None
    currency: Text | None = None
    po_number: Text | None = None
    subtotal: Money | None = None
    tax_total: Money | None = None
    discount: Money | None = None
    grand_total: Money | None = None
    amount_paid: Money | None = None
    amount_due: Money | None = None
    line_items: list[Line] = Field(default_factory=list, max_length=200)


class InvoiceUpdate(InvoiceData):
    model_config = ConfigDict(extra="forbid")
    version: int


class ReviewRequest(BaseModel):
    action: Literal["approve", "reject", "manual_review"]
    reason: str = Field(default="", max_length=1000)
    version: int


class PaymentRequest(BaseModel):
    payment_status: Literal["paid", "unpaid"]
    reason: str = Field(min_length=3, max_length=1000)
    version: int


class Result(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    rule_code: str
    status: str
    message: str
    matched_invoice_id: uuid.UUID | None = None


class Summary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    original_filename: str
    vendor_name: str | None
    invoice_number: str | None
    invoice_date: date | None
    currency: str | None
    grand_total: Money | None
    processing_status: str
    verification_status: str
    approval_status: str
    payment_status: str
    created_at: datetime


class Detail(InvoiceData, Summary):
    mime_type: str
    version: int
    uploaded_by: str
    field_confidence: dict[str, str]
    unreadable_fields: list[str]
    results: list[Result] = []


class InvoiceList(BaseModel):
    items: list[Summary]
    total: int


class HistoryEntry(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    invoice_id: uuid.UUID
    actor: str
    action: str
    reason: str | None
    changes: dict | None
    created_at: datetime


class Stats(BaseModel):
    total: int
    processed: int
    pending_review: int
    approved: int
    rejected: int
    potential_duplicates: int
    recent_activity: list[HistoryEntry]
