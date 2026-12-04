"""Every API response carries the security headers (the web app's own policy is in deploy/nginx.conf)."""
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from fakes import scripted
from hr_agent.main import create_app
from test_api import login


def test_api_responses_cannot_be_framed_sniffed_or_run_scripts():
    with TestClient(create_app(model=scripted(AIMessage("x")))) as c:
        for r in (c.get("/api/v1/me", headers=login(c, "employee")), c.get("/api/v1/me")):  # signed in, and refused
            assert r.headers["x-frame-options"] == "DENY" and r.headers["x-content-type-options"] == "nosniff"
            assert "default-src 'none'" in r.headers["content-security-policy"] and r.headers["referrer-policy"] == "no-referrer"
