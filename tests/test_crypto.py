"""Restricted-field encryption: round trip, no double wrapping, a stable blind index, masking, and a refusal without a key."""
import pytest

from hr_agent.core import crypto
from hr_agent.core.config import settings


def test_round_trip_is_random_and_reversible():
    a, b = crypto.encrypt("1234567890"), crypto.encrypt("1234567890")
    assert a != b and a.startswith(crypto.PREFIX) and "1234567890" not in a  # random IV: equal values do not look equal
    assert crypto.decrypt(a) == crypto.decrypt(b) == "1234567890"
    assert crypto.encrypt(None) is None and crypto.encrypt("") == ""


def test_blind_index_matches_equal_numbers_whatever_the_spacing_and_hides_the_number():
    assert crypto.blind_index("0012 3456 789") == crypto.blind_index("00123456789") != crypto.blind_index("00123456780")
    assert "00123456789" not in crypto.blind_index("00123456789") and crypto.blind_index(None) is None


def test_mask_shows_only_the_last_four():
    assert crypto.mask(crypto.encrypt("ACCT-998877")) == "••••8877" and crypto.mask(None) is None


def test_no_key_means_no_encryption(monkeypatch):
    crypto._keys.cache_clear()
    monkeypatch.setattr(settings, "FIELD_ENCRYPTION_KEY", "")
    with pytest.raises(RuntimeError, match="FIELD_ENCRYPTION_KEY"):
        crypto.encrypt("x")
    crypto._keys.cache_clear()


def test_a_value_that_looks_encrypted_is_still_encrypted_and_short_values_are_fully_masked():
    typed = "v1:not-really-a-token"
    stored = crypto.encrypt(typed)
    assert stored != typed and crypto.decrypt(stored) == typed  # user input never skips encryption
    assert crypto.encrypt_existing(stored) == stored and crypto.encrypt_existing(typed) != typed  # the migration helper tells them apart
    assert crypto.mask(crypto.encrypt("123")) == "••••" and crypto.mask(crypto.encrypt("12345")) == "••••2345"


def test_the_api_refuses_to_start_with_a_bad_key(monkeypatch):
    from fastapi.testclient import TestClient
    from langchain_core.messages import AIMessage

    from fakes import scripted
    from hr_agent.main import create_app
    crypto._keys.cache_clear()
    monkeypatch.setattr(settings, "FIELD_ENCRYPTION_KEY", "not-a-fernet-key")
    try:
        with pytest.raises(ValueError):
            with TestClient(create_app(model=scripted(AIMessage("x")))):
                pass
    finally:
        crypto._keys.cache_clear()
