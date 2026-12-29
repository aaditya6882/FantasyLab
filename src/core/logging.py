"""Application-wide logging setup."""

import logging


def configure_logging(level: int = logging.INFO) -> None:
    """Configure console logging with a consistent project format."""
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
