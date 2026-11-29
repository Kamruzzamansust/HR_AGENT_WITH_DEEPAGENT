"""The terminal trace shows what the agent is doing, and never what people said."""
import io
import json
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, LLMResult

from fakes import scripted, tool_call
from hr_agent.core.config import settings
from hr_agent.core.trace import AgentTrace
from hr_agent.main import create_app

USERS = json.loads(Path("data/seed_truth.json").read_text())["test_users"]


def test_nesting_totals_and_error_class_only():
    out = io.StringIO()
    t = AgentTrace("hr_manager", "12345678-aaaa", out=out)
    sup, task, sub_model, tool = uuid4(), uuid4(), uuid4(), uuid4()
    t.on_chat_model_start({}, [[1, 2]], run_id=sup, metadata={"langgraph_checkpoint_ns": "model:1", "ls_provider": "groq", "ls_model_name": "gpt-x"}, invocation_params={"tools": [1, 2, 3]})
    t.on_llm_end(LLMResult(generations=[[ChatGeneration(message=AIMessage("", tool_calls=[{"name": "task", "args": {}, "id": "1"}], usage_metadata={"input_tokens": 100, "output_tokens": 7, "total_tokens": 107}))]]), run_id=sup)
    t.on_tool_start({"name": "task"}, "", run_id=task, metadata={"langgraph_checkpoint_ns": "tools:2"}, inputs={"subagent_type": "workforce-intelligence", "description": "SECRET text"})
    t.on_chat_model_start({}, [[1]], run_id=sub_model, metadata={"langgraph_checkpoint_ns": "tools:2|model:3", "ls_model_name": "gpt-x"})
    t.on_llm_error(RuntimeError("secret detail"), run_id=sub_model)
    t.on_tool_start({"name": "execute_readonly_sql"}, "", run_id=tool, metadata={"langgraph_checkpoint_ns": "tools:2|tools:4"}, inputs={"sql": "select count(*) from analytics.v_headcount", "runtime": object()})
    t.on_tool_end("x" * 40, run_id=tool)
    t.on_tool_end("done", run_id=task)
    t.finish("done")
    text = out.getvalue()
    lines = text.splitlines()
    assert "role=hr_manager" in lines[0] and "thread=12345678" in lines[0]
    assert any("▶ model" in l and "groq/gpt-x" in l and "tools=3" in l for l in lines)
    assert any("→ calls task" in l and "in=100 out=7" in l for l in lines)
    assert any("⇢ specialist  workforce-intelligence" in l for l in lines)
    nested = [l for l in lines if "└─" in l]
    assert len(nested) == 4 and all("model" in l or "tool" in l for l in nested)  # the specialist's own calls are indented under it
    assert any("✗ model  RuntimeError" in l for l in nested) and "secret" not in text.lower()
    assert "sql=select count(*)" in text and "runtime" not in text
    assert "model calls=2" in lines[-1] and "tool calls=2" in lines[-1] and "tokens in=100 out=7" in lines[-1] and "failed calls=1" in lines[-1]


def test_a_chat_prints_its_stages_but_not_the_conversation(monkeypatch, capsys):
    monkeypatch.setattr(settings, "AGENT_TRACE", True)
    model = scripted(tool_call("get_my_profile", {}, "p1"), AIMessage("Your answer is ready"))
    with TestClient(create_app(model=model)) as c:
        tok = c.post("/api/v1/auth/dev-token", json={"email": USERS["employee"]}).json()["access_token"]
        h = {"Authorization": f"Bearer {tok}"}
        tid = c.post("/api/v1/threads", headers=h).json()["thread_id"]
        with c.stream("POST", f"/api/v1/threads/{tid}/messages", json={"text": "PRIVATE-QUESTION-777 about my salary"}, headers=h) as r:
            "".join(r.iter_text())
    err = capsys.readouterr().err
    assert "━━ chat" in err and "▶ model" in err and "✓ model" in err and "▶ tool  get_my_profile" in err and "■ done" in err
    assert "PRIVATE-QUESTION-777" not in err and "Your answer is ready" not in err


def test_off_by_default_and_no_trace_object(monkeypatch):
    from hr_agent.core.observability import run_config
    monkeypatch.setattr(settings, "AGENT_TRACE", False)
    assert not any(isinstance(cb, AgentTrace) for cb in run_config("t", "employee").get("callbacks", []))
    monkeypatch.setattr(settings, "AGENT_TRACE", True)
    assert any(isinstance(cb, AgentTrace) for cb in run_config("t", "employee")["callbacks"])
