import re
import unicodedata

_SUFFIXES = {"ltd", "limited", "pvt", "private", "llc", "llp", "inc", "plc", "co", "company"}


def _ascii_fold(value: str) -> str:
    return unicodedata.normalize("NFKC", value).casefold()


def vendor_name(value: str | None) -> str | None:
    words = re.findall(r"\w+", _ascii_fold(value or "").replace("&", " and "))
    while len(words) > 1 and words[-1] in _SUFFIXES:
        words.pop()
    return "".join(words) or None


def identifier(value: str | None) -> str | None:
    """'INV-001 / a' and 'inv001A' are the same identifier."""
    return "".join(c for c in _ascii_fold(value or "") if c.isalnum()) or None


def fuzzy_number(value: str | None) -> str | None:
    """Collapse common scanning confusions (O/0, I/l/1) and leading zeros."""
    norm = identifier(value)
    if norm is None:
        return None
    norm = norm.translate(str.maketrans("oil", "011"))
    return re.sub(r"\d+", lambda m: m.group().lstrip("0") or "0", norm)
