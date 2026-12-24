"""Absolute URLs of the backend's own paths."""

from config import settings


def build_api_url(path: str) -> str:
    """Absolute URL of a backend API path (e.g. "private-files/<token>")."""
    return f"{settings.media_base_url}/api/v1/{path.lstrip('/')}"
