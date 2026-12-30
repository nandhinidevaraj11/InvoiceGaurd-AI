from functools import lru_cache

from fastapi import Depends, Header
from supabase import Client, create_client

from app.core.config import Settings, get_settings
from app.core.errors import AppError


@lru_cache
def _client(url: str, key: str) -> Client:
    return create_client(url, key)


def supabase_client(settings: Settings) -> Client:
    if not (settings.supabase_url and settings.supabase_secret_key):
        raise AppError(503, "Supabase is not configured on the server.")
    return _client(settings.supabase_url, settings.supabase_secret_key)


def current_clerk(
    authorization: str = Header(default=""),
    settings: Settings = Depends(get_settings),
) -> str:
    """Return the signed-in clerk's email, or refuse the request."""
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise AppError(401, "Sign in to continue.")
    client = supabase_client(settings)
    try:
        response = client.auth.get_user(token)
        email = (response.user.email or "").lower()
    except Exception:
        raise AppError(401, "Your session is invalid or has expired. Sign in again.")
    if email not in settings.clerks:
        raise AppError(403, "This account is not authorised to use InvoiceGuard.")
    return email
