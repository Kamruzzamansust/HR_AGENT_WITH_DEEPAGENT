"""Voice door (docs/VOICE_PLAN.md): configuration, the tool allowlist, the speech filter, identity from the database. No audio, no network, no model."""
import asyncio
from datetime import date

import pytest
from langchain.agents import create_agent
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, ToolMessage
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from fakes import scripted
from hr_agent.agents.context import HRRequestContext
from hr_agent.agents.subagents import build_for_role
from hr_agent.core import clock, db
from hr_agent.core.config import settings
from hr_agent.core.db import get_admin_engine as get_engine  # set-up and clean-up run as the owner; the API under test is hr_app
from hr_agent.voice import graph, prompt, session, worker

CTX = HRRequestContext(tenant_id="meghna", user_id="1", employee_id=1, role="employee", department_id=None, email="x@example.test")


def test_stt_and_tts_come_from_settings(monkeypatch):
    monkeypatch.setattr(settings, "STT_BASE_URL", "http://stt.example.test:8000/v1")
    monkeypatch.setattr(settings, "STT_MODEL", "some/asr-model")
    monkeypatch.setattr(settings, "TTS_BASE_URL", "http://tts.example.test:8880/v1")
    monkeypatch.setattr(settings, "TTS_MODEL", "some-tts")
    assert session.build_stt().model == "some/asr-model"
    assert session.build_tts().model == "some-tts"


def test_session_never_guesses_ahead_and_cuts_turns_with_the_vad():
    g = create_agent(model=GenericFakeChatModel(messages=iter([AIMessage("x")])), tools=[])

    async def build():  # AgentSession reads the running event loop: build it inside one, not after other tests closed theirs
        return session.build_session(g, CTX, "voice-test", None)

    s = asyncio.run(build())
    assert s.options.preemptive_generation["enabled"] is False  # tools write audit rows: no speculative runs
    assert s.options.interruption["mode"] == "vad"  # the "adaptive" mode calls LiveKit Cloud with the caller's audio


def tool_names(role, **kw):
    specs, _ = build_for_role(role, **kw)
    return {t.name for spec in specs for t in spec["tools"]}


def test_voice_specialists_have_no_tool_that_needs_a_confirmation():
    for role in ("employee", "manager", "hr_executive", "hr_manager", "payroll_officer"):
        text_tools, voice_tools = tool_names(role), tool_names(role, read_only=True)
        confirm = {n for spec in build_for_role(role)[0] for n in spec.get("interrupt_on", {})}
        assert confirm and not (voice_tools & confirm), role  # nothing that submits, changes, creates or proposes
        assert voice_tools == text_tools - confirm  # and nothing else is lost: every lookup the text chat has is still there


def test_voice_keeps_the_lookups_the_text_chat_has():
    voice = tool_names("employee", read_only=True)
    assert {"get_leave_balance", "list_holidays", "search_hr_documents"} <= voice
    assert not ({"submit_leave_request", "cancel_my_leave_request", "create_hr_ticket"} & voice)
    assert {"submit_leave_request", "create_hr_ticket"} <= tool_names("employee")  # the text chat is unchanged


def test_tool_results_are_not_spoken():
    items = [(AIMessageChunk(content="You have "), {}), (ToolMessage(content='[{"available": 18}]', tool_call_id="1"), {}), (AIMessageChunk(content="eighteen days."), {})]

    class Fake:
        marker = "kept"

        async def astream(self, *a, **k):
            for i in items:
                yield i

    async def collect():
        wrapped = graph.SpeechOnlyGraph(Fake())
        return [i async for i in wrapped.astream({})], wrapped.marker

    out, marker = asyncio.run(collect())
    assert [m.content for m, _ in out] == ["You have ", "eighteen days."] and marker == "kept"


def test_the_voice_style_carries_today_and_the_rules(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: date(2026, 11, 29))
    p = prompt.voice_style()
    assert "November 29, 2026" in p and "Sunday" in p
    assert "Never fill a gap with a guess" in p and "Never read out employee codes" in p
    assert "cannot submit, change, create, approve or send" in p


def row(sql, **p):
    with get_engine().connect() as c:
        return c.execute(text(sql), p).first()


def with_database(coro_fn):
    """Run one coroutine with a database engine made inside the same event loop (asyncpg connections cannot move between loops)."""
    async def go():
        engine = create_async_engine(settings.DATABASE_URL)
        db.configure(engine)
        try:
            return await coro_fn()
        finally:
            db.configure(None)
            await engine.dispose()
    return asyncio.run(go())


def test_identity_comes_from_the_database_not_from_the_caller():
    uid, role = row("select u.id, u.role from hr.users u join hr.employees e on e.id=u.employee_id where e.status='active' and u.role='employee' limit 1")

    async def check():
        return await worker.context_for(str(uid)), await worker.context_for("not-a-number"), await worker.context_for("999999999")

    ctx, by_name, unknown = with_database(check)
    assert ctx and ctx.user_id == str(uid) and ctx.role == role
    assert by_name is None and unknown is None  # a name or email as identity, or an unknown user, is refused


def test_a_person_who_left_cannot_start_a_voice_session():
    r = row("select u.id from hr.users u join hr.employees e on e.id=u.employee_id where e.status not in ('active','probation') limit 1")
    if r is None:
        pytest.skip("no inactive employee in the seed data")
    assert with_database(lambda: worker.context_for(str(r[0]))) is None


def test_the_voice_graph_is_the_real_supervisor_and_answers():
    model = scripted(AIMessage("You have eighteen days left."))
    g = graph.build_voice_graph("employee", model)
    out = asyncio.run(g.ainvoke({"messages": [("user", "leave?")]}, config={"configurable": {"thread_id": "voice-test"}}, context=CTX))
    assert out["messages"][-1].content == "You have eighteen days left."
    assert "get_my_profile" in model.seen_tools and "task" in model.seen_tools  # the supervisor's own tool and the hand-off to specialists
