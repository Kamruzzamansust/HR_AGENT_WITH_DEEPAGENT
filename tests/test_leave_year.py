"""Leave balances are opened when first needed: a new year (with carry-forward once the old year is over) and new hires."""
import asyncio
from datetime import date

import pytest
from sqlalchemy import text

from hr_agent.core import clock, db
from hr_agent.core.db import get_admin_engine as get_engine
from hr_agent.modules.leave import balances
from test_api import USERS, sql


def write(q, **p):
    with get_engine().begin() as c:
        c.execute(text(q), p)


@pytest.fixture
def emp():
    eid = sql("select e.id from hr.employees e join hr.users u on u.employee_id=e.id where lower(u.email)=lower(:e)", e=USERS["employee"])[0][0]
    yield eid
    write("delete from hr.leave_balances where employee_id=:e and year >= 2027", e=eid)


def test_next_year_opens_in_december_without_carry_forward_and_adds_it_once_the_year_is_over(emp, monkeypatch):
    unused = sql("select entitled - used - pending from hr.leave_balances where employee_id=:e and year=2026 and leave_type='annual'", e=emp)[0][0]
    cap = sql("select carry_forward_max from hr.leave_policies where leave_type='annual'")[0][0]
    seen = {}

    async def scenario():  # one event loop for the async engine
        db.configure(db.make_async_engine())
        try:
            monkeypatch.setattr(clock, "today", lambda: date(2026, 12, 1))
            await balances.ensure_now(emp, 2027)
            seen["december"] = sql("select entitled, carried_forward from hr.leave_balances where employee_id=:e and year=2027 and leave_type='annual'", e=emp)[0]
            seen["types"] = {r[0] for r in sql("select leave_type from hr.leave_balances where employee_id=:e and year=2027", e=emp)}
            monkeypatch.setattr(clock, "today", lambda: date(2027, 1, 2))
            await balances.ensure_now(emp, 2027)
            await balances.ensure_now(emp, 2027)  # twice: carried once
        finally:
            db.configure(None)
    asyncio.run(scenario())
    assert seen["december"] == (18, None) and "casual" in seen["types"]
    assert sql("select entitled, carried_forward from hr.leave_balances where employee_id=:e and year=2027 and leave_type='annual'", e=emp)[0] == (18 + min(cap, unused), min(cap, unused))


def test_annual_leave_is_pro_rated_for_a_mid_year_joiner():
    assert balances.annual_prorata(18, date(2027, 7, 1), 2027) == 9
    assert balances.annual_prorata(18, date(2020, 1, 1), 2027) == 18


def test_carry_forward_counts_a_year_in_which_the_person_never_opened_leave(emp, monkeypatch):
    """No 2027 row (never viewed or applied for leave that year): 2028 still gets 2027's unused leave carried forward."""
    cap = sql("select carry_forward_max from hr.leave_policies where leave_type='annual'")[0][0]

    async def scenario():
        db.configure(db.make_async_engine())
        try:
            monkeypatch.setattr(clock, "today", lambda: date(2028, 1, 2))
            await balances.ensure_now(emp, 2028)
        finally:
            db.configure(None)
    asyncio.run(scenario())
    assert sql("select entitled, used, carried_forward from hr.leave_balances where employee_id=:e and year=2027 and leave_type='annual'", e=emp)[0] == (18, 0, None)
    assert sql("select entitled, carried_forward from hr.leave_balances where employee_id=:e and year=2028 and leave_type='annual'", e=emp)[0] == (18 + min(cap, 18), min(cap, 18))
