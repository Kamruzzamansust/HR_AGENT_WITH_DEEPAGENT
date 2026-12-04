"""Encryption for restricted employee fields (national ID, tax ID, bank account).

Values are stored as "v1:<Fernet token>" (AES-128-CBC with HMAC-SHA256, random IV). The version prefix lets a later key be added without
touching old rows. A field that must be compared (two people with one bank account) also gets a "blind index": a keyed HMAC of the
normalised value, so equality can be checked in SQL without decrypting and without storing the number in a readable form.

Key: FIELD_ENCRYPTION_KEY (a Fernet key: `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`).
Losing the key loses the data: keep it in the secrets manager with a backup, never in the repository.
"""
import hashlib
import hmac
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken

from hr_agent.core.config import settings

PREFIX = "v1:"


@lru_cache(maxsize=1)
def _keys(key: str) -> tuple[Fernet, bytes]:
    if not key:
        raise RuntimeError("Set FIELD_ENCRYPTION_KEY: restricted employee fields cannot be stored or read without it")
    return Fernet(key.encode()), hashlib.sha256(b"blind-index:" + key.encode()).digest()


def fernet() -> Fernet:
    """The cipher itself, for whole files (core/storage.py)."""
    return _keys(settings.FIELD_ENCRYPTION_KEY)[0]


def check_key() -> None:
    """Called at start-up: a missing or malformed key stops the API instead of failing on the first save."""
    if decrypt(encrypt("key-check")) != "key-check":
        raise RuntimeError("FIELD_ENCRYPTION_KEY does not round-trip")


def encrypt(plain: str | None) -> str | None:
    """Always encrypts, even a value that happens to start with the prefix (it could be typed by a user)."""
    if plain is None or plain == "":
        return plain
    return PREFIX + _keys(settings.FIELD_ENCRYPTION_KEY)[0].encrypt(plain.encode()).decode()


def encrypt_existing(stored: str | None) -> str | None:
    """For migrations over rows that may already be encrypted: a value that decrypts is left alone, anything else is encrypted."""
    if stored and stored.startswith(PREFIX):
        try:
            _keys(settings.FIELD_ENCRYPTION_KEY)[0].decrypt(stored[len(PREFIX):].encode())
            return stored
        except InvalidToken:
            pass  # plain text that merely starts with the prefix
    return encrypt(stored)


def decrypt(stored: str | None) -> str | None:
    """Plain text back. A value without the prefix is returned as it is: only test fixtures write those, and a test checks the seed leaves none."""
    if not stored or not stored.startswith(PREFIX):
        return stored
    return _keys(settings.FIELD_ENCRYPTION_KEY)[0].decrypt(stored[len(PREFIX):].encode()).decode()


def blind_index(plain: str | None) -> str | None:
    if not plain:
        return None
    normalised = "".join(plain.split()).upper()
    return hmac.new(_keys(settings.FIELD_ENCRYPTION_KEY)[1], normalised.encode(), hashlib.sha256).hexdigest()


def mask(stored: str | None) -> str | None:
    """Last four characters only, for screens that need to tell two values apart."""
    plain = decrypt(stored)
    if not plain:
        return None
    return "•" * 4 if len(plain) <= 4 else "•" * 4 + plain[-4:]  # a value of four characters or fewer would be shown whole
