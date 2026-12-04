import pytest

from hr_agent.core import observability


@pytest.fixture(autouse=True)
def _no_real_tracing(monkeypatch):
    """Tests must not send traces to LangSmith, even though .env enables tracing for the app."""
    monkeypatch.setattr(observability.settings, "LANGSMITH_TRACING", False)


@pytest.fixture(autouse=True)
def _no_real_email(monkeypatch):
    """No test may send real email: .env holds a real SMTP account, and the Docker worker would send anything queued on the shared Redis.
    Mail is recorded here, and the email tasks are never queued. A test that checks mail or the queue replaces these with its own."""
    from hr_agent.core import mail
    from hr_agent.modules.interviews import tasks as interview_tasks
    from hr_agent.modules.recruitment import tasks as recruitment_tasks
    monkeypatch.setattr(mail, "send", lambda to, subject, body: None)
    monkeypatch.setattr(interview_tasks.send_invite_task, "delay", lambda *a, **k: None)
    monkeypatch.setattr(recruitment_tasks.send_offer_task, "apply_async", lambda *a, **k: None)
    monkeypatch.setattr(recruitment_tasks.send_career_confirmation_task, "delay", lambda *a, **k: None)
