"""Application-wide paths and environment configuration."""

from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def load_environment(path: Path | None = None) -> Path:
    """Load a dotenv file when present and return the path that was checked."""
    env_path = path or PROJECT_ROOT / ".env"
    if env_path.exists():
        load_dotenv(env_path)
    return env_path
