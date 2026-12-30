from functools import lru_cache

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.core.errors import AppError

# One global key: invoice volumes are small, and a single lock cannot miss a match.
DUPLICATE_LOCK_KEY = 827_461


@lru_cache
def _factory(url: str) -> sessionmaker:
    # hide_parameters keeps invoice values out of error messages and logs.
    engine = create_engine(url, pool_pre_ping=True, hide_parameters=True)
    return sessionmaker(engine, expire_on_commit=False)


def get_db():
    url = get_settings().database_url
    if not url:
        raise AppError(503, "The database is not configured on the server.")
    with _factory(url)() as session:
        yield session


def lock_duplicates(session: Session) -> None:
    """Serialise duplicate checks and approvals until the transaction ends."""
    session.execute(text("select pg_advisory_xact_lock(:k)"), {"k": DUPLICATE_LOCK_KEY})
