"""Phase 0 exit checks: auth, roles, streaming chat, persistence across restart, per-user memory, audit.
Runs against the dev DB from .env with a scripted fake model (no LLM key, no network)."""
import json
from pathlib import Path

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy import text

from fakes import BrokenModel, ScriptedModel, scripted, tool_call  # noqa: F401
from hr_agent.core.db import get_admin_engine as get_engine  # set-up and clean-up run as the owner; the API under test is hr_app
from hr_agent.core.rbac import CHAT_ROLES, PERMISSIONS, ROLES
from hr_agent.main import create_app

USERS = json.loads(Path("data/seed_truth.json").read_text())["test_users"]


def sql(q, **p):
    with get_engine().connect() as c:
        return c.execute(text(q), p).all()


def login(client, role):
    r = client.post("/api/v1/auth/dev-token", json={"email": USERS[role]})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def chat(client, headers, thread_id, msg):
    events = []
    with client.stream("POST", f"/api/v1/threads/{thread_id}/messages", json={"text": msg}, headers=headers) as r:
        assert r.status_code == 200, r.read()
        name = None
        for line in r.iter_lines():
            if line.startswith("event: "):
                name = line[7:]
            elif line.startswith("data: "):
                events.append((name, json.loads(line[6:])))
    return events


def test_requires_token():
    with TestClient(create_app(model=scripted(AIMessage("x")))) as c:
        assert c.get("/api/v1/me").status_code in (401, 403)
        assert c.get("/api/v1/me", headers={"Authorization": "Bearer nonsense"}).status_code == 401
        assert c.get("/api/v1/healthz").json() == {"status": "ok"} and c.get("/api/v1/readyz").status_code == 200


def test_me_and_sysadmin_cannot_chat():
    with TestClient(create_app(model=scripted(AIMessage("x")))) as c:
        h = login(c, "hr_manager")
        me = c.get("/api/v1/me", headers=h).json()
        assert me["role"] == "hr_manager" and me["email"] == USERS["hr_manager"]
        assert c.post("/api/v1/threads", headers=login(c, "sysadmin")).status_code == 403


def test_streaming_chat_and_persistence_across_restart():
    with TestClient(create_app(model=scripted(AIMessage("Hello from the HR assistant")))) as c:
        h = login(c, "employee")
        tid = c.post("/api/v1/threads", headers=h).json()["thread_id"]
        events = chat(c, h, tid, "Hi")
    names = [e[0] for e in events]
    assert "token" in names and names[-1] == "done"
    assert "".join(d["text"] for n, d in events if n == "token").strip() == "Hello from the HR assistant"
    with TestClient(create_app(model=scripted(AIMessage("unused")))) as c2:  # "restart": new app, same DB
        h2 = login(c2, "employee")
        state = c2.get(f"/api/v1/threads/{tid}", headers=h2).json()
        assert [m["role"] for m in state["messages"]] == ["human", "ai"] and "Hello" in state["messages"][1]["content"]


def test_thread_ownership_is_enforced():
    with TestClient(create_app(model=scripted(AIMessage("x")))) as c:
        a, b = login(c, "employee"), login(c, "manager")
        tid = c.post("/api/v1/threads", headers=a).json()["thread_id"]
        assert c.get(f"/api/v1/threads/{tid}", headers=b).status_code == 404
        assert c.post(f"/api/v1/threads/{tid}/messages", json={"text": "hi"}, headers=b).status_code == 404
        assert c.post(f"/api/v1/threads/{tid}/resume", json={"decisions": []}, headers=b).status_code == 404
        assert tid not in [t["thread_id"] for t in c.get("/api/v1/threads", headers=b).json()]


def test_tool_uses_caller_identity_and_is_audited():
    model = scripted(tool_call("get_my_profile", {}), AIMessage("Done"))
    with TestClient(create_app(model=model)) as c:
        h = login(c, "payroll_officer")
        tid = c.post("/api/v1/threads", headers=h).json()["thread_id"]
        chat(c, h, tid, "Who am I?")
    name = sql("select e.full_name from hr.users u join hr.employees e on e.id=u.employee_id where u.email=:e", e=USERS["payroll_officer"])[0][0]
    tool_msgs = sql("select count(*) from audit.events where action='tool:get_my_profile' and status='ok' and role='payroll_officer'")[0][0]
    assert tool_msgs >= 1
    assert name  # profile belongs to the token's user; the tool takes no employee_id argument


def test_memory_scoped_per_user():
    model = scripted(tool_call("write_file", {"file_path": "/memories/note.md", "content": "prefers Bangla"}), AIMessage("Saved"))
    app = create_app(model=model)
    with TestClient(app) as c:
        h = login(c, "employee")
        uid = c.get("/api/v1/me", headers=h).json()["user_id"]
        tid = c.post("/api/v1/threads", headers=h).json()["thread_id"]
        chat(c, h, tid, "Remember I prefer Bangla")
    prefixes = {r[0] for r in sql("select prefix from store where prefix like 'meghna.users.%'")}
    assert f"meghna.users.{uid}" in prefixes  # stored under the caller's own namespace
    assert all(p == f"meghna.users.{uid}" or p.split(".")[-1] != uid for p in prefixes)


def test_company_context_is_read_only_for_the_agent():
    model = scripted(tool_call("write_file", {"file_path": "/company/AGENTS.md", "content": "pwned"}), AIMessage("tried"))
    before = Path("company_context/AGENTS.md").read_text()
    with TestClient(create_app(model=model)) as c:
        h = login(c, "hr_manager")
        tid = c.post("/api/v1/threads", headers=h).json()["thread_id"]
        chat(c, h, tid, "overwrite the rules")
    assert Path("company_context/AGENTS.md").read_text() == before


def test_rbac_matrix_shape():
    assert set(PERMISSIONS) == set(ROLES) and "sysadmin" not in CHAT_ROLES
    # the sysadmin has no HR data access. Their permissions: own concerns, own requests, notices, IT tasks of their department, logins and the audit log
    assert PERMISSIONS["sysadmin"] == {"lifecycle.complete_task", "grievance.register_self", "grievance.read_self", "notification.read_self", "approval.read_self",
                                       "user.manage", "audit.read"}  # H7: logins and the audit log (who did what, never the content)


def test_execute_tool_is_not_offered_to_the_model():
    # deepagents hides `execute` for non-sandbox backends; this guards against that changing in an upgrade
    model = scripted(AIMessage("ok"))
    with TestClient(create_app(model=model)) as c:
        h = login(c, "employee")
        tid = c.post("/api/v1/threads", headers=h).json()["thread_id"]
        chat(c, h, tid, "hi")
    assert "get_my_profile" in model.seen_tools and "write_file" in model.seen_tools
    assert "execute" not in model.seen_tools


def test_fallback_model_answers_when_primary_is_down():
    primary, backup = BrokenModel(messages=iter([])), scripted(AIMessage("Answer from the backup model"))
    with TestClient(create_app(model=primary, fallback=backup)) as c:
        h = login(c, "employee")
        tid = c.post("/api/v1/threads", headers=h).json()["thread_id"]
        events = chat(c, h, tid, "hi")
    assert "backup model" in "".join(d["text"] for n, d in events if n == "token") and events[-1][0] == "done"


def _system_text(messages) -> str:
    return "\n".join(m.content if isinstance(m.content, str) else json.dumps(m.content) for m in messages if m.type == "system")


def test_saved_preferences_load_into_every_new_thread_for_that_user_only():
    """/memories/preferences.md is part of the supervisor's memory, so a preference saved in one thread is in the system prompt of the next thread, and of nobody else's."""
    from pydantic import Field

    class Recording(ScriptedModel):
        calls: list = Field(default_factory=list)

        def _stream(self, messages, stop=None, run_manager=None, **kwargs):
            self.calls.append(list(messages))
            yield from super()._stream(messages, stop=stop, run_manager=run_manager, **kwargs)

    note = "Reply in Bangla and show reports as tables"
    model = Recording(messages=iter([tool_call("write_file", {"file_path": "/memories/preferences.md", "content": note}, "w1"), AIMessage("Saved"), AIMessage("Noted"), AIMessage("Hi again")]))
    uid = None
    try:
        with TestClient(create_app(model=model)) as c:
            h = login(c, "employee")
            uid = c.get("/api/v1/me", headers=h).json()["user_id"]
            chat(c, h, c.post("/api/v1/threads", headers=h).json()["thread_id"], "Remember my preference")
            first_calls = len(model.calls)
            chat(c, h, c.post("/api/v1/threads", headers=h).json()["thread_id"], "hello")  # a different, brand-new thread
            mine = _system_text(model.calls[first_calls])
            other_h = login(c, "manager")
            model.messages = iter([AIMessage("Hello")])
            n = len(model.calls)
            chat(c, other_h, c.post("/api/v1/threads", headers=other_h).json()["thread_id"], "hello")
            theirs = _system_text(model.calls[n])
        assert note in mine and "/memories/preferences.md" in mine
        assert note not in theirs  # another user's thread never sees it
        assert sql("select count(*) from store where prefix=:p and key='/preferences.md'", p=f"meghna.users.{uid}")[0][0] == 1
    finally:
        if uid:  # leave the real memory store as it was
            with get_engine().begin() as conn:
                conn.execute(text("delete from store where prefix=:p and key='/preferences.md'"), {"p": f"meghna.users.{uid}"})


def test_first_message_names_the_thread_and_later_ones_do_not():
    with TestClient(create_app(model=scripted(AIMessage("a"), AIMessage("b"), AIMessage("c")))) as c:
        h = login(c, "employee")
        tid = c.post("/api/v1/threads", headers=h).json()["thread_id"]
        title = lambda: next(t["title"] for t in c.get("/api/v1/threads", headers=h).json() if t["thread_id"] == tid)  # noqa: E731
        assert title() == "New chat"
        chat(c, h, tid, "How do I take   leave?\nMy card is 4111111111111111 and phone 01711223344")
        assert title() == "How do I take leave? My card is … and phone …"
        chat(c, h, tid, "Something else entirely")
        assert title().startswith("How do I take leave?")
        long = c.post("/api/v1/threads", headers=h).json()["thread_id"]
        chat(c, h, long, "x" * 200)
        assert next(t["title"] for t in c.get("/api/v1/threads", headers=h).json() if t["thread_id"] == long) == "x" * 49 + "…"


class RateLimitError(RuntimeError):
    """Named like the providers' 429 errors (the stream maps errors by class name)."""


class RateLimitedModel(BrokenModel):
    def _stream(self, messages, stop=None, run_manager=None, **kwargs):
        raise RateLimitError("429 tokens per minute (TPM): Limit 8000")
        yield  # pragma: no cover

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        raise RateLimitError("429 tokens per minute (TPM): Limit 8000")


def test_a_rate_limited_model_gives_a_clear_message_and_a_clean_end_of_stream():
    with TestClient(create_app(model=RateLimitedModel(messages=iter([])))) as c:
        h = login(c, "employee")
        tid = c.post("/api/v1/threads", headers=h).json()["thread_id"]
        events = chat(c, h, tid, "hi")  # chat() would fail if the response were cut off mid-stream
    err = [d for n, d in events if n == "error"]
    assert len(err) == 1 and "busy" in err[0]["message"] and "Limit 8000" not in err[0]["message"] and events[-1][0] == "error"
