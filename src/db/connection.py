"""Database connection helpers."""

import os

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine


def database_url_from_environment() -> str | None:
    """Return a configured database URL, or None when it is absent."""
    database_url = os.environ.get("DATABASE_URL", "").strip()
    return database_url or None


def create_database_engine(database_url: str | None = None) -> Engine:
    """Create an engine using the provided or configured database URL."""
    resolved_url = database_url or database_url_from_environment()
    if not resolved_url:
        raise RuntimeError("DATABASE_URL is not set")
    return create_engine(resolved_url)
