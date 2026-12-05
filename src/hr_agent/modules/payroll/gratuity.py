"""Monthly gratuity provision (S2 carry-over): what the company would owe in gratuity if everyone employed at a month end left then.

Recalculated in full each month from the effective-dated salary history and the gratuity policy (`Policy.gratuity`, the run's policy
version): years of service at the month end (`rules.service_years`), the base on that day, the tier reached, and nothing for anyone
under `min_service_years`. Separation types the policy excludes (dismissal) are ignored: a provision assumes people leave normally.
The journal posts the change against the figure it last posted (`hr.gratuity_postings`, written by `posted` the first time the journal
of a month handed to Finance is exported; an approved run's journal is a preview that stores nothing): debit gratuity expense, credit the gratuity liability, a fall reverses it. So the liability account always ends at
the latest provision, whatever changed in between (a late exit date, a backdated change), and the first posting books the whole opening
balance. Re-exporting a month gives the same lines. A month exported after a later one posts nothing (the later posting already moved
the balance), and so does any month before the newest handed-off run while nothing is posted yet: the chain starts at the newest month,
never at an old journal Finance booked before gratuity lines existed. Nothing is paid here.

Shortcut: gratuity paid in a final settlement also lowers the next month's provision, so the movement mixes payments and accruals;
split them when Finance needs a separate release line.
"""
import calendar
from datetime import date

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac
from hr_agent.core.errors import Invalid
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.payroll import policy, rules


def month_end(year: int, month: int) -> date:
    return date(year, month, calendar.monthrange(year, month)[1])


async def _policy_for(s: AsyncSession, year: int, month: int) -> policy.Policy:
    v = (await s.execute(text("select policy_version from hr.payroll_runs where year=:y and month=:m"), {"y": year, "m": month})).scalar()
    return await policy.at_version(s, v) if v else (await policy.current(s))[1]


async def liability(s: AsyncSession, year: int, month: int) -> dict[int, dict]:
    """Per employee employed at the month end: {code, name, years, base, amount}."""
    on = month_end(year, month)
    pol = await _policy_for(s, year, month)
    g = pol.gratuity
    if not g.enabled:
        return {}
    rows = (await s.execute(text(
        "select e.id, e.code, e.full_name, e.join_date, (select h.new_gross from hr.salary_history h where h.employee_id=e.id and h.effective_date <= :d "
        "order by h.effective_date desc, h.id desc limit 1) from hr.employees e where e.status <> 'onboarding' and e.join_date <= :d "
        "and (e.exit_date is null or e.exit_date > :d)"), {"d": on})).all()
    out = {}
    for eid, code, name, join, gross in rows:
        if not gross:
            continue
        years = rules.service_years(join, on, g.count_part_year_over_months)
        base = policy.base_amount(gross, g.base, pol.salary_structure)
        amount = rules.gratuity(base, years, g.tiers) if years >= g.min_service_years else 0
        out[eid] = {"employee_code": code, "employee_name": name, "years": years, "base": base, "amount": amount}
    return out


async def posted(s: AsyncSession, year: int, month: int, *, persist: bool = True) -> tuple[int, int]:
    """(provision posted for this month end, the posted figure it moves from). Written once, inside the caller's transaction, when
    `persist` (the run is handed to Finance); otherwise worked out the same way and not stored, so a run reopened before hand-off is fresh."""
    q = "select liability, previous from hr.gratuity_postings where year=:y and month=:m"
    if row := (await s.execute(text(q), {"y": year, "m": month})).first():
        return int(row[0]), int(row[1])
    if persist:
        await s.execute(text("select pg_advisory_xact_lock(hashtext('hr.gratuity_postings'))"))  # one writer: two exports cannot both post
        if row := (await s.execute(text(q), {"y": year, "m": month})).first():
            return int(row[0]), int(row[1])
    n = year * 12 + month
    prev = int((await s.execute(text("select liability from hr.gratuity_postings where year * 12 + month < :n order by year desc, month desc limit 1"),
                                {"n": n})).scalar() or 0)
    later = (await s.execute(text("select 1 from hr.gratuity_postings where year * 12 + month > :n"), {"n": n})).first()
    if not later and not (await s.execute(text("select 1 from hr.gratuity_postings"))).first() and (await s.execute(text(
            "select 1 from hr.payroll_runs where status='handed_to_finance' and year * 12 + month > :n"), {"n": n})).first():
        return prev, prev  # nothing posted yet and a later month is handed off: an old journal (booked without gratuity) never starts the chain
    now = prev if later else sum(x["amount"] for x in (await liability(s, year, month)).values())
    if persist:
        await s.execute(text("insert into hr.gratuity_postings (year, month, liability, previous, created_at) values (:y,:m,:l,:p,:t)"),
                        {"y": year, "m": month, "l": now, "p": prev, "t": clock.now()})
    return now, prev


async def provision(ctx: HRRequestContext, year: int, month: int) -> dict:
    """The payroll officer's view: per person, this month end against the last."""
    rbac.authorize(ctx, "payroll.prepare")
    if not 2000 <= year <= 2100 or not 1 <= month <= 12:
        raise Invalid("Give a valid year and month.")
    py, pm = (year - 1, 12) if month == 1 else (year, month - 1)
    async with db.session() as s, s.begin():
        now, before = await liability(s, year, month), await liability(s, py, pm)
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="payroll.gratuity_provision", target=f"{year}-{month:02d}", status="ok", meta=None))
    people = [{**x, "previous": before.get(eid, {}).get("amount", 0), "change": x["amount"] - before.get(eid, {}).get("amount", 0)} for eid, x in now.items()]
    people += [{**x, "years": x["years"], "amount": 0, "previous": x["amount"], "change": -x["amount"]} for eid, x in before.items() if eid not in now and x["amount"]]
    total, prev = sum(x["amount"] for x in now.values()), sum(x["amount"] for x in before.values())
    return {"period": f"{year}-{month:02d}", "as_of": month_end(year, month).isoformat(), "liability": total, "previous": prev, "movement": total - prev,
            "people": sorted(people, key=lambda x: x["employee_code"]),
            "note": "If everyone employed at the month end left then (not dismissed). The journal posts the change against the figure it last posted, "
                    "so its movement can differ from this one. HR/legal confirm the gratuity policy."}
