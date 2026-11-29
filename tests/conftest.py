import pytest

from hr_agent.core import observability


@pytest.fixture(autouse=True)
def _no_real_tracing(monkeypatch):
    """Tests must not send traces to LangSmith, even though .env enables tracing for the app."""
    monkeypatch.setattr(observability.settings, "LANGSMITH_TRACING", False)
