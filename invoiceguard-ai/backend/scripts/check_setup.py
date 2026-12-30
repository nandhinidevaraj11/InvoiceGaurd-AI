"""Check real credentials before running the app: python -m scripts.check_setup"""
import uuid

from google import genai
from sqlalchemy import create_engine, text

from app.core.config import get_settings
from app.core.security import supabase_client
from app.services.extraction import GeminiExtractor
from app.services.storage import SupabaseStorage
from scripts.scenarios import OUT, generate

s = get_settings()
failed = []


def step(name, action):
    try:
        print(f"OK    {name}: {action()}")
    except Exception as exc:
        failed.append(name)
        print(f"FAIL  {name}: {type(exc).__name__}: {getattr(exc, 'message', '')}"[:300])


def database():
    with create_engine(s.database_url, hide_parameters=True).connect() as db:
        found = db.execute(text("select count(*) from pg_indexes where indexname like 'uq_approved_%'")).scalar()
        assert found == 3, "run database/schema.sql"
    return "connected, approval constraints present"


def bucket():
    info = supabase_client(s).storage.get_bucket(s.supabase_bucket)
    assert info.public is False, "bucket must be private"
    storage, path = SupabaseStorage(s), f"setup-check/{uuid.uuid4()}.pdf"
    storage.save(path, b"%PDF-1.4 test", "application/pdf")
    try:
        assert storage.load(path).startswith(b"%PDF")
        assert "token=" in storage.signed_url(path, 30)
    finally:
        storage.delete(path)
    return "private; upload, download, signed URL and delete work"


def model():
    client = genai.Client(api_key=s.gemini_api_key)  # keep a reference while listing
    names = [m.name.removeprefix("models/") for m in client.models.list()]
    assert s.gemini_model in names, "model not listed"
    return f"{s.gemini_model} is listed for this key"


def extraction():
    result = GeminiExtractor(s).extract((OUT / "1_normal.pdf").read_bytes(), "application/pdf")
    return f"read invoice {result.data.invoice_number}, total {result.data.grand_total}"


if __name__ == "__main__":
    step("database", database)
    step("storage", bucket)
    step("gemini model", model)
    step("gemini extraction", extraction)
    if not s.clerks:
        failed.append("clerks")
        print("FAIL  clerks: set ALLOWED_CLERK_EMAILS")
    raise SystemExit(1 if failed else 0)
