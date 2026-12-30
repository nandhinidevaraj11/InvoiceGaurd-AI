from app.core.errors import AppError

_TYPES = {
    "pdf": (b"%PDF-", "application/pdf"),
    "png": (b"\x89PNG\r\n\x1a\n", "image/png"),
    "jpg": (b"\xff\xd8\xff", "image/jpeg"),
    "jpeg": (b"\xff\xd8\xff", "image/jpeg"),
}


def validate_upload(filename: str, data: bytes, max_mb: int) -> tuple[str, str]:
    """Check extension, size and real file signature. Returns (extension, mime type)."""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in _TYPES:
        raise AppError(415, "Only PDF, PNG, JPG and JPEG files are supported.")
    if not data:
        raise AppError(400, "The file is empty.")
    if len(data) > max_mb * 1024 * 1024:
        raise AppError(413, f"The file is larger than {max_mb} MB.")
    magic, mime = _TYPES[ext]
    if not data.startswith(magic):
        raise AppError(415, "The file content does not match its extension.")
    return ext, mime
