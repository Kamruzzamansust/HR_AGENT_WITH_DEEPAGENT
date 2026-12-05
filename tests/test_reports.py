"""Stage S5: report library, builder, saved and shared reports, exports and scheduled exports. Fake seed data only."""
import io
import json
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy import text

from fakes import scripted
from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, storage
from hr_agent.core.db import get_admin_engine as get_engine
from hr_agent.core.errors import Conflict, Invalid, NotFound
from hr_agent.core.rbac import Forbidden
from hr_agent.main import create_app
from hr_agent.modules.reports import builder
from hr_agent.modules.reports import service as reports

TODAY = date(2026, 12, 7)  # a Monday
USERS = json.loads(Path("data/seed_truth.json").read_text())["test_users"]
EMPLOYEE, HR_MANAGER, HR_EXEC, PAYROLL = USERS["employee"], USERS["hr_manager"], USERS["hr_executive"], USERS["payroll_officer"]
TABLES = ("hr.report_exports", "hr.report_schedules", "hr.saved_reports", "hr.notifications")


def q(sql, **p):
    with get_engine().connect() as c:
        return c.execute(text(sql), p).all()


def x(sql, **p):
    with get_engine().begin() as c:
        c.execute(text(sql), p)


def ctx_of(email, role=None) -> HRRequestContext:
    r = q("select u.id, u.role, e.id, e.department_id from hr.users u join hr.employees e on e.id=u.employee_id where lower(u.email)=:e", e=email.lower())[0]
    return HRRequestContext(tenant_id="meghna", user_id=str(r[0]), employee_id=r[2], role=role or r[1], department_id=r[3], email=email)


@pytest.fixture(autouse=True)
def sandbox(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: TODAY)
    mx = {t: q(f"select coalesce(max(id),0) from {t}")[0][0] for t in TABLES}
    yield
    for (k,) in q("select storage_key from hr.report_exports where id > :i", i=mx["hr.report_exports"]):
        storage.delete(k)
    with get_engine().begin() as c:
        for t in TABLES:
            c.execute(text(f"delete from {t} where id > :i"), {"i": mx[t]})


@pytest.fixture(scope="module")
def c():
    with TestClient(create_app(model=scripted(AIMessage("unused")))) as client:
        yield client


def call(c, fn, *a, **k):
    return c.portal.call(lambda: fn(*a, **k))


def keys(ctx):
    return {r["key"] for r in reports.library(ctx)}


def test_the_library_follows_each_role():
    hre, hrm, pay = keys(ctx_of(HR_EXEC)), keys(ctx_of(HR_MANAGER)), keys(ctx_of(PAYROLL))
    assert {"headcount", "attrition", "leave_liability", "training_compliance", "leave_balances", "mandatory_training"} <= hre
    assert not {"payroll_register", "cost_by_department", "diversity"} & hre
    assert {"diversity", "cost_by_department"} <= hrm and "payroll_register" not in hrm  # payroll lines are the payroll officer's (row-level secured)
    assert "payroll_register" in pay and "leave_balances" not in pay
    with pytest.raises(Forbidden):
        reports.library(ctx_of(EMPLOYEE))


def test_the_builder_makes_only_typed_selects_on_allowed_views():
    hre = ctx_of(HR_EXEC)
    sql, _ = builder.to_sql(hre, {"view": "v_attendance_summary", "columns": ["month", "department", "absent_days"],
                                   "filters": [{"column": "department", "op": "contains", "value": "50%_off'; drop table x --"},
                                               {"column": "absent_days", "op": "ge", "value": 3}, {"column": "month", "op": "ge", "value": "2026-01-01"}],
                                   "sort": [{"column": "month", "desc": True}], "limit": 20})
    assert sql.startswith("SELECT month, department, absent_days FROM analytics.v_attendance_summary WHERE")
    assert "ILIKE '%50\\%\\_off''; drop table x --%'" in sql and "CAST('2026-01-01' AS DATE)" in sql and sql.endswith("LIMIT 20")
    for bad in ({"view": "hr.employees"}, {"view": "v_headcount", "columns": ["full_name"]}, {"view": "v_headcount", "columns": ["headcount; drop"]},
                {"view": "v_headcount", "filters": [{"column": "headcount", "op": "eq", "value": "5 or 1=1"}]},
                {"view": "v_headcount", "filters": [{"column": "headcount", "op": "like", "value": 5}]},
                {"view": "v_attendance_summary", "filters": [{"column": "month", "op": "eq", "value": "yesterday"}]},
                {"view": "v_headcount", "sort": [{"column": "on_probation"}], "columns": ["department"]}, {"view": "v_headcount", "limit": 10_000}):
        with pytest.raises(Invalid):
            builder.to_sql(hre, bad)
    with pytest.raises(Forbidden):  # a view the role may not read
        reports.check(hre, None, {"view": "v_gender_headcount"})


def test_running_library_and_person_level_reports(c):
    hre = ctx_of(HR_EXEC)
    out = call(c, reports.run, hre, "absence", {"view": "v_attendance_summary", "columns": ["month", "department", "absent_days"],
                                                  "filters": [{"column": "absent_days", "op": "ge", "value": 1}]})
    assert out["columns"] == ["month", "department", "absent_days"] and not out["people"] and all(r[2] >= 1 for r in out["rows"])
    with pytest.raises(Invalid):  # a library report reads its own view only
        call(c, reports.run, hre, "absence", {"view": "v_headcount"})
    n = q("select count(*) from audit.events where action='leave.balances_report' and actor_id=:u", u=int(hre.user_id))[0][0]
    people = call(c, reports.run, hre, "leave_balances", {"year": 2026})
    assert people["people"] and people["columns"][:3] == ["employee_code", "full_name", "department"] and people["rows"]
    assert q("select count(*) from audit.events where action='leave.balances_report' and actor_id=:u", u=int(hre.user_id))[0][0] == n + 1
    with pytest.raises(Forbidden):
        call(c, reports.run, hre, "payroll_register", {"year": 2026, "month": 11})
    with pytest.raises(Invalid):
        call(c, reports.run, hre, "leave_balances", {"year": 1999})
    reg = call(c, reports.run, ctx_of(PAYROLL), "payroll_register", {"year": 2026, "month": 11})
    assert "bank_account" not in reg["columns"] and "net_pay" in reg["columns"]


def test_small_groups_stay_hidden_in_the_new_views():
    assert not q("select 1 from analytics.v_movement_dept where joiners between 1 and 4 or leavers between 1 and 4")
    assert not q("select 1 from analytics.v_training_compliance where completed is null and completion_pct is not null")
    assert not q("select 1 from analytics.v_leave_liability where employees < 5")


def test_exports_are_safe_files_only_their_owner_downloads(c):
    hre, other = ctx_of(HR_EXEC), ctx_of(HR_MANAGER)
    pid, original = q("select id, name from hr.training_programs where mandatory order by id limit 1")[0]
    x("update hr.training_programs set name = :n where id = :i", n='=HYPERLINK("x")' + original, i=pid)
    try:
        e = call(c, reports.export, hre, "mandatory_training", {}, "csv")
        data, media, name = call(c, reports.download, hre, e["id"])
        assert media.startswith("text/csv") and name.endswith(".csv") and data.startswith("﻿".encode())
        assert "'=HYPERLINK" in data.decode() and ',=HYPERLINK' not in data.decode()
    finally:
        x("update hr.training_programs set name = :n where id = :i", n=original, i=pid)
    made = {}
    for fmt, magic in (("xlsx", b"PK"), ("pdf", b"%PDF")):
        made[fmt] = call(c, reports.export, hre, "headcount", {}, fmt)["id"]
        assert call(c, reports.download, hre, made[fmt])[0][:len(magic)] == magic
    assert q("select left(storage_key, 8) from hr.report_exports where id=:i", i=e["id"])[0][0] == "reports/"
    with pytest.raises(NotFound):
        call(c, reports.download, other, e["id"])
    with pytest.raises(Forbidden):  # the owner's role changed since: checked again at download
        call(c, reports.download, ctx_of(HR_EXEC, role="payroll_officer"), e["id"])
    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(call(c, reports.download, hre, made["xlsx"])[0]))
    assert wb.active["A1"].value == "Headcount by department"


def test_saved_reports_are_private_unless_shared_with_a_role_that_may_run_them(c):
    hrm, hre = ctx_of(HR_MANAGER), ctx_of(HR_EXEC)
    mine = call(c, reports.save, hrm, "Diversity, all", "diversity", {})
    assert mine["id"] not in [r["id"] for r in call(c, reports.saved, hre)]
    with pytest.raises(Invalid, match="may not run"):
        call(c, reports.save, hrm, "Diversity for HR", "diversity", {}, "hr_executive")
    shared = call(c, reports.save, hrm, "Absence, Engineering", "absence",
                  {"view": "v_attendance_summary", "filters": [{"column": "department", "op": "eq", "value": "Engineering"}]}, "hr_executive")
    seen = {r["id"]: r for r in call(c, reports.saved, hre)}
    assert seen[shared["id"]]["runnable"] and not seen[shared["id"]]["mine"]
    with pytest.raises(NotFound):  # only the owner changes or removes it
        call(c, reports.delete_saved, hre, shared["id"])
    with pytest.raises(NotFound):
        call(c, reports.save, hre, "Mine now", "absence", {"view": "v_attendance_summary"}, None, saved_id=shared["id"])


def test_a_schedule_exports_as_its_owner_and_pauses_when_they_may_not(c):
    hrm, hre = ctx_of(HR_MANAGER), ctx_of(HR_EXEC)
    sid = call(c, reports.save, hrm, "Headcount weekly", "headcount", {}, "hr_executive")["id"]
    own = call(c, reports.schedule, hre, sid, "weekly", 0, "csv")
    assert own["next_run_on"] == "2026-12-14"
    with pytest.raises(Conflict):
        call(c, reports.schedule, hre, sid, "weekly", 2, "pdf")
    with pytest.raises(Invalid):
        call(c, reports.schedule, hre, sid, "monthly", 31, "csv")
    out = call(c, reports.run_due, date(2026, 12, 14))
    assert out["done"] >= 1
    assert q("select count(*) from hr.report_exports where schedule_id=:s and user_id=:u", s=own["id"], u=int(hre.user_id))[0][0] == 1
    assert q("select count(*) from hr.notifications where ref=:r and employee_id=:e", r=f"report_schedule:{own['id']}", e=hre.employee_id)[0][0] == 1
    assert q("select next_run_on from hr.report_schedules where id=:i", i=own["id"])[0][0] == date(2026, 12, 21)
    call(c, reports.save, hrm, "Headcount weekly", "headcount", {}, None, saved_id=sid)  # no longer shared
    out = call(c, reports.run_due, date(2026, 12, 21))
    assert out["paused"] >= 1 and not q("select active from hr.report_schedules where id=:i", i=own["id"])[0][0]
    x("update hr.report_exports set created_at = created_at - interval '40 days' where schedule_id=:s", s=own["id"])
    assert call(c, reports.purge, date(2026, 12, 21)) >= 1
    assert q("select count(*) from hr.report_exports where schedule_id=:s", s=own["id"])[0][0] == 0
    assert reports.next_run("monthly", 5, date(2026, 12, 5)) == date(2027, 1, 5) and reports.next_run("weekly", 6, date(2026, 12, 13)) == date(2026, 12, 20)


def test_http_access(c):
    def hdr(email):
        return {"Authorization": f"Bearer {c.post('/api/v1/auth/dev-token', json={'email': email}).json()['access_token']}"}
    assert c.get("/api/v1/reports/library", headers=hdr(EMPLOYEE)).status_code == 403
    h = hdr(HR_EXEC)
    r = c.post("/api/v1/reports/run", headers=h, json={"report_key": None, "spec": {"view": "v_headcount", "columns": ["department", "headcount"]}})
    assert r.status_code == 200 and r.json()["columns"] == ["department", "headcount"]
    assert c.post("/api/v1/reports/run", headers=h, json={"spec": {"view": "v_headcount", "columns": ["x"]}}).status_code == 422
    e = c.post("/api/v1/reports/exports", headers=h, json={"report_key": "headcount", "format": "csv"}).json()
    f = c.get(f"/api/v1/reports/exports/{e['id']}/file", headers=h)
    assert f.status_code == 200 and f.headers["cache-control"] == "no-store" and "attachment" in f.headers["content-disposition"]
    assert c.get(f"/api/v1/reports/exports/{e['id']}/file", headers=hdr(HR_MANAGER)).status_code == 404


def test_the_assistant_has_no_report_tools():
    assert not Path("src/hr_agent/modules/reports/tools.py").exists()
    assert "modules.reports" not in " ".join(p.read_text() for p in Path("src/hr_agent/agents").rglob("*.py"))


@pytest.fixture(autouse=True)
def _now(monkeypatch):
    from datetime import datetime
    monkeypatch.setattr(clock, "now", lambda: clock.local(datetime(2026, 12, 7, 9, 0)))
    yield



def test_each_role_gets_its_own_dashboard_and_one_audit_row(c):
    from hr_agent.modules.dashboard import service as dashboard
    got = {who: {w["key"]: w for w in call(c, dashboard.widgets, ctx_of(who))} for who in (EMPLOYEE, USERS["manager"], HR_EXEC, HR_MANAGER, PAYROLL)}
    assert set(got[EMPLOYEE]) == {"my_leave", "my_attendance"}
    assert "team_away" in got[USERS["manager"]] and "headcount" not in got[USERS["manager"]]
    assert {"headcount", "attrition", "absence", "training", "vacancies"} <= set(got[HR_EXEC]) and "payroll_cost" not in got[HR_EXEC]
    assert {"payroll_cost", "forecast"} <= set(got[HR_MANAGER]) and "team_away" not in got[HR_MANAGER]
    assert "payroll_cost" in got[PAYROLL]
    assert all("full_name" not in w["columns"] and "employee_code" not in w["columns"] for k in (HR_EXEC, HR_MANAGER, PAYROLL) for w in got[k].values()
               if w["key"] not in ("my_leave", "my_attendance"))
    hre = ctx_of(HR_EXEC)
    before = q("select count(*) from audit.events where actor_id=:u and action in ('analytics.query','dashboard.view')", u=int(hre.user_id))[0][0]
    call(c, dashboard.widgets, hre)
    assert q("select count(*) from audit.events where actor_id=:u and action in ('analytics.query','dashboard.view')", u=int(hre.user_id))[0][0] == before + 1
