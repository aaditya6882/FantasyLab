"""Compatibility entry point for loading a dated FPL snapshot."""

import sys

from src.core.logging import configure_logging
from src.db.snapshot_repository import (
    find_latest_snapshot,
    load_snapshot,
    main,
    upsert,
)

__all__ = ["find_latest_snapshot", "load_snapshot", "main", "upsert"]


if __name__ == "__main__":
    configure_logging()
    sys.exit(main())
