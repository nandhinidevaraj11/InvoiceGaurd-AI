import uuid

from fastapi import APIRouter, Depends, File, Query, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_extractor, get_storage
from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.core.security import current_clerk
from app.database.session import get_db
from app.models.tables import ReviewHistory
from app.schemas import invoice as schema
from app.services import invoices

router = APIRouter(prefix="/api", dependencies=[Depends(current_clerk)])


@router.post("/invoices/upload", response_model=schema.Detail, status_code=201)
def upload(file: UploadFile = File(...), db: Session = Depends(get_db),
           storage=Depends(get_storage), settings: Settings = Depends(get_settings),
           clerk: str = Depends(current_clerk)):
    data = file.file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    created = invoices.upload(db, storage, file.filename or "", data, clerk, settings.max_upload_mb)
    return invoices.detail(db, created)


@router.post("/invoices/{invoice_id}/extract", response_model=schema.Detail)
def extract(invoice_id: uuid.UUID, db: Session = Depends(get_db), storage=Depends(get_storage),
            extractor=Depends(get_extractor), clerk: str = Depends(current_clerk)):
    return invoices.detail(db, invoices.extract(db, storage, extractor, invoice_id, clerk))


@router.get("/invoices", response_model=schema.InvoiceList)
def list_all(q: str = Query("", max_length=100), approval_status: str = "",
             verification_status: str = "", limit: int = Query(50, ge=1, le=100),
             offset: int = Query(0, ge=0), db: Session = Depends(get_db)):
    items, total = invoices.list_invoices(db, q, approval_status, verification_status, limit, offset)
    return {"items": items, "total": total}


@router.get("/invoices/{invoice_id}", response_model=schema.Detail)
def get_one(invoice_id: uuid.UUID, db: Session = Depends(get_db)):
    return invoices.detail(db, invoices.get(db, invoice_id))


@router.put("/invoices/{invoice_id}", response_model=schema.Detail)
def update(invoice_id: uuid.UUID, body: schema.InvoiceUpdate, db: Session = Depends(get_db),
           clerk: str = Depends(current_clerk)):
    return invoices.detail(db, invoices.update(db, invoice_id, body, clerk))


@router.post("/invoices/{invoice_id}/verify", response_model=schema.Detail)
def verify(invoice_id: uuid.UUID, db: Session = Depends(get_db)):
    return invoices.detail(db, invoices.reverify(db, invoice_id))


@router.post("/invoices/{invoice_id}/review", response_model=schema.Detail)
def review(invoice_id: uuid.UUID, body: schema.ReviewRequest, db: Session = Depends(get_db),
           clerk: str = Depends(current_clerk)):
    return invoices.detail(db, invoices.review(
        db, invoice_id, body.action, body.reason, body.version, clerk))


@router.post("/invoices/{invoice_id}/payment-status", response_model=schema.Detail)
def payment(invoice_id: uuid.UUID, body: schema.PaymentRequest, db: Session = Depends(get_db),
            clerk: str = Depends(current_clerk)):
    return invoices.detail(db, invoices.set_payment(
        db, invoice_id, body.payment_status, body.reason, body.version, clerk))


@router.get("/invoices/{invoice_id}/history", response_model=list[schema.HistoryEntry])
def get_history(invoice_id: uuid.UUID, db: Session = Depends(get_db)):
    invoices.get(db, invoice_id)
    return db.scalars(select(ReviewHistory).where(ReviewHistory.invoice_id == invoice_id)
                      .order_by(ReviewHistory.created_at.desc())).all()


@router.get("/invoices/{invoice_id}/file-url")
def file_url(invoice_id: uuid.UUID, db: Session = Depends(get_db), storage=Depends(get_storage)):
    path = invoices.get(db, invoice_id).file_path
    try:
        return {"url": storage.signed_url(path)}
    except AppError:
        raise
    except Exception:
        raise AppError(502, "The file preview is unavailable.")


@router.get("/dashboard/stats", response_model=schema.Stats)
def dashboard(db: Session = Depends(get_db)):
    return invoices.stats(db)
