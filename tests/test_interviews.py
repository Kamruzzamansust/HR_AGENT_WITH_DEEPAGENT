"""AI interview invitations: who may invite, the personal link, the join rules, and the email. The mail sender and the queue are replaced; every row a test adds is removed."""
import json
from datetime import date, datetime, timedelta
from pathlib import Path

import jwt
import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy import text

from fakes import scripted
from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, mail
from hr_agent.core.config import settings
from hr_agent.core.db import get_admin_engine as get_engine  # set-up and clean-up run as the owner; the API under test is hr_app
from hr_agent.core.errors import Conflict, Invalid, NotFound, Unavailable
from hr_agent.core.rbac import Forbidden
from hr_agent.main import create_app
from hr_agent.modules.interviews import service

USERS = json.loads(Path("data/seed_truth.json").read_text())["test_users"]
TODAY = date(2026, 11, 27)
CREATED = ["hr.ai_interview_turns", "hr.ai_interviews", "audit.events"]
UNDO: list = []


def q(sql, **p):
    with get_engine().connect() as c:
        return c.execute(text(sql), p).all()


def x(sql, **p):
    with get_engine().begin() as c:
        c.execute(text(sql), p)


def ctx_of(email) -> HRRequestContext:
    r = q("select u.id, u.role, e.id, e.department_id from hr.users u join hr.employees e on e.id=u.employee_id where lower(u.email)=:e", e=email.lower())[0]
    return HRRequestContext(tenant_id="meghna", user_id=str(r[0]), employee_id=r[2], role=r[1], department_id=r[3], email=email)


def call(c, fn, *a, **k):
    return c.portal.call(lambda: fn(*a, **k))


def working_day() -> date:
    off = {r[0] for r in q("select holiday_date from hr.holidays")}
    d = TODAY + timedelta(days=1)
    while d.weekday() in clock.WEEKLY_OFF or d in off:
        d += timedelta(days=1)
    return d


def at(hour=10, minute=0) -> datetime:
    d = working_day()
    return datetime(d.year, d.month, d.day, hour, minute)


def shortlisted(n=1) -> list[str]:
    rows = q("select id, status from hr.applications where status in ('shortlisted') order by id limit :n", n=n)
    assert len(rows) == n, "the seed data has no shortlisted applications"
    for i, st in rows:
        UNDO.append(("update hr.applications set status=:s where id=:i", {"s": st, "i": i}))
    return [f"APP-{i:04d}" for i, _ in rows]


@pytest.fixture(autouse=True)
def sandbox(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: TODAY)
    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.example.test")
    monkeypatch.setattr(settings, "MAIL_FROM", "HR <hr@example.test>")
    monkeypatch.setattr(settings, "LIVEKIT_API_KEY", "test-key-not-real")
    monkeypatch.setattr(settings, "LIVEKIT_API_SECRET", "test-secret-not-real-0123456789-0123456789")
    queued: list[int] = []
    monkeypatch.setattr(service, "_enqueue", queued.append)
    mx = {t: q(f"select coalesce(max(id),0) from {t}")[0][0] for t in CREATED}
    UNDO.clear()
    yield queued
    with get_engine().begin() as conn:
        conn.execute(text("set local session_replication_role = replica"))  # LOCAL: ends with this transaction, so the pooled connection keeps its triggers
        for sql, p in reversed(UNDO):
            conn.execute(text(sql), p)
        for t in CREATED:
            conn.execute(text(f"delete from {t} where id > :i"), {"i": mx[t]})


@pytest.fixture
def queued(sandbox):
    return sandbox


@pytest.fixture(scope="module")
def c():
    with TestClient(create_app(model=scripted(AIMessage("unused")))) as client:
        yield client


HR = USERS["hr_executive"]


def invite(c, ref, when=None, who=HR):
    return call(c, service.invite, ctx_of(who), ref, when or at())


def code_of(interview_id):
    return service.make_code(interview_id, q("select link_nonce from hr.ai_interviews where id=:i", i=interview_id)[0][0])


# ---- invitation ---------------------------------------------------------------------------
def test_invite_creates_the_interview_queues_the_mail_and_returns_no_personal_data(c, queued):
    (ref,) = shortlisted()
    before = q("select count(*) from audit.events where action='interview.invite' and target=:t", t=ref)[0][0]  # audit rows are append-only: earlier real runs may have left some
    out = invite(c, ref)
    assert queued == [out["interview_id"]] and out["minutes"] == 10
    assert "@" not in json.dumps(out) and "interview/" not in json.dumps(out)  # no address and no link for the assistant
    row = q("select status, invite_status, duration_minutes, questions from hr.ai_interviews where id=:i", i=out["interview_id"])[0]
    assert row[:3] == ("invited", "queued", 10) and 2 <= len(row[3]) <= 5
    assert q("select status from hr.applications where id=:i", i=int(ref[4:]))[0][0] == "interview"
    assert q("select count(*) from audit.events where action='interview.invite' and target=:t", t=ref)[0][0] == before + 1


def test_only_shortlisted_applicants_with_a_workable_slot_can_be_invited(c, queued):
    (ref,) = shortlisted()
    other = q("select id from hr.applications where status='applied' limit 1")[0][0]
    with pytest.raises(Invalid):
        invite(c, f"APP-{other:04d}")
    d = working_day()
    with pytest.raises(Invalid):
        invite(c, ref, datetime(d.year, d.month, d.day, 20, 0))  # after hours
    with pytest.raises(Invalid):
        invite(c, ref, datetime(TODAY.year, TODAY.month, TODAY.day, 10, 0))  # not a future date
    friday = TODAY + timedelta(days=(4 - TODAY.weekday()) % 7 + 7)
    with pytest.raises(Invalid):
        invite(c, ref, datetime(friday.year, friday.month, friday.day, 10, 0))  # weekly day off
    assert queued == []


def test_the_same_candidate_cannot_be_booked_twice_and_the_slot_cap_holds(c, queued, monkeypatch):
    a, b = shortlisted(2)
    invite(c, a)
    with pytest.raises(Conflict):
        invite(c, a, at(10, 30))
    monkeypatch.setattr(settings, "AI_INTERVIEW_MAX_CONCURRENT", 1)
    with pytest.raises(Conflict):
        invite(c, b, at(10, 30))  # another candidate, but the one GPU is already booked


def test_people_without_the_permission_and_missing_mail_settings_are_refused(c, queued, monkeypatch):
    (ref,) = shortlisted()
    with pytest.raises(Forbidden):
        invite(c, ref, who=USERS["employee"])
    monkeypatch.setattr(settings, "SMTP_HOST", "")
    with pytest.raises(Unavailable):
        invite(c, ref)
    assert queued == []


def test_a_queue_outage_marks_the_invitation_failed(c, queued, monkeypatch):
    (ref,) = shortlisted()

    def boom(_):
        raise ConnectionError("broker down")
    monkeypatch.setattr(service, "_enqueue", boom)
    with pytest.raises(Unavailable):
        invite(c, ref)
    assert q("select invite_status from hr.ai_interviews order by id desc limit 1")[0][0] == "failed"


def test_the_assistant_tool_is_a_confirm_action_and_hidden_from_voice():
    from hr_agent.agents.subagents import build_for_role
    for read_only, expected in ((False, True), (True, False)):
        specs, _ = build_for_role("hr_manager", read_only=read_only)
        names = {t.name for s in specs for t in s["tools"]}
        assert ("invite_candidate_to_ai_interview" in names) is expected
    specs, _ = build_for_role("hr_manager")
    assert "invite_candidate_to_ai_interview" in next(s for s in specs if s["name"] == "talent-acquisition")["interrupt_on"]


# ---- the email ----------------------------------------------------------------------------
def test_the_email_goes_to_the_candidate_once_with_the_personal_link(c, queued, monkeypatch):
    (ref,) = shortlisted()
    iid = invite(c, ref)["interview_id"]
    sent = []
    monkeypatch.setattr(mail, "send", lambda to, subject, body: sent.append((to, subject, body)))
    email = q("select c.email from hr.applications a join hr.candidates c on c.id=a.candidate_id where a.id=:i", i=int(ref[4:]))[0][0]
    call(c, service.send_invite, iid)
    call(c, service.send_invite, iid)  # delivered twice: still one mail
    assert len(sent) == 1 and sent[0][0] == email
    body = sent[0][2]
    assert code_of(iid) in body and "10 minutes" in body and "We do not store audio" in body and "AI interviewer" in body
    assert "salary" not in body.lower() and "score" not in body.lower()
    assert q("select invite_status, invite_attempts from hr.ai_interviews where id=:i", i=iid)[0] == ("sent", 1)


def test_a_failed_send_is_recorded_without_the_address_in_the_log(c, queued, monkeypatch, caplog):
    (ref,) = shortlisted()
    iid = invite(c, ref)["interview_id"]

    def down(*a):
        raise OSError("smtp down")
    monkeypatch.setattr(mail, "send", down)
    with pytest.raises(OSError):
        call(c, service.send_invite, iid)
    assert q("select invite_status, invite_attempts from hr.ai_interviews where id=:i", i=iid)[0] == ("failed", 1)
    assert "@" not in caplog.text


# ---- the personal link ----------------------------------------------------------------------
def test_a_wrong_or_malformed_code_gets_the_same_answer_as_an_unknown_one(c, queued):
    (ref,) = shortlisted()
    iid = invite(c, ref)["interview_id"]
    good = code_of(iid)
    for bad in (f"{iid}.AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA", good[:-1] + ("A" if good[-1] != "A" else "B"), "nonsense", "x.y", f"999999999.{good.split('.')[1]}"):
        with pytest.raises(NotFound) as e:
            call(c, service.info, bad)
        assert "not valid" in str(e.value)


def test_the_link_is_open_only_inside_its_window():
    t = datetime(2026, 12, 6, 10, 0)
    row = (1, t, 10, "invited", "n", None, None, "Title")
    assert service._state(row, t - timedelta(minutes=11)) == "early"
    assert service._state(row, t - timedelta(minutes=10)) == "open"
    assert service._state(row, t + timedelta(minutes=15)) == "open"
    assert service._state(row, t + timedelta(minutes=16)) == "closed"
    assert service._state((1, t, 10, "completed", "n", None, None, "T"), t) == "done"
    running = (1, t, 10, "in_progress", "n", "room", t, "T")
    assert service._state(running, t + timedelta(minutes=11)) == "open" and service._state(running, t + timedelta(minutes=13)) == "closed"  # reconnect only while the interview runs


def test_join_needs_consent_and_gives_a_microphone_only_token_for_the_interview_room(c, queued, monkeypatch):
    (ref,) = shortlisted()
    iid = invite(c, ref)["interview_id"]
    x("update hr.ai_interviews set scheduled_at=:t where id=:i", t=datetime.now() + timedelta(minutes=3), i=iid)  # inside the window
    code = code_of(iid)
    with pytest.raises(Invalid):
        call(c, service.join, code, False)
    out = call(c, service.join, code, True)
    claims = jwt.decode(out["token"], settings.LIVEKIT_API_SECRET, algorithms=["HS256"], options={"verify_aud": False})
    assert claims["sub"] == f"cand-{iid}" and claims["video"]["room"] == out["room"]
    assert claims["video"]["canPublishSources"] == ["microphone"] and not claims["video"].get("canPublishData")
    assert "@" not in json.dumps(claims)
    dispatch = claims["roomConfig"]["agents"][0]
    assert dispatch["agentName"] == "ai-interviewer" and json.loads(dispatch["metadata"]) == {"interview_id": iid}
    row = q("select status, consent_version, room_name from hr.ai_interviews where id=:i", i=iid)[0]
    assert row == ("in_progress", "v1", out["room"])
    again = call(c, service.join, code, True)  # a reconnect gets the same room
    assert again["room"] == out["room"] and again["seconds_left"] <= out["seconds_left"]


def test_join_outside_the_window_or_when_the_interviewer_is_busy_is_refused(c, queued, monkeypatch):
    a, b = shortlisted(2)
    ia, ib = invite(c, a)["interview_id"], invite(c, b, at(14, 0))["interview_id"]  # far apart, so both can be booked
    soon = datetime.now() + timedelta(minutes=2)
    x("update hr.ai_interviews set scheduled_at=:t where id in (:a,:b)", t=soon, a=ia, b=ib)
    monkeypatch.setattr(settings, "AI_INTERVIEW_MAX_CONCURRENT", 1)
    call(c, service.join, code_of(ia), True)
    with pytest.raises(Unavailable):
        call(c, service.join, code_of(ib), True)  # the single slot is taken
    x("update hr.ai_interviews set scheduled_at=:t where id=:i", t=datetime.now() + timedelta(hours=3), i=ib)
    with pytest.raises(Conflict):
        call(c, service.join, code_of(ib), True)  # too early


# ---- the transcript -----------------------------------------------------------------------
def test_only_recruiters_read_a_transcript_and_every_view_is_audited(c, queued):
    (ref,) = shortlisted()
    iid = invite(c, ref)["interview_id"]
    call(c, service.add_turn, iid, 1, "agent", "Hello.", None, 0)
    call(c, service.add_turn, iid, 2, "candidate", "Hi.", "Q1", 1500)
    out = call(c, service.transcript, ctx_of(HR), iid)
    assert [t["speaker"] for t in out["turns"]] == ["agent", "candidate"] and out["application_ref"] == ref
    assert q("select count(*) from audit.events where action='interview.transcript_view'")[0][0] >= 1
    with pytest.raises(Forbidden):
        call(c, service.transcript, ctx_of(USERS["employee"]), iid)


def test_finish_marks_a_run_with_no_answers_as_failed_not_completed(c, queued):
    (ref,) = shortlisted()
    iid = invite(c, ref)["interview_id"]
    x("update hr.ai_interviews set status='in_progress' where id=:i", i=iid)
    call(c, service.finish, iid, "candidate_left", False)
    assert q("select status, end_reason from hr.ai_interviews where id=:i", i=iid)[0] == ("failed", "candidate_left")


def test_the_questions_are_fixed_from_the_vacancy_skills():
    qs = service.build_questions(["Python", "SQL", "Docker"])
    assert [x["id"] for x in qs] == ["Q1", "Q2", "Q3", "Q4", "Q5"] and "Python" in qs[0]["text"] and "SQL" in qs[1]["text"]
    assert service.build_questions(["Python", "SQL", "Docker"]) == qs  # the same for every candidate
    assert len(service.build_questions([])) == 2  # a vacancy without skills still gets job-related questions


# ---- the interview language -------------------------------------------------------------------
def bangla_on(monkeypatch):
    for k, v in {"STT_BN_BASE_URL": "http://stt-bn.test/v1", "INTERVIEW_TTS_BASE_URL": "http://tts.test/v1", "INTERVIEW_TTS_VOICE_BN": "bn-voice"}.items():
        monkeypatch.setattr(settings, k, v)


def test_every_question_has_its_bangla_text():
    for qs in (service.build_questions(["Python", "SQL", "Docker"]), service.build_questions([])):
        assert all(q["text_bn"] and q["text_bn"] != q["text"] for q in qs)
    assert "Python" in service.build_questions(["Python"])[0]["text_bn"]  # the skill keeps its spelling


def test_bangla_is_offered_only_when_its_speech_servers_are_set_and_the_choice_then_stays(c, queued, monkeypatch):
    (ref,) = shortlisted()
    iid = invite(c, ref)["interview_id"]
    x("update hr.ai_interviews set scheduled_at=:t where id=:i", t=datetime.now() + timedelta(minutes=3), i=iid)
    code = code_of(iid)
    monkeypatch.setattr(settings, "STT_BN_BASE_URL", "")  # whatever .env says: the Bangla STT is not configured here
    assert call(c, service.info, code)["languages"] == ["en"]
    with pytest.raises(Invalid):
        call(c, service.join, code, True, "bn")  # not configured: refused, nothing started
    assert q("select status, language from hr.ai_interviews where id=:i", i=iid)[0] == ("invited", None)
    bangla_on(monkeypatch)
    assert call(c, service.info, code)["languages"] == ["en", "bn"]
    out = call(c, service.join, code, True, "bn")
    assert out["language"] == "bn" and q("select language from hr.ai_interviews where id=:i", i=iid)[0][0] == "bn"
    assert call(c, service.join, code, True, "en")["language"] == "bn"  # a reconnect cannot switch the language mid-interview
    assert call(c, service.info, code)["languages"] == ["bn"]
    assert call(c, service.load_for_agent, iid)["language"] == "bn"  # the worker reads it from the row, never from the client


def test_an_interview_without_bangla_question_text_is_english_only(c, queued, monkeypatch):
    (ref,) = shortlisted()
    iid = invite(c, ref)["interview_id"]
    x("update hr.ai_interviews set questions=cast(:qs as json) where id=:i", qs=json.dumps([{"id": "Q1", "text": "Tell me."}]), i=iid)  # an invitation made before Bangla
    bangla_on(monkeypatch)
    assert call(c, service.info, code_of(iid))["languages"] == ["en"]


def test_the_join_api_rejects_an_unknown_language(c):
    r = c.post("/api/v1/interviews/join", json={"code": "1.abcdefghijk", "consent": True, "language": "fr"})
    assert r.status_code == 422
