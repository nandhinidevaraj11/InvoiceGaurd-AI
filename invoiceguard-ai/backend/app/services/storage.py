from app.core.config import Settings
from app.core.security import supabase_client


class SupabaseStorage:
    """Private bucket access using the server-side secret key."""

    def __init__(self, settings: Settings):
        self.settings = settings

    def _bucket(self):
        return supabase_client(self.settings).storage.from_(self.settings.supabase_bucket)

    def save(self, path: str, data: bytes, mime_type: str) -> None:
        self._bucket().upload(path, data, {"content-type": mime_type})

    def load(self, path: str) -> bytes:
        return self._bucket().download(path)

    def delete(self, path: str) -> None:
        self._bucket().remove([path])

    def signed_url(self, path: str, seconds: int = 120) -> str:
        return self._bucket().create_signed_url(path, seconds)["signedURL"]
