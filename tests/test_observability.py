import pytest
from langchain_core.callbacks.manager import CallbackManager
from langchain_core.tracers.langchain import LangChainTracer
from langsmith.anonymizer import create_anonymizer
from langsmith.utils import get_env_var

from hr_agent.core import observability as obs


def test_mask_redacts_pii_and_secrets():
    cases = [  # (raw text, marker that must appear, sensitive value that must be gone)
        ("mail rahim.khan@meghnadigital.example now", "<email>", "rahim.khan"),
        ("call +8801712345678", "<phone>", "1712345678"),
        ("call 01912345678", "<phone>", "1912345678"),
        ("NID 1990123456789", "<card-or-account>", "1990123456789"),  # 13 digits: caught by the broader pattern
        ("account 123456789012", "<id-number>", "123456789012"),
        ("card 4111 1111 1111 1111", "<card-or-account>", "4111"),
        ("salary BDT 85,000", "<amount>", "85,000"),
        ("pay Tk. 1,20,000", "<amount>", "1,20,000"),
        ("key gsk_abcdefghijklmnopqrstuvwxyz1234", "<secret>", "abcdefghij"),
        ("Authorization: Bearer abc.def.ghi", "Bearer <token>", "abc.def"),
    ]
    for raw, marker, secret in cases:
        out = obs.mask(raw)
        assert marker in out and secret not in out, (raw, out)


def test_anonymizer_masks_nested_runs():
    a = create_anonymizer(obs.mask)
    out = a({"messages": [{"content": "my phone is 01712345678"}], "n": 3})
    assert "01712345678" not in str(out) and out["n"] == 3


def _enable(monkeypatch):
    monkeypatch.setattr(obs.settings, "LANGSMITH_TRACING", True)
    monkeypatch.setenv("LANGSMITH_API_KEY", "test-key-not-real")
    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    get_env_var.cache_clear()
    obs._client.cache_clear()


@pytest.fixture(autouse=True)
def trace_off(monkeypatch):
    monkeypatch.setattr(obs.settings, "AGENT_TRACE", False)  # .env may switch the terminal trace on; it adds its own callback


def test_run_config_uses_masking_client_and_no_duplicate_tracer(monkeypatch):
    _enable(monkeypatch)
    cfg = obs.run_config("t1", "employee")
    (t,) = cfg["callbacks"]
    assert isinstance(t, LangChainTracer) and t.client is obs._client()
    mgr = CallbackManager.configure(inheritable_callbacks=cfg["callbacks"])
    assert sum(isinstance(h, LangChainTracer) for h in mgr.handlers) == 1  # LangChain adds no second, unmasked one
    assert cfg["metadata"] == {"role": "employee"} and cfg["configurable"] == {"thread_id": "t1"}


def test_tracing_off_means_no_callbacks(monkeypatch):
    monkeypatch.setattr(obs.settings, "LANGSMITH_TRACING", False)
    assert "callbacks" not in obs.run_config("t1", "employee")
    monkeypatch.setattr(obs.settings, "LANGSMITH_TRACING", True)
    monkeypatch.delenv("LANGSMITH_API_KEY", raising=False)
    assert obs.tracer() is None
