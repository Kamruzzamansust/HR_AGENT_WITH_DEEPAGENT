"""HRIS phase H1: what the web app is told about the signed-in person, the home page counts, and the production safety refusals."""
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from fakes import scripted
from hr_agent.core import rbac
from hr_agent.core.config import settings
from hr_agent.main import create_app
from test_api import login


@pytest.fixture(scope="module")
def client():
    with TestClient(create_app(model=scripted(AIMessage("x")))) as c:
        yield c


@pytest.mark.parametrize("role", rbac.ROLES)
def test_me_lists_exactly_the_roles_permissions_and_who_the_person_is(client, role):
    me = client.get("/api/v1/me", headers=login(client, role)).json()
    assert me["role"] == role and me["permissions"] == rbac.permissions_for(role)
    assert me["employee_code"] and me["full_name"]
    assert me["can_use_assistant"] is (role != "sysadmin")


def keys(client, role):
    r = client.get("/api/v1/dashboard", headers=login(client, role))
    assert r.status_code == 200, r.text
    cards = r.json()
    assert all(isinstance(c["value"], int) and c["value"] >= 0 for c in cards)
    return {c["key"] for c in cards}


def test_dashboard_shows_each_card_only_to_roles_that_may_read_it(client):
    assert keys(client, "employee") == {"my_requests_pending", "unread_notices", "policies_to_read", "open_tasks"}
    assert {"approvals_waiting", "open_findings"} <= keys(client, "hr_manager")
    assert "approvals_waiting" in keys(client, "manager") and "open_findings" not in keys(client, "manager")
    assert "approvals_waiting" not in keys(client, "payroll_officer") and "approvals_waiting" not in keys(client, "sysadmin")


def test_dashboard_needs_a_token(client):
    assert client.get("/api/v1/dashboard").status_code in (401, 403)


def test_the_api_refuses_to_start_with_dev_login_in_production(monkeypatch):
    monkeypatch.setattr(settings, "APP_ENV", "production")
    monkeypatch.setattr(settings, "ALLOW_DEV_LOGIN", True)
    with pytest.raises(RuntimeError, match="ALLOW_DEV_LOGIN"):
        with TestClient(create_app(model=scripted(AIMessage("x")))):
            pass


def test_the_api_refuses_to_start_in_production_without_a_sign_in_provider(monkeypatch):
    monkeypatch.setattr(settings, "APP_ENV", "production")
    monkeypatch.setattr(settings, "ALLOW_DEV_LOGIN", False)
    monkeypatch.setattr(settings, "OIDC_ISSUER", "")
    with pytest.raises(RuntimeError, match="OIDC_ISSUER"):
        with TestClient(create_app(model=scripted(AIMessage("x")))):
            pass


@pytest.mark.parametrize("role", ["manager", "hr_manager", "hr_executive", "payroll_officer"])
def test_the_dashboard_approval_count_matches_the_inbox(client, role):
    h = login(client, role)
    cards = {c["key"]: c["value"] for c in client.get("/api/v1/dashboard", headers=h).json()}
    if "approvals_waiting" in cards:
        assert cards["approvals_waiting"] == len(client.get("/api/v1/approvals/pending", headers=h).json())


def test_the_fake_seed_refuses_to_run_in_production():
    # a child process, so the real seed can never run here: if the guard were missing it would stop at the missing --yes instead
    out = subprocess.run([sys.executable, "-m", "hr_agent.seed", "--yes"], env={"APP_ENV": "production", "PATH": "", "DATABASE_URL": "postgresql+psycopg://nobody@127.0.0.1:1/none"},
                         capture_output=True, text=True, timeout=60)
    assert out.returncode != 0 and "APP_ENV is production" in out.stderr
