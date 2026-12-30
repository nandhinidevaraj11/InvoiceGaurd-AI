import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.api.deps import get_extractor, get_storage
from app.core.errors import AppError
from app.core.security import current_clerk
from app.database.session import get_db
from app.main import app
from app.services.extraction import GeminiInvoice, to_extraction

SCHEMA = Path(__file__).resolve().parents[2] / "database" / "schema.sql"
URL = os.getenv("TEST_DATABASE_URL", "postgresql+psycopg://postgres:postgres@localhost:5432/ig_test")


class MemoryStorage:
    def __init__(self):
        self.files = {}

    def save(self, path, data, mime_type):
        self.files[path] = data

    def load(self, path):
        return self.files[path]

    def delete(self, path):
        self.files.pop(path, None)

    def signed_url(self, path, seconds=120):
        return f"https://storage.invalid/{path}?token=test"


class StubExtractor:
    """Stands in for Gemini. The test chooses what it 'reads'."""
    def __init__(self):
        self.next = None

    def extract(self, data, mime_type):
        if self.next is None:
            raise AppError(502, "The AI service request failed.")
        return to_extraction(GeminiInvoice(**self.next))


@pytest.fixture(scope="session")
def engine():
    # TEST_DATABASE_URL must be a throwaway database: its tables are dropped.
    engine = create_engine(URL)
    if engine.url.host not in ("localhost", "127.0.0.1"):
        pytest.exit("Refusing to run: tests drop tables, so TEST_DATABASE_URL must be local.")
    with engine.begin() as db:
        db.execute(text("""do $$ begin
          if not exists (select 1 from pg_roles where rolname='anon') then create role anon; end if;
          if not exists (select 1 from pg_roles where rolname='authenticated') then create role authenticated; end if;
        end $$"""))
        db.execute(text("drop table if exists invoice_line_items, invoice_verification_results, "
                        "invoice_review_history, invoices cascade"))
        db.exec_driver_sql(SCHEMA.read_text())
    yield engine
    engine.dispose()


@pytest.fixture
def sessions(engine):
    with engine.begin() as db:
        db.execute(text("truncate invoices cascade"))
    return sessionmaker(engine, expire_on_commit=False)


@pytest.fixture
def storage():
    return MemoryStorage()


@pytest.fixture
def extractor():
    return StubExtractor()


@pytest.fixture
def client(sessions, storage, extractor):
    def db():
        with sessions() as session:
            yield session

    app.dependency_overrides = {
        get_db: db, get_storage: lambda: storage, get_extractor: lambda: extractor,
        current_clerk: lambda: "clerk@example.com"}
    yield TestClient(app)
    app.dependency_overrides = {}
