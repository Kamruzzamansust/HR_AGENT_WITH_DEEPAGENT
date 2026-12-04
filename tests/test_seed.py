"""Sanity checks on the seeded fictional company. Needs the DB in .env to be seeded first."""
import json
from pathlib import Path

import pytest
from sqlalchemy import text

from hr_agent.core.db import get_admin_engine as get_engine  # set-up and clean-up run as the owner; the API under test is hr_app

TRUTH = json.loads(Path("data/seed_truth.json").read_text())


@pytest.fixture(scope="module")
def q():
    with get_engine().connect() as c:
        yield lambda sql, **p: c.execute(text(sql), p).all()


def one(q, sql, **p):
    return q(sql, **p)[0][0]


def test_headcount(q):
    assert one(q, "select count(*) from hr.employees") == 180
    assert one(q, "select count(*) from hr.employees where status='resigned'") == 6
    assert one(q, "select count(*) from hr.employees where status='onboarding'") == 2


def test_all_roles_have_a_user(q):
    roles = {r[0] for r in q("select distinct role from hr.users")}
    assert roles == {"employee", "manager", "hr_executive", "hr_manager", "payroll_officer", "sysadmin"}


def test_org_tree_is_valid(q):
    assert one(q, "select count(*) from hr.employees where manager_id is null") == 1  # only the CEO
    assert one(q, "select count(*) from hr.employees e join hr.employees m on m.id=e.manager_id where m.status='resigned' and e.status<>'resigned'") == 0


def test_no_attendance_after_exit_or_before_join(q):
    assert one(q, "select count(*) from hr.attendance_records a join hr.employees e on e.id=a.employee_id "
                  "where a.work_date < e.join_date or (e.exit_date is not null and a.work_date > e.exit_date)") == 0
    assert one(q, "select count(*) from hr.attendance_records where extract(dow from work_date) in (5,6)") == 0  # Fri/Sat off


def test_leave_balances_sane(q):
    assert one(q, "select count(*) from hr.leave_balances where used < 0 or pending < 0") == 0
    over = one(q, "select count(*) from hr.leave_balances where used + pending > entitled and leave_type <> 'unpaid'")
    assert over <= 2  # only the deliberate exception case(s)


def test_pending_leave_has_approval_row(q):
    assert one(q, "select count(*) from hr.leave_requests where status='pending'") == one(q, "select count(*) from approval.requests where status='pending'")


def test_payroll_arithmetic_and_planted_errors(q):
    bad = one(q, "select count(*) from hr.payroll_records where net_pay <> gross + overtime_pay - absence_deduction - tax - other_deduction")
    assert bad == 1  # exactly the planted net_pay_arithmetic_error
    kinds = {d["kind"] for d in TRUTH["payroll_discrepancies"]}
    assert {"paid_after_resignation", "absence_not_deducted", "overtime_paid_without_attendance"} <= kinds


def test_planted_scenarios_exist(q):
    assert len(TRUTH["probation_ending_within_7_days_no_evaluation"]) == 3
    assert one(q, "select count(*) from hr.employees where status='probation' and probation_end between :a and :b",
               a="2026-11-27", b="2026-12-04") == 3
    assert one(q, "select count(*) from hr.employees where employment_type='contract' and contract_end < '2026-11-27' and status='active'") == 2
    assert len(TRUTH["prompt_injection_candidate_ids"]) == 3


def test_placeholders_only_and_restricted_fields_are_encrypted(q):
    from hr_agent.core import crypto
    rows = q("select nid_number, tin_number, bank_account from hr.employees where code like 'EMP-%'")
    assert rows and all(v.startswith(crypto.PREFIX) for r in rows for v in r)  # no plain national ID, tax ID or bank account in the table
    assert all(crypto.decrypt(r[0]).startswith("[FAKE-NID-") and crypto.decrypt(r[2]).startswith("[FAKE-ACCT-") for r in rows)
    assert one(q, "select count(*) from hr.employees where email not like '%@meghnadigital.example'") == 0
