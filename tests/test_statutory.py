"""Stage S2: payment details (maker-checker), guarded payment files, tax certificate, salary statement, journal, parallel-run check, WPPF.
All numbers here are made up; account and wallet numbers are fake test values."""
import csv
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
from hr_agent.core import clock, crypto
from hr_agent.core.db import get_admin_engine as get_engine
from hr_agent.core.errors import Conflict, Invalid, NotAllowed, NotFound
from hr_agent.core.rbac import Forbidden
from hr_agent.main import create_app
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.payroll import payments, policy, wppf

TODAY = date(2026, 11, 27)
PAID = (2026, 10)  # seeded run, handed to Finance
DRAFT = (2026, 11)  # seeded draft
USERS = json.loads(Path("data/seed_truth.json").read_text())["test_users"]
HR_MANAGER, PAYROLL, EMPLOYEE, HR_EXEC = (USERS[k] for k in ("hr_manager", "payroll_officer", "employee", "hr_executive"))
TABLES = ("hr.wppf_shares", "hr.wppf_years", "hr.payment_files", "hr.payment_details", "hr.pay_policies", "hr.notifications", "approval.requests")


def q(sql, **p):
    with get_engine().connect() as c:
        return c.execute(text(sql), p).all()


def ctx_of(email) -> HRRequestContext:
    r = q("select u.id, u.role, e.id, e.department_id from hr.users u join hr.employees e on e.id=u.employee_id where lower(u.email)=:e", e=email.lower())[0]
    return HRRequestContext(tenant_id="meghna", user_id=str(r[0]), employee_id=r[2], role=r[1], department_id=r[3], email=email)


@pytest.fixture(autouse=True)
def sandbox(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: TODAY)
    mx = {t: q(f"select coalesce(max(id),0) from {t}")[0][0] for t in TABLES}
    accounts = q("select id, bank_account, bank_account_index from hr.employees")
    yield
    with get_engine().begin() as c:
        c.execute(text("set local session_replication_role = replica"))
        for t in TABLES:
            c.execute(text(f"delete from {t} where id > :i"), {"i": mx[t]})
        c.execute(text("update hr.employees set bank_account=:a, bank_account_index=:x where id=:i"), [{"i": i, "a": a, "x": x} for i, a, x in accounts])


@pytest.fixture(scope="module")
def c():
    with TestClient(create_app(model=scripted(AIMessage("unused")))) as client:
        yield client


def call(c, fn, *a, **k):
    return c.portal.call(lambda: fn(*a, **k))


_TOKENS: dict = {}


def hdr(c, email):
    if email not in _TOKENS:
        _TOKENS[email] = {"Authorization": f"Bearer {c.post('/api/v1/auth/dev-token', json={'email': email}).json()['access_token']}"}
    return _TOKENS[email]


def approve(c, approval_id, who=HR_MANAGER):
    r = c.post(f"/api/v1/approvals/{approval_id}/decide", json={"decision": "approve"}, headers=hdr(c, who))
    assert r.status_code == 200, r.text


def paid_staff(n=3):
    """People in the handed-off run with positive net pay, none of them a test user."""
    return [r[0] for r in q("select e.code from hr.payroll_records p join hr.payroll_runs u on u.id=p.run_id join hr.employees e on e.id=p.employee_id "
                            "where u.year=:y and u.month=:m and p.net_pay > 0 and not exists (select 1 from hr.users x where x.employee_id=e.id and x.role <> 'employee') "
                            "order by e.code limit :n", y=PAID[0], m=PAID[1], n=n)]


def code_of(email):
    return q("select e.code from hr.employees e where e.id=:i", i=ctx_of(email).employee_id)[0][0]


def set_account(code, account):
    with get_engine().begin() as conn:
        conn.execute(text("update hr.employees set bank_account=:a, bank_account_index=:x where code=:c"),
                     {"a": crypto.encrypt(account), "x": crypto.blind_index(account), "c": code})


def set_details(code, method="bank", routing="000000000", wallet=None, account=None):
    """Directly on record, for the file tests (the change workflow has its own test). Numbers are fake."""
    if account:
        set_account(code, account)
    with get_engine().begin() as conn:
        conn.execute(text("insert into hr.payment_details (employee_id, method, routing_number, wallet_number, wallet_index, updated_at) "
                          "select id, :m, :r, :w, :x, now() from hr.employees where code=:c on conflict (employee_id) do update set method=excluded.method, "
                          "routing_number=excluded.routing_number, wallet_number=excluded.wallet_number, wallet_index=excluded.wallet_index"),
                     {"c": code, "m": method, "r": routing, "w": crypto.encrypt(wallet) if wallet else None, "x": crypto.blind_index(wallet) if wallet else None})


# ---- payment details ----------------------------------------------------------------------------------------------------------------------
def test_a_payment_details_change_needs_the_hr_managers_approval_and_is_never_self_service(c):
    a, b = paid_staff(2)
    with pytest.raises(Forbidden):
        call(c, payments.view, ctx_of(EMPLOYEE), a)
    body = {"method": "bank", "routing_number": "123456789", "account_number": "9900112233", "reason": "moved to a new bank"}
    assert c.post(f"/api/v1/payroll/payment-details/{a}", json={**body, "routing_number": "12345"}, headers=hdr(c, HR_EXEC)).status_code == 422
    assert c.post(f"/api/v1/payroll/payment-details/{a}", json={**body, "method": "bkash", "wallet_number": "12345"}, headers=hdr(c, HR_EXEC)).status_code == 422
    with pytest.raises(NotAllowed):
        call(c, payments.propose_change, ctx_of(HR_EXEC), code_of(HR_EXEC), payments.DetailsIn(**body))
    # an account already on record for someone else is refused
    taken = "5500112233"
    set_account(b, taken)
    with pytest.raises(Conflict, match="another person"):
        call(c, payments.propose_change, ctx_of(HR_EXEC), a, payments.DetailsIn(**{**body, "account_number": taken}))
    set_details(b, method="bkash", routing=None, wallet="01700000009")  # so is a wallet
    with pytest.raises(Conflict, match="another person"):
        call(c, payments.propose_change, ctx_of(HR_EXEC), a, payments.DetailsIn(method="bkash", wallet_number="01700000009", reason="new wallet"))
    r = c.post(f"/api/v1/payroll/payment-details/{a}", json=body, headers=hdr(c, HR_EXEC))
    assert r.status_code == 201, r.text
    aid = r.json()["approval_id"]
    # nothing changed yet, the stored request holds no plain number, and the assistant never sees even the last four
    assert c.get(f"/api/v1/payroll/payment-details/{a}", headers=hdr(c, PAYROLL)).json()["pending_approval_id"] == aid
    assert "9900112233" not in json.dumps(q("select payload from approval.requests where id=:i", i=aid)[0][0])
    agent = next(x for x in call(c, approvals.list_pending, ctx_of(HR_MANAGER), for_agent=True) if x["id"] == aid)
    assert not {"new_account", "account_number_enc", "new_routing_number", "now"} & set(agent)
    with pytest.raises(Conflict, match="waiting"):
        call(c, payments.propose_change, ctx_of(PAYROLL), a, payments.DetailsIn(**body))
    approve(c, aid)
    v = c.get(f"/api/v1/payroll/payment-details/{a}", headers=hdr(c, PAYROLL))
    assert v.headers["cache-control"] == "no-store"
    v = v.json()
    assert (v["method"], v["routing_number"], v["pending_approval_id"]) == ("bank", "123456789", None) and v["account_number"].endswith("2233") and "9900" not in v["account_number"]
    stored = q("select bank_account, bank_account_index from hr.employees where code=:c", c=a)[0]
    assert crypto.decrypt(stored[0]) == "9900112233" and stored[1] == crypto.blind_index("9900112233")
    assert q("select count(*) from hr.notifications n join hr.employees e on e.id=n.employee_id where e.code=:c and n.title='Salary payment details changed'", c=a)[0][0] == 1


# ---- payment files --------------------------------------------------------------------------------------------------------------------------
def test_a_payment_file_is_approved_then_downloaded_once_by_the_requester_only(c):
    a, b, d = paid_staff(3)
    set_details(a, routing="111111111", account="1100000001")
    set_details(b, method="bkash", routing=None, wallet="01711000000")
    name = q("select full_name from hr.employees where code=:c", c=d)[0][0]
    with get_engine().begin() as conn:  # a name that would run as a spreadsheet formula
        conn.execute(text("update hr.employees set full_name='=HYPERLINK(1)' where code=:c"), {"c": d})
    try:
        set_details(d, routing="222222222", account="1100000002")
        with pytest.raises(Conflict, match="handed to Finance"):
            call(c, payments.request_file, ctx_of(PAYROLL), *DRAFT, "bank")
        with pytest.raises(Forbidden):
            call(c, payments.request_file, ctx_of(HR_EXEC), *PAID, "bank")
        r = c.post("/api/v1/payroll/payment-files", json={"year": PAID[0], "month": PAID[1], "kind": "bank"}, headers=hdr(c, PAYROLL))
        assert r.status_code == 201, r.text
        f = r.json()
        net = dict(q("select e.code, p.net_pay from hr.payroll_records p join hr.payroll_runs u on u.id=p.run_id join hr.employees e on e.id=p.employee_id "
                     "where u.year=:y and u.month=:m", y=PAID[0], m=PAID[1]))
        assert f["people"] == 2 and f["total"] == net[a] + net[d] and b not in f["exceptions"] and a not in f["exceptions"]
        with pytest.raises(Conflict, match="already"):
            call(c, payments.request_file, ctx_of(PAYROLL), *PAID, "bank")
        # details changed while it waits: asking again replaces it (the old approval is cancelled, the old file stale)
        set_details(a, routing="333333333", account="1100000001")
        f2 = call(c, payments.request_file, ctx_of(PAYROLL), *PAID, "bank")
        assert q("select status from hr.payment_files where id=:i", i=f["file_id"])[0][0] == "stale"
        assert q("select status from approval.requests where id=:i", i=f["approval_id"])[0][0] == "cancelled"
        set_details(a, routing="111111111", account="1100000001")
        f = call(c, payments.request_file, ctx_of(PAYROLL), *PAID, "bank")
        assert q("select status from hr.payment_files where id=:i", i=f2["file_id"])[0][0] == "stale"
        assert c.get(f"/api/v1/payroll/payment-files/{f['file_id']}/download", headers=hdr(c, PAYROLL)).status_code == 409  # not approved yet
        approve(c, f["approval_id"])
        # only the requester downloads; to anyone else it does not exist
        assert c.get(f"/api/v1/payroll/payment-files/{f['file_id']}/download", headers=hdr(c, HR_MANAGER)).status_code in (403, 404)
        r = c.get(f"/api/v1/payroll/payment-files/{f['file_id']}/download", headers=hdr(c, PAYROLL))
        assert r.status_code == 200 and r.headers["cache-control"] == "no-store" and "attachment" in r.headers["content-disposition"]
        rows = list(csv.reader(io.StringIO(r.text)))
        assert rows[0][:4] == ["Routing Number", "Account Number", "Account Name", "Amount"] and len(rows) == 3
        line = {x[5]: x for x in rows[1:]}
        assert line[a][0] == "111111111" and int(line[a][3]) == net[a] and line[a][4] == f"Salary {PAID[0]}-{PAID[1]:02d}"
        assert line[d][2] == "'=HYPERLINK(1)"
        assert c.get(f"/api/v1/payroll/payment-files/{f['file_id']}/download", headers=hdr(c, PAYROLL)).status_code == 409  # once
        listed = c.get("/api/v1/payroll/payment-files", params={"year": PAID[0], "month": PAID[1]}, headers=hdr(c, PAYROLL)).json()
        assert listed[0]["status"] == "downloaded" and len(listed[0]["sha256"]) == 64
        assert q("select meta->>'sha256' from audit.events where action='payroll.payment_file_download' order by id desc limit 1")[0][0] == listed[0]["sha256"]
        # the wallet file holds the wallet person; details changed after approval stop the download
        w = call(c, payments.request_file, ctx_of(PAYROLL), *PAID, "wallet")
        assert w["people"] == 1
        approve(c, w["approval_id"])
        set_details(b, method="nagad", routing=None, wallet="01811000000")
        set_details(a, method="bkash", routing=None, wallet="01911000000")
        with pytest.raises(Conflict, match="changed"):
            call(c, payments.download, ctx_of(PAYROLL), w["file_id"])
    finally:
        with get_engine().begin() as conn:
            conn.execute(text("update hr.employees set full_name=:n where code=:c"), {"n": name, "c": d})


# ---- certificate, statement, journal ------------------------------------------------------------------------------------------------------
def test_the_tax_certificate_is_the_employees_own_or_printed_by_payroll(c):
    r = c.get("/api/v1/payslips/me/tax-certificate/2026-27", headers=hdr(c, EMPLOYEE))
    assert r.status_code == 200, r.text
    assert r.content[:4] == b"%PDF" and r.headers["cache-control"] == "no-store"
    assert c.get("/api/v1/payslips/me/tax-certificate/2024-25", headers=hdr(c, EMPLOYEE)).status_code == 404
    assert c.get("/api/v1/payslips/me/tax-certificate/2026", headers=hdr(c, EMPLOYEE)).status_code == 422
    other = paid_staff(1)[0]
    assert c.get(f"/api/v1/payroll/tax-certificates/2026-27/{other}", headers=hdr(c, EMPLOYEE)).status_code == 403
    assert c.get(f"/api/v1/payroll/tax-certificates/2026-27/{other}", headers=hdr(c, PAYROLL)).content[:4] == b"%PDF"


def test_the_salary_statement_lists_everyone_paid_with_tin_and_totals(c):
    assert c.get("/api/v1/payroll/tax-statement", params={"tax_year": "2026-27"}, headers=hdr(c, HR_EXEC)).status_code == 403
    r = c.get("/api/v1/payroll/tax-statement", params={"tax_year": "2026-27"}, headers=hdr(c, PAYROLL))
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    rows = list(csv.reader(io.StringIO(r.text)))
    body, total = rows[1:-1], rows[-1]
    paid = q("select count(distinct p.employee_id), sum(p.tax) from hr.payroll_records p join hr.payroll_runs u on u.id=p.run_id where u.status='handed_to_finance'")[0]
    assert len(body) == paid[0] and int(total[5]) == paid[1] and all(x[2] for x in body)
    one = list(csv.reader(io.StringIO(c.get("/api/v1/payroll/tax-statement", params={"tax_year": "2026-27", "month": 10}, headers=hdr(c, PAYROLL)).text)))
    assert all(x[3] == "1" for x in one[1:-1])


def test_the_journal_balances_and_only_for_an_approved_run(c):
    bad = c.get("/api/v1/payroll/journal", params={"year": PAID[0], "month": PAID[1]}, headers=hdr(c, PAYROLL))
    assert bad.status_code == 409 and "EMP-120" in bad.text  # the seed plants one record whose net pay does not add up
    PAID_CLEAN = (2026, 9)
    r = c.get("/api/v1/payroll/journal", params={"year": PAID_CLEAN[0], "month": PAID_CLEAN[1]}, headers=hdr(c, PAYROLL))
    assert r.status_code == 200, r.text
    rows = list(csv.DictReader(io.StringIO(r.text)))
    assert sum(int(x["debit"]) for x in rows) == sum(int(x["credit"]) for x in rows) > 0
    acc = policy.JournalAccounts()
    net = q("select sum(p.net_pay) from hr.payroll_records p join hr.payroll_runs u on u.id=p.run_id where u.year=:y and u.month=:m", y=PAID_CLEAN[0], m=PAID_CLEAN[1])[0][0]
    assert next(int(x["credit"]) for x in rows if x["account"] == acc.net_pay_payable) == net
    assert c.get("/api/v1/payroll/journal", params={"year": DRAFT[0], "month": DRAFT[1]}, headers=hdr(c, PAYROLL)).status_code == 409


# ---- parallel run ---------------------------------------------------------------------------------------------------------------------------
def test_the_parallel_run_check_finds_each_difference(c):
    recs = q("select e.code, p.gross, p.tax, p.net_pay from hr.payroll_records p join hr.payroll_runs u on u.id=p.run_id join hr.employees e on e.id=p.employee_id "
             "where u.year=:y and u.month=:m order by e.code", y=PAID[0], m=PAID[1])

    def upload(lines, **params):
        body = "Employee_Code,gross,tax,net_pay\n" + "\n".join(",".join(map(str, x)) for x in lines)
        return c.post("/api/v1/payroll/reconcile", params={"year": PAID[0], "month": PAID[1], **params}, content=body,
                      headers={**hdr(c, PAYROLL), "Content-Type": "text/csv"})
    same = upload(recs).json()
    assert same["reconciled"] and same["compared"] == len(recs) and same["fields"] == ["gross", "tax", "net_pay"]
    changed = [list(x) for x in recs[1:]] + [["EMP-99999", 1, 1, 1]]
    changed[0][3] += 5
    r = upload(changed).json()
    assert not r["reconciled"] and r["only_in_old"] == ["EMP-99999"] and r["only_in_run"] == [recs[0][0]]
    assert r["differences"] == [{"employee_code": changed[0][0], "field": "net_pay", "old": changed[0][3], "run": changed[0][3] - 5, "difference": -5}]
    assert upload(changed, tolerance=10).json()["differences"] == []
    for bad in ("employee_code,tax\nEMP-1,1,9", "employee_code,tax\nEMP-1,inf", "employee_code,tax\nEMP-1,nan", "employee_code,tax\nEMP-1,1e400"):
        assert c.post("/api/v1/payroll/reconcile", params={"year": PAID[0], "month": PAID[1]}, content=bad,
                      headers={**hdr(c, PAYROLL), "Content-Type": "text/csv"}).status_code == 422, bad  # extra column, not a finite amount
    assert c.post("/api/v1/payroll/reconcile", params={"year": PAID[0], "month": PAID[1]}, content="name,amount\nx,1",
                  headers={**hdr(c, PAYROLL), "Content-Type": "text/csv"}).status_code == 422
    assert c.post("/api/v1/payroll/reconcile", params={"year": PAID[0], "month": PAID[1]}, content="employee_code,tax\nEMP-1,1",
                  headers={**hdr(c, EMPLOYEE), "Content-Type": "text/csv"}).status_code == 403


# ---- WPPF ----------------------------------------------------------------------------------------------------------------------------------
def test_months_served_counts_completed_months_in_the_year():
    s, e = date(2025, 7, 1), date(2026, 6, 30)
    assert wppf.months_served(date(2020, 1, 1), None, s, e) == 12
    assert wppf.months_served(date(2025, 10, 1), None, s, e) == 9
    assert wppf.months_served(date(2025, 10, 2), None, s, e) == 8
    assert wppf.months_served(date(2020, 1, 1), date(2026, 3, 31), s, e) == 9
    assert wppf.months_served(date(2026, 7, 1), None, s, e) == 0


def test_wppf_is_off_until_turned_on_and_shares_are_recorded_only_on_approval(c):
    with pytest.raises(Invalid, match="turned on"):
        call(c, wppf.propose, ctx_of(PAYROLL), "2025-26", 10_000_000)
    owner = paid_staff(1)[0]
    call(c, policy.save, ctx_of(HR_MANAGER), policy.Policy.model_validate({"wppf": {"enabled": True, "excluded_codes": [owner]}}))
    with pytest.raises(Invalid, match="ends on"):
        call(c, wppf.propose, ctx_of(PAYROLL), "2026-27", 10_000_000)
    with pytest.raises(Forbidden):
        call(c, wppf.propose, ctx_of(EMPLOYEE), "2025-26", 10_000_000)
    assert c.post("/api/v1/payroll/wppf", json={"fund_year": "2025-26", "net_profit": -5}, headers=hdr(c, PAYROLL)).status_code == 422
    r = c.post("/api/v1/payroll/wppf", json={"fund_year": "2025-26", "net_profit": 10_000_000}, headers=hdr(c, PAYROLL))
    assert r.status_code == 201, r.text
    p = r.json()
    assert (p["contribution"], p["participation"], p["welfare"], p["foundation"]) == (500_000, 400_000, 50_000, 50_000)
    assert p["cash"] == round(400_000 * policy.Wppf().cash_percent_of_participation / 100) and p["share"] == p["cash"] // p["members"]
    expected = q("select count(*) from hr.employees where status <> 'onboarding' and join_date <= '2025-09-30' and (exit_date is null or exit_date >= '2026-03-31') "
                 "and code <> :o", o=owner)[0][0]
    assert p["members"] == expected
    assert not q("select 1 from hr.wppf_shares")
    with pytest.raises(Conflict, match="pending"):
        call(c, wppf.propose, ctx_of(PAYROLL), "2025-26", 9_000_000)
    approve(c, p["approval_id"])
    shares = c.get(f"/api/v1/payroll/wppf/{p['id']}/shares", headers=hdr(c, PAYROLL)).json()
    assert len(shares) == p["members"] and {x["amount"] for x in shares} == {p["share"]} and owner not in {x["employee_code"] for x in shares}
    assert c.get("/api/v1/payroll/wppf", headers=hdr(c, PAYROLL)).json()[0]["status"] == "approved"
    with pytest.raises(Conflict, match="approved"):
        call(c, wppf.propose, ctx_of(PAYROLL), "2025-26", 9_000_000)
    with pytest.raises(NotFound):
        call(c, wppf.shares, ctx_of(PAYROLL), 10**9)
