"""A small model writes subagent names with underscores (`workforce_intelligence`); the `task` tool only knows the hyphenated names. The name is normalised, not refused."""
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from fakes import ScriptedModel, scripted, tool_call
from hr_agent.main import create_app
from test_security_hitl import login, stream


def run(monkeypatch, subagent_type):
    binds = []
    orig = ScriptedModel.bind_tools

    def spy(self, tools, **kw):
        binds.append({t.name for t in tools if hasattr(t, "name")})
        return orig(self, tools, **kw)

    monkeypatch.setattr(ScriptedModel, "bind_tools", spy)
    model = scripted(tool_call("task", {"description": "count people", "subagent_type": subagent_type}, "t0"), AIMessage("sub answer"), AIMessage("final"))
    with TestClient(create_app(model=model)) as c:
        h = login(c, "hr_manager")
        tid = c.post("/api/v1/threads", headers=h).json()["thread_id"]
        stream(c, f"/api/v1/threads/{tid}/messages", h, {"text": "go"})
        return binds, c.get(f"/api/v1/threads/{tid}", headers=h).json()["messages"]


def test_the_exact_name_runs_the_specialist(monkeypatch):
    binds, _ = run(monkeypatch, "workforce-intelligence")
    assert any("execute_readonly_sql" in b for b in binds)


def test_underscores_and_capitals_run_the_same_specialist(monkeypatch):
    binds, _ = run(monkeypatch, "Workforce_Intelligence")
    assert any("execute_readonly_sql" in b for b in binds)
