"""File storage for uploaded documents. Files are encrypted before they are written and are only ever served through the API,
after a permission check and an audit record (no public or pre-signed links).

Backend: a local directory (`STORAGE_DIR`). An S3-compatible backend (MinIO in docker-compose) can replace `_LocalBackend` behind the same
three functions when the files must live off the API host; callers do not change.
"""
import re
import secrets
from pathlib import Path

from hr_agent.core import crypto
from hr_agent.core.config import settings

MAX_BYTES = 5 * 1024 * 1024
KEY = re.compile(r"^[a-z_]{2,30}/[0-9a-f]{32}$")  # "<area>/<random hex>", made only by put()


def _path(key: str) -> Path:
    if not KEY.match(key):  # anything else is a bug or an attempt to reach another path
        raise ValueError("invalid storage key")
    root = Path(settings.STORAGE_DIR).resolve()
    path = (root / key).resolve()
    if root not in path.parents:
        raise ValueError("invalid storage key")
    return path


def put(area: str, data: bytes) -> str:
    """Store bytes; returns the key to keep in the database."""
    key = f"{area}/{secrets.token_hex(16)}"
    path = _path(key)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(crypto.fernet().encrypt(data))
    return key


def get(key: str) -> bytes:
    return crypto.fernet().decrypt(_path(key).read_bytes())


def delete(key: str) -> None:
    _path(key).unlink(missing_ok=True)
