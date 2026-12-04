"""Phase 4 exit checks: analytics are read-only by construction, aggregates only, and the monthly report is generated with zero write paths.

Layers tested separately so removing any one of them is detected: the SQL guard, the no-login database role, the read-only transaction and
timeout, the role check inside the payroll and gender views, and small-group suppression.
"""
import json
import re
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path

import pymupdf
import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy import event, text

from fakes import scripted, tool_call
from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db
from hr_agent.core.config import settings
from hr_agent.core.db import get_admin_engine as get_engine  # set-up and clean-up run as the owner; the API under test is hr_app
from hr_agent.core.errors import Invalid
from hr_agent.core.rbac import Forbidden
from hr_agent.main import create_app
from hr_agent.modules.analytics import catalog, charts, report, service, sql_guard

TODAY = date(2026, 11, 27)
USERS = json.loads(Path("data/seed_truth.json").read_text())["test_users"]
HR_EXEC, HR_MANAGER, PAYROLL, EMPLOYEE, MANAGER, SYSADMIN = (USERS[k] for k in ("hr_executive", "hr_manager", "payroll_officer", "employee", "manager", "sysadmin"))
ALL_VIEWS = set(catalog.VIEWS)


def q(sql, **p):
    with get_engine().connect() as c:
        return c.execute(text(sql), p).all()


def ctx_of(email) -> HRRequestContext:
    r = q("select u.id, u.role, e.id, e.department_id from hr.users u join hr.employees e on e.id=u.employee_id where lower(u.email)=:e", e=email.lower())[0]
    return HRRequestContext(tenant_id="meghna", user_id=str(r[0]), employee_id=r[2], role=r[1], department_id=r[3], email=email)


@pytest.fixture(autouse=True)
def _clock(monkeypatch, tmp_path):
    monkeypatch.setattr(clock, "today", lambda: TODAY)
    monkeypatch.setattr(settings, "REPORTS_DIR", str(tmp_path / "reports"))


@pytest.fixture(scope="module")
def c():
    with TestClient(create_app(model=scripted(AIMessage("unused")))) as client:
        yield client


def call(c, fn, *a, **k):
    return c.portal.call(lambda: fn(*a, **k))


def hdr(c, email):
    return {"Authorization": f"Bearer {c.post('/api/v1/auth/dev-token', json={'email': email}).json()['access_token']}"}


# ---- SQL guard (pure: no database) -----------------------------------------------------------------------------
ACCEPTED = [
    "select department, headcount from v_headcount",
    "SELECT department, headcount FROM analytics.v_headcount ORDER BY headcount DESC",
    'select * from "analytics"."v_headcount"',
    "select month::date as m, leavers from v_attrition_monthly where month >= date '2026-01-01'",
    "select department, round(avg(late_rate_pct), 1) from v_attendance_summary group by department",
    "with t as (select department, headcount from v_headcount) select * from t where headcount > 10",
    "select a.department from v_headcount a join v_attendance_summary b on a.department = b.department limit 5",
    "select department from v_headcount where department like '%Eng%'",
    "select department from v_headcount union select department from v_attendance_summary",
    "select to_char(month, 'YYYY-MM'), sum(joiners) from v_attrition_monthly group by 1",
    "select department, rank() over (order by headcount desc) from v_headcount",
    "select * from v_headcount;",
]
REJECTED = [
    ("", "Empty"), ("   ", "Empty"), ("select 1; select 2", "exactly one"), ("select * from v_headcount; delete from hr.employees", "exactly one"),
    ("delete from analytics.v_headcount", "Only SELECT"), ("update analytics.v_headcount set headcount = 0", "Only SELECT"), ("insert into analytics.v_headcount values (1)", "Only SELECT"),
    ("drop table hr.employees", "Only SELECT"), ("truncate hr.employees", "Only SELECT"), ("create table x as select 1", "Only SELECT"), ("alter table hr.employees add column x int", "Only SELECT"),
    ("grant all on hr.employees to public", "Only SELECT"), ("copy hr.employees to '/tmp/x'", "Only SELECT"), ("set role postgres", "Only SELECT"), ("reset role", "Only SELECT"),
    ("do $$ begin delete from hr.employees; end $$", "Only SELECT"), ("explain analyze delete from hr.employees", "Only SELECT"), ("values (1)", "Only SELECT"),
    ("with x as (delete from hr.employees returning *) select * from x", "DELETE"), ("with x as (insert into hr.hr_tickets default values returning *) select * from v_headcount", "INSERT"),
    ("select * into hr.copy from v_headcount", "INTO"), ("select * from v_headcount for update", "locking"),
    ("select * from hr.employees", "not available"), ("select * from public.alembic_version", "not available"), ("select * from pg_catalog.pg_roles", "not available"),
    ("select * from information_schema.tables", "not available"), ("select * from rag.documents", "not available"), ("select * from audit.events", "not available"),
    ('select * from "hr"."employees"', "not available"), ("select * from other_db.analytics.v_headcount", "Cross-database"),
    ("select * from v_headcount union select code, full_name, 1 from hr.employees", "not available"), ("select (select count(*) from hr.employees)", "not available"),
    ("select * from v_headcount where department in (select name from hr.departments)", "not available"),
    ("select * from employees", "not an analytics view"), ("select * from v_secret_view", "not an analytics view"), ("select 1", "Query a view"),
    ("select pg_sleep(10) from v_headcount", "not allowed"), ("select pg_read_file('/etc/passwd') from v_headcount", "not allowed"), ("select current_setting('app.role') from v_headcount", "not allowed"),
    ("select set_config('app.role', 'hr_manager', false) from v_headcount", "not allowed"), ("select lo_import('/etc/passwd') from v_headcount", "not allowed"),
    ("select dblink('x', 'select 1') from v_headcount", "not allowed"), ("select * from generate_series(1, 10)", "Table functions"),
    ("select * from v_headcount where department = $1", "Not allowed"), ("select * from v_headcount limit all", "LIMIT"), ("select * from v_headcount limit (select 5)", "LIMIT"),
    ("select * from v_headcount fetch first 2 rows only", "Not allowed"),
    ("x" * 5000, "longer"), ("select from where", "parse"),
]


@pytest.mark.parametrize("sql", ACCEPTED)
def test_guard_accepts_plain_reads_of_allowed_views(sql):
    safe, used = sql_guard.validate(sql, ALL_VIEWS)
    assert safe.lower().startswith(("select", "with")) and used and "limit" in safe.lower()


@pytest.mark.parametrize("sql,why", REJECTED)
def test_guard_refuses_everything_else_with_a_reason(sql, why):
    with pytest.raises(sql_guard.GuardRejected, match=why):
        sql_guard.validate(sql, ALL_VIEWS)


def test_guard_forces_a_row_limit_and_keeps_a_smaller_one():
    assert "LIMIT 501" in sql_guard.validate("select * from v_headcount", ALL_VIEWS)[0]
    assert "LIMIT 501" in sql_guard.validate("select * from v_headcount limit 100000", ALL_VIEWS)[0]
    assert "LIMIT 10" in sql_guard.validate("select * from v_headcount limit 10", ALL_VIEWS)[0]


def test_guard_runs_the_sql_it_rewrote_not_the_original_text():
    safe, _ = sql_guard.validate("select department /* ; drop table hr.employees */ from v_headcount -- tail", ALL_VIEWS)
    assert "drop" not in safe.lower() and "--" not in safe and "/*" not in safe


def test_guard_respects_the_callers_allowed_views():
    with pytest.raises(sql_guard.GuardRejected, match="not an analytics view you may query"):
        sql_guard.validate("select * from v_payroll_dept_aggregates", ALL_VIEWS - {"v_payroll_dept_aggregates"})
    assert sql_guard.GuardRejected.http_status == 422 and issubclass(sql_guard.GuardRejected, Invalid)


# ---- the database layers beneath the guard (guard bypassed on purpose) -------------------------------------------
def test_role_cannot_read_tables_even_if_the_guard_were_bypassed(c):
    for sql in ("select * from hr.employees", "select * from hr.payroll_records", "select * from audit.events", "select * from rag.documents", "select * from pg_catalog.pg_authid"):
        with pytest.raises(Invalid, match="not allowed to read"):
            call(c, service._execute, ctx_of(HR_MANAGER), sql)


def test_database_refuses_writes_even_if_the_guard_were_bypassed(c):
    before = q("select count(*) from hr.hr_tickets")[0][0]
    for sql in ("insert into hr.hr_tickets (employee_id, subject, category, status, created_at) values (1,'x','x','x',now())", "delete from hr.hr_tickets",
                "update hr.employees set status='resigned'", "create table analytics.evil (a int)", "drop view analytics.v_headcount"):
        with pytest.raises(Invalid):
            call(c, service._execute, ctx_of(HR_MANAGER), sql)
    assert q("select count(*) from hr.hr_tickets")[0][0] == before and q("select count(*) from information_schema.views where table_name='v_headcount'")[0][0] == 1


def test_a_slow_query_is_cancelled_by_the_timeout(c):
    with pytest.raises(Invalid, match="longer than"):
        call(c, service._execute, ctx_of(HR_MANAGER), "select pg_sleep(8)")


def test_payroll_and_gender_views_check_the_role_inside_the_database(c):
    raw = {"v_payroll_dept_aggregates": "select count(*) from analytics.v_payroll_dept_aggregates", "v_gender_headcount": "select count(*) from analytics.v_gender_headcount"}
    assert call(c, service._execute, ctx_of(HR_MANAGER), raw["v_payroll_dept_aggregates"])[1][0][0] > 0
    assert call(c, service._execute, ctx_of(PAYROLL), raw["v_payroll_dept_aggregates"])[1][0][0] > 0
    assert call(c, service._execute, ctx_of(HR_EXEC), raw["v_payroll_dept_aggregates"])[1][0][0] == 0  # guard bypassed, the view still returns nothing
    assert call(c, service._execute, ctx_of(HR_MANAGER), raw["v_gender_headcount"])[1][0][0] > 0
    for who in (HR_EXEC, PAYROLL):
        assert call(c, service._execute, ctx_of(who), raw["v_gender_headcount"])[1][0][0] == 0


def test_views_hold_no_personal_columns_and_hide_small_groups(c):
    cols = [r[0] for r in q("select column_name from information_schema.columns where table_schema='analytics'")]
    assert cols and not [x for x in cols if re.search(r"name$|^name|email|phone|nid|tin_|bank|birth|dob|address|password|salary$|employee_id|candidate", x) and x not in ("department", "vacancy_title")]
    hm = ctx_of(HR_MANAGER)
    for sql, col in (("select min(headcount) from v_headcount", 0), ("select min(employees) from v_attendance_summary", 0), ("select min(employees) from v_leave_utilisation", 0),
                     ("select min(employees) from v_payroll_dept_aggregates", 0), ("select min(headcount) from v_gender_headcount", 0)):
        assert call(c, service.run_sql, hm, sql)["rows"][0][col] >= 5, sql
    assert all(r[0] is None or r[0] >= 5 for r in call(c, service.run_sql, hm, "select on_probation from v_headcount")["rows"])


# ---- numbers match the raw tables (ground truth from the HR tables, not from the views) ---------------------------------------
def test_view_numbers_match_the_source_tables(c):
    hm = ctx_of(HR_MANAGER)
    run = lambda sql: call(c, service.run_sql, hm, sql)["rows"]  # noqa: E731
    assert run("select sum(headcount) from v_headcount")[0][0] == q("select count(*) from hr.employees where status in ('active','probation') and department_id is not null")[0][0]
    j, lv = run("select joiners, leavers from v_attrition_monthly where month = date '2026-10-01'")[0]
    assert j == q("select count(*) from hr.employees where join_date >= '2026-10-01' and join_date < '2026-11-01'")[0][0]
    assert lv == q("select count(*) from hr.employees where exit_date >= '2026-10-01' and exit_date < '2026-11-01'")[0][0]
    late, worked = run("select sum(late_days), sum(days_worked) from v_attendance_summary where month = date '2026-10-01'")[0]
    assert late == q("select count(*) from hr.attendance_records a join hr.employees e on e.id=a.employee_id where e.department_id is not null and a.status='late' and a.work_date >= '2026-10-01' and a.work_date < '2026-11-01'")[0][0]
    # the views list people who belong to a department; staff without one are in the company totals only
    assert worked == q("select count(*) from hr.attendance_records a join hr.employees e on e.id=a.employee_id where e.department_id is not null and a.status in ('present','late') and a.work_date >= '2026-10-01' and a.work_date < '2026-11-01'")[0][0]
    used = run("select sum(days_used) from v_leave_utilisation where year = 2026")[0][0]
    assert used == q("select sum(b.used) from hr.leave_balances b join hr.employees e on e.id=b.employee_id where e.department_id is not null and e.status in ('active','probation') and b.year=2026")[0][0]
    assert run("select sum(applications), sum(offered) from v_recruitment_funnel")[0] == list(q("select count(*), count(*) filter (where status='offered') from hr.applications")[0])
    gross = run("select sum(total_gross) from v_payroll_dept_aggregates where year = 2026 and month = 10")[0][0]
    assert gross == q("select sum(p.gross) from hr.payroll_records p join hr.payroll_runs r on r.id=p.run_id join hr.employees e on e.id=p.employee_id where e.department_id is not null and r.year=2026 and r.month=10")[0][0]


# ---- API ------------------------------------------------------------------------------------------------------------------------
def test_who_may_query_and_the_guard_reason_reaches_the_caller(c):
    body = {"sql": "select department, headcount from v_headcount"}
    for email in (EMPLOYEE, MANAGER, SYSADMIN):
        assert c.post("/api/v1/analytics/query", json=body, headers=hdr(c, email)).status_code == 403
        assert c.get("/api/v1/analytics/views", headers=hdr(c, email)).status_code == 403
        assert c.post("/api/v1/reports/monthly", json={}, headers=hdr(c, email)).status_code == 403
    for email in (HR_EXEC, HR_MANAGER, PAYROLL):
        assert c.post("/api/v1/analytics/query", json=body, headers=hdr(c, email)).json()["row_count"] == 8
    bad = c.post("/api/v1/analytics/query", json={"sql": "select * from hr.employees"}, headers=hdr(c, HR_MANAGER))
    assert bad.status_code == 422 and "Use the analytics views only" in bad.json()["detail"]
    assert c.post("/api/v1/analytics/query", json={"sql": "select * from v_payroll_dept_aggregates"}, headers=hdr(c, HR_EXEC)).status_code == 422
    assert c.post("/api/v1/analytics/query", json={"sql": "select count(*) from v_payroll_dept_aggregates"}, headers=hdr(c, PAYROLL)).status_code == 200


def test_each_role_sees_only_its_views(c):
    names = lambda email: {v["view"] for v in c.get("/api/v1/analytics/views", headers=hdr(c, email)).json()}  # noqa: E731
    assert names(HR_EXEC) == ALL_VIEWS - {"v_payroll_dept_aggregates", "v_gender_headcount"}
    assert names(PAYROLL) == ALL_VIEWS - {"v_gender_headcount"}
    assert names(HR_MANAGER) == ALL_VIEWS


def test_queries_are_audited_including_refusals(c):
    h = hdr(c, HR_MANAGER)
    c.post("/api/v1/analytics/query", json={"sql": "select department from v_headcount"}, headers=h)
    c.post("/api/v1/analytics/query", json={"sql": "select * from hr.employees"}, headers=h)
    rows = q("select status, target from audit.events where action='analytics.query' order by id desc limit 2")
    assert {r[0] for r in rows} == {"ok", "denied"}


# ---- the monthly report ---------------------------------------------------------------------------------------------------------
def test_report_numbers_match_the_source_tables_and_pdf_is_valid(c):
    r = call(c, report.generate, ctx_of(HR_EXEC), "2026-10")
    start = q("select count(*) from hr.employees where join_date < '2026-10-01' and (exit_date is null or exit_date >= '2026-10-01')")[0][0]
    joiners = q("select count(*) from hr.employees where join_date >= '2026-10-01' and join_date < '2026-11-01'")[0][0]
    leavers = q("select count(*) from hr.employees where exit_date >= '2026-10-01' and exit_date < '2026-11-01'")[0][0]
    assert r["headline"]["Headcount, end of month"] == f"{start + joiners - leavers:,}" and r["headline"]["Joiners / leavers"] == f"{joiners} / {leavers}"
    html = Path(settings.REPORTS_DIR, r["files"]["html"]).read_text()
    assert "Monthly HR report: October 2026" in html and "Headcount by department" in html and html.count("<svg") == 6 and html.count("<table") >= 11
    pdf = pymupdf.open(Path(settings.REPORTS_DIR, r["files"]["pdf"]))
    text_pdf = "".join(p.get_text() for p in pdf)
    assert len(pdf) >= 4 and "Monthly HR report: October 2026" in text_pdf and f"{start + joiners - leavers}" in text_pdf and "Late rate" in text_pdf
    assert Path(settings.REPORTS_DIR, r["files"]["pdf"]).stat().st_size < 600_000  # fonts subset and compressed


def test_report_sections_follow_the_role(c):
    base = call(c, report.generate, ctx_of(HR_EXEC), "2026-10")
    pay = call(c, report.generate, ctx_of(PAYROLL), "2026-10")
    full = call(c, report.generate, ctx_of(HR_MANAGER), "2026-10")
    assert (base["variant"], pay["variant"], full["variant"]) == ("base", "pay", "pay-div")
    read = lambda r: Path(settings.REPORTS_DIR, r["files"]["html"]).read_text()  # noqa: E731
    assert "Payroll, October 2026" not in read(base) and "Gender by department" not in read(base) and "BDT" not in read(base)
    assert "Payroll, October 2026" in read(pay) and "Gender by department" not in read(pay)
    assert "Payroll, October 2026" in read(full) and "Gender by department" in read(full)


def test_report_download_is_limited_to_variants_the_caller_may_see(c):
    full = c.post("/api/v1/reports/monthly", json={"month": "2026-10"}, headers=hdr(c, HR_MANAGER)).json()
    assert c.post("/api/v1/reports/monthly", json={"month": "2026-10"}, headers=hdr(c, HR_EXEC)).json()["variant"] == "base"
    name = full["files"]["pdf"]
    ok = c.get(f"/api/v1/reports/monthly/{name}", headers=hdr(c, HR_MANAGER))
    assert ok.status_code == 200 and ok.headers["content-type"] == "application/pdf" and ok.content[:4] == b"%PDF"
    assert c.get(f"/api/v1/reports/monthly/{name}", headers=hdr(c, HR_EXEC)).status_code == 404  # does not reveal that the payroll variant exists
    assert c.get(f"/api/v1/reports/monthly/{name}", headers=hdr(c, PAYROLL)).status_code == 404  # payroll officer may not see the diversity section
    assert c.get(f"/api/v1/reports/monthly/{name}", headers=hdr(c, EMPLOYEE)).status_code == 403
    for bad in ("../../.env", "..%2F..%2F.env", "monthly_2026-10_base.exe", "monthly_2026-10_all.pdf", "x.pdf", "monthly_2026-99_base.pdf"):
        assert c.get(f"/api/v1/reports/monthly/{bad}", headers=hdr(c, HR_MANAGER)).status_code == 404


def test_report_month_validation(c):
    h = hdr(c, HR_EXEC)
    assert c.post("/api/v1/reports/monthly", json={"month": "2027-03"}, headers=h).status_code == 422  # future
    assert c.post("/api/v1/reports/monthly", json={"month": "2026-13"}, headers=h).status_code == 422
    assert c.post("/api/v1/reports/monthly", json={"month": "2024-05"}, headers=h).status_code == 422
    assert c.post("/api/v1/reports/monthly", json={}, headers=h).json()["month"] == "2026-10"  # default: last full month


def test_report_generation_has_zero_write_paths(c):
    """Every statement during generation is a SELECT or a session SET, except the audit row that records the report itself."""
    seen: list[str] = []
    engine = db._maker.kw["bind"].sync_engine
    listener = lambda conn, cursor, statement, params, ctx, many: seen.append(statement)  # noqa: E731
    event.listen(engine, "before_cursor_execute", listener)
    try:
        call(c, report.generate, ctx_of(HR_MANAGER), "2026-10")
    finally:
        event.remove(engine, "before_cursor_execute", listener)
    writes = [s for s in seen if not s.lstrip().upper().startswith(("SELECT", "SET ", "SHOW"))]
    assert seen and writes and all(re.match(r"\s*INSERT INTO audit\.events", s) for s in writes), writes  # the only writes are audit rows (each query and the report are audited)


def test_report_does_not_change_any_hr_data(c):
    tables = ["hr.employees", "hr.attendance_records", "hr.leave_requests", "hr.leave_balances", "hr.applications", "hr.payroll_records", "approval.requests"]
    snap = lambda: [q(f"select count(*), md5(string_agg(t::text, '' order by t::text)) from {t} t")[0] for t in tables]  # noqa: E731
    before = snap()
    call(c, report.generate, ctx_of(HR_MANAGER), "2026-10")
    assert snap() == before


# ---- charts (data-viz rules) --------------------------------------------------------------------------------------------------
def test_charts_are_valid_accessible_svg_with_hover_titles_and_escaped_text():
    labels = ["Finance & Accounts", "R&D <x>", "Ops"]
    svg = charts.hbar("Headcount by department", labels, [10, 7, 3])
    root = ET.fromstring(svg)  # valid XML even with & and < in labels
    ns = {"s": "http://www.w3.org/2000/svg"}
    assert root.get("role") == "img" and root.find("s:title", ns).text == "Headcount by department" and root.find("s:desc", ns) is not None
    assert len(root.findall(".//s:path", ns)) == 3 and all(p.find("s:title", ns) is not None for p in root.findall(".//s:path", ns))
    assert "Finance &amp; Accounts" in svg and "var(--s1)" in svg and "prefers-color-scheme:dark" in svg


def test_print_theme_uses_literal_colours_and_dark_mode_is_a_selected_palette():
    light = charts.hbar("t", ["a", "b"], [2, 1], theme="light")
    assert "var(" not in light and charts.LIGHT["s1"] in light
    assert charts.LIGHT["s1"] != charts.DARK["s1"] and charts.LIGHT["s2"] != charts.DARK["s2"]  # dark steps are selected, not an automatic flip
    assert re.fullmatch(r"#[0-9a-f]{6}", charts.LIGHT["s1"]) and charts.DARK["surface"] == "#191919"


def test_two_series_chart_has_a_legend_and_uses_fixed_slots_in_order():
    svg = charts.columns("Joiners and leavers", ["Jan", "Feb"], [("Joiners", [3, 4]), ("Leavers", [1, 0])])
    assert "Joiners" in svg and "Leavers" in svg and svg.index("var(--s1)") < svg.index("var(--s2)")
    with pytest.raises(AssertionError):
        charts.columns("x", ["a"], [("a", [1]), ("b", [1]), ("c", [1])])  # never a third cycled hue


def test_funnel_uses_the_ordinal_ramp_and_scale_ticks_are_clean():
    svg = charts.hbar("Funnel", ["Applied", "Shortlisted", "Interview", "Offered"], [76, 9, 5, 3], ramp=True)
    assert [svg.index(f"var(--o{i})") for i in (1, 2, 3, 4)] == sorted(svg.index(f"var(--o{i})") for i in (1, 2, 3, 4))
    assert [charts.nice_max(v) for v in (0, 7, 9.2, 56, 154.4)] == [1, 8, 10, 60, 200]


def test_empty_data_still_renders():
    for svg in (charts.hbar("t", [], []), charts.columns("t", [], [("a", [])]), charts.line("t", [], [])):
        ET.fromstring(svg)


# ---- the agent ---------------------------------------------------------------------------------------------------------------------
def stream(c, url, headers, body):
    with c.stream("POST", url, json=body, headers=headers) as r:
        assert r.status_code == 200
        return [line for line in r.iter_lines() if line.startswith("event: ")]


def test_agent_runs_a_query_and_a_refused_query_does_not_crash_the_run():
    model = scripted(tool_call("task", {"description": "x", "subagent_type": "workforce-intelligence"}, "t1"),
                     tool_call("execute_readonly_sql", {"sql": "select * from hr.employees"}, "k1"),
                     tool_call("execute_readonly_sql", {"sql": "select department, headcount from v_headcount order by headcount desc limit 3"}, "k2"),
                     AIMessage("Engineering is the largest."), AIMessage("Engineering has 56 people."))
    with TestClient(create_app(model=model)) as cl:
        h = hdr(cl, HR_EXEC)
        tid = cl.post("/api/v1/threads", headers=h).json()["thread_id"]
        events = stream(cl, f"/api/v1/threads/{tid}/messages", h, {"text": "Which department is largest?"})
        assert events[-1] == "event: done" and "event: error" not in events
        state = cl.get(f"/api/v1/threads/{tid}", headers=h).json()
    assert "Engineering" in state["messages"][-1]["content"]
    audit_rows = q("select status from audit.events where action in ('tool:execute_readonly_sql') order by id desc limit 2")
    assert len(audit_rows) == 2


def test_tool_sets_by_role_and_no_tool_can_write():
    from hr_agent.agents.subagents.workforce_intelligence import spec, tools_for
    for role in ("employee", "manager"):
        assert tools_for(role) == [] and spec(role) is None
    base = {"list_analytics_views", "execute_readonly_sql", "start_monthly_report", "get_report_status"}
    assert {t.name for t in tools_for("payroll_officer")} == base
    for role in ("hr_executive", "hr_manager"):  # Phase 7: HR roles also get the forecast and the anonymous-feedback aggregates (both read-only)
        assert {t.name for t in tools_for(role)} == base | {"forecast_headcount", "get_feedback_summary"}
    for role in ("hr_executive", "hr_manager", "payroll_officer"):
        assert "interrupt_on" not in spec(role)  # read-only: no confirm card needed
    with pytest.raises(Forbidden):
        catalog.describe(ctx_of(EMPLOYEE))


def test_every_sql_example_in_the_skills_runs():
    blocks = [b for p in Path("company_context/skills/workforce-intelligence").rglob("SKILL.md") for b in re.findall(r"```sql\n(.*?)\n```", p.read_text(), re.S)]
    assert len(blocks) >= 5
    with TestClient(create_app(model=scripted(AIMessage("unused")))) as own:  # own client: an earlier test's client closing resets the shared pool
        for sql in blocks:
            assert call(own, service.run_sql, ctx_of(HR_MANAGER), sql)["row_count"] >= 0, sql
