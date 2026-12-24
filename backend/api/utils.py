from urllib.parse import quote

from apps.common.urls import build_api_url
from config import settings

__all__ = ["build_api_url", "build_media_url", "content_disposition"]


def build_media_url(path: str) -> str:
    """Convert a relative media path to a full URL."""
    if not path:
        return ""
    if path.startswith("http"):
        return path
    return f"{settings.media_base_url}/{path.lstrip('/')}"


def content_disposition(filename: str, disposition: str = "attachment") -> str:
    """RFC 5987 attachment header safe for non-latin-1 filenames.

    HTTP headers are latin-1; Turkish letters (ş, ı, ...) crash a naive
    f-string header. Ships an ASCII fallback plus the UTF-8 `filename*` form.
    """
    ascii_name = filename.encode("ascii", "ignore").decode() or "download"
    return f"{disposition}; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(filename)}"
