"""Salary tax (tax deducted at source on employment income), from rules that people set for each income year. Nothing is fixed in code: the
government changes slabs, thresholds, the exemption and the rebate in each Finance Act, and HR or Finance enter the new year's numbers here.

How a month's deduction is worked out (the average-rate method of section 86 of the Income Tax Act 2023, kept self-correcting):
1. Project the year's employment income: what earlier runs of the income year paid (gross + overtime + bonuses - unpaid days, plus the company's
   provident fund share if the year's rules make it taxable), this month, and the regular gross for the other months the person is employed.
2. The year's tax on that projection: less the salary exemption (a fraction of income up to a cap), the slabs above the person's threshold
   (general, women and seniors, disability, third gender, freedom fighters, plus an extra amount for a parent of a disabled child),
   less the investment rebate (the lowest of a percent of taxable income, a percent of the declared investment, and a cap), at least the
   minimum tax once income is above the threshold.
3. This month deducts the share of that tax due so far (income to date / projected income) less what earlier runs deducted, never below zero.
   A bonus month, a pay rise or a mid-year rule change is therefore spread over the rest of the year. Finance squares the year at the return.
A month with no tax year on record uses the placeholder rule in `rules.py` (flagged by its version) until someone enters the year.
"""
import calendar
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac
from hr_agent.core.errors import Invalid, NotFound
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.benefits import plans
from hr_agent.modules.payroll import policy, rules

CATEGORIES = ("general", "female_or_senior", "disabled", "third_gender", "freedom_fighter")
Category = Literal["general", "female_or_senior", "disabled", "third_gender", "freedom_fighter"]


class Slab(BaseModel):
    size: int | None = Field(None, gt=0)  # BDT in this band; None = all the rest
    rate: float = Field(ge=0, le=60)  # percent


class Rebate(BaseModel):
    percent_of_income: float = Field(3, ge=0, le=100)
    percent_of_investment: float = Field(10, ge=0, le=100)
    cap: int = Field(750_000, ge=0)


class TaxRules(BaseModel):
    thresholds: dict[Category, int]
    parent_of_disabled_extra: int = Field(50_000, ge=0)
    senior_age: int = Field(65, ge=50, le=80)
    slabs: list[Slab] = Field(min_length=1, max_length=12)
    salary_exempt_fraction: float = Field(1 / 3, ge=0, le=1)
    salary_exempt_cap: int = Field(500_000, ge=0)
    minimum_tax: int = Field(5_000, ge=0)
    rebate: Rebate = Rebate()
    employer_pf_taxable: bool = False

    @model_validator(mode="after")
    def _check(self):
        if set(self.thresholds) != set(CATEGORIES) or any(v < 0 for v in self.thresholds.values()):
            raise ValueError(f"Give a threshold for each of: {', '.join(CATEGORIES)}.")
        if self.slabs[-1].size is not None or any(s.size is None for s in self.slabs[:-1]):
            raise ValueError("Every slab has a size except the last, which takes the rest of the income.")
        return self


class TaxYearIn(BaseModel):
    rules: TaxRules
    source: str = Field(min_length=3, max_length=300)


# Seeded by migration 0029 for 2025-26 and 2026-27 (labelled with its source); kept here so a test can check the arithmetic against it.
PWC_2025_27 = {
    "thresholds": {"general": 400_000, "female_or_senior": 450_000, "disabled": 525_000, "third_gender": 525_000, "freedom_fighter": 550_000},
    "parent_of_disabled_extra": 50_000, "senior_age": 65,
    "slabs": [{"size": 300_000, "rate": 10}, {"size": 400_000, "rate": 15}, {"size": 500_000, "rate": 20}, {"size": 2_000_000, "rate": 25}, {"size": None, "rate": 30}],
    "salary_exempt_fraction": 1 / 3, "salary_exempt_cap": 500_000, "minimum_tax": 5_000,
    "rebate": {"percent_of_income": 3, "percent_of_investment": 10, "cap": 750_000}, "employer_pf_taxable": False,
}


def annual(r: TaxRules, income: int, category: str, parent_of_disabled: bool = False, investment: int = 0) -> dict:
    """The year's tax on employment income. Pure: every number comes from `r`."""
    exempt = min(round(income * r.salary_exempt_fraction), r.salary_exempt_cap)
    taxable = max(income - exempt, 0)
    threshold = r.thresholds[category] + (r.parent_of_disabled_extra if parent_of_disabled else 0)
    rest, gross_tax = max(taxable - threshold, 0), 0.0
    for slab in r.slabs:
        part = rest if slab.size is None else min(rest, slab.size)
        gross_tax += part * slab.rate / 100
        rest -= part
        if rest <= 0:
            break
    rebate = min(taxable * r.rebate.percent_of_income / 100, investment * r.rebate.percent_of_investment / 100, r.rebate.cap)
    tax = max(round(gross_tax - rebate), 0)
    if taxable > threshold:
        tax = max(tax, r.minimum_tax)
    return {"income": income, "exempt": exempt, "taxable": taxable, "threshold": threshold, "tax_before_rebate": round(gross_tax),
            "rebate": round(min(rebate, gross_tax)), "tax": tax}


def category_of(profile_category: str | None, gender: str | None, born: date | None, year_end: date, senior_age: int) -> str:
    """The profile's category, else from gender and age: someone reaching the senior age during the income year counts as senior for it."""
    if profile_category:
        return profile_category
    senior = born is not None and rules.completed_years(born, year_end) >= senior_age
    return "female_or_senior" if (gender or "").lower() == "female" or senior else "general"


async def rules_for(s: AsyncSession, code: str) -> TaxRules | None:
    r = (await s.execute(text("select rules from hr.tax_years where code=:c"), {"c": code})).scalar()
    return TaxRules.model_validate(r) if r else None


def _year_end(months: list[tuple[int, int]]) -> date:
    y, m = months[-1]
    return date(y, m, calendar.monthrange(y, m)[1])


def employed_months(months: list[tuple[int, int]], join: date, exit_: date | None) -> list[tuple[int, int]]:
    return [(y, m) for y, m in months if (y, m) >= (join.year, join.month) and (exit_ is None or (y, m) <= (exit_.year, exit_.month))]


async def monthly(s: AsyncSession, year: int, month: int, people: dict[int, dict]) -> dict[int, int] | None:
    """This month's deduction per employee id. `people[id]` has: income (this month's taxable income), regular (a normal month's), join, exit,
    gender, born. None when the income year has no rules on record (the caller falls back to the placeholder)."""
    code = rules.fiscal_year(year, month)
    r = await rules_for(s, code)
    if r is None:
        return None
    months = rules.fiscal_months(code)
    ids = list(people)
    earlier: dict[int, tuple[int, int, set]] = {}
    for eid, y, m, income, tax_paid in await s.execute(text(
            "select p.employee_id, u.year, u.month, " + rules.TAXABLE_SQL + (" + p.pf_employer" if r.employer_pf_taxable else "") +
            ", p.tax from hr.payroll_records p join hr.payroll_runs u on u.id=p.run_id where p.employee_id = any(:ids) and (u.year, u.month) >= (:fy, :fm) and (u.year, u.month) < (:y, :m)"),
            {"ids": ids, "fy": months[0][0], "fm": months[0][1], "y": year, "m": month}):
        inc, paid, seen = earlier.get(eid, (0, 0, set()))
        earlier[eid] = (inc + income, paid + tax_paid, seen | {(y, m)})
    profiles = {r_[0]: r_[1:] for r_ in await s.execute(text("select employee_id, category, parent_of_disabled, declared_investment from hr.tax_profiles where tax_year=:c and employee_id = any(:ids)"),
                                                        {"c": code, "ids": ids})}
    year_end = _year_end(months)
    out: dict[int, int] = {}
    for eid, p in people.items():
        inc_before, paid_before, seen = earlier.get(eid, (0, 0, set()))
        others = [x for x in employed_months(months, p["join"], p["exit"]) if x > (year, month)]  # only months still to come; a missed past month is not income
        projected = inc_before + p["income"] + p["regular"] * len(others)
        cat, parent, invest = profiles.get(eid, (None, False, 0))
        t = annual(r, projected, category_of(cat, p["gender"], p["born"], year_end, r.senior_age), parent, invest)["tax"]
        due = round(t * (inc_before + p["income"]) / projected) if projected > 0 else 0
        out[eid] = max(due - paid_before, 0)
    return out


# ---- people: tax years and profiles ---------------------------------------------------------------------------------------------------
def _audit(ctx: HRRequestContext, action: str, target: str, meta: dict | None = None) -> AuditEvent:
    return AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action=action, target=target, status="ok", meta=meta)


async def list_years(ctx: HRRequestContext) -> list[dict]:
    rbac.authorize(ctx, "payroll.tax")
    async with db.session() as s:
        rows = (await s.execute(text("select t.code, t.rules, t.source, e.full_name, t.updated_at from hr.tax_years t left join hr.employees e on e.id=t.set_by_id order by t.code desc"))).all()
    return [{"code": r[0], "rules": r[1], "source": r[2], "set_by": r[3], "updated_at": r[4].isoformat()} for r in rows]


async def save_year(ctx: HRRequestContext, code: str, body: TaxYearIn) -> dict:
    rbac.authorize(ctx, "payroll.tax")
    try:
        rules.fiscal_months(code)
    except ValueError as e:
        raise Invalid(str(e)) from None
    async with db.session() as s, s.begin():
        old = (await s.execute(text("select rules from hr.tax_years where code=:c for update"), {"c": code})).scalar()
        new = body.rules.model_dump()
        await s.execute(text("insert into hr.tax_years (code, rules, source, set_by_id, updated_at) values (:c, cast(:r as jsonb), :src, :b, :n) "
                             "on conflict (code) do update set rules=excluded.rules, source=excluded.source, set_by_id=excluded.set_by_id, updated_at=excluded.updated_at"),
                        {"c": code, "r": body.rules.model_dump_json(), "src": body.source.strip(), "b": ctx.employee_id, "n": clock.now()})
        s.add(_audit(ctx, "payroll.tax_year", f"tax_year:{code}", {"before": old, "after": new, "source": body.source.strip()}))
    return {"code": code, "created": old is None,
            "note": "Draft runs use the new numbers when recalculated. Runs already handed to Finance keep what they deducted; later months correct the difference."}


class ProfileIn(BaseModel):
    category: Category | None = None  # None: from gender and age
    parent_of_disabled: bool = False
    declared_investment: int = Field(0, ge=0, le=100_000_000)


async def list_profiles(ctx: HRRequestContext, tax_year: str) -> list[dict]:
    rbac.authorize(ctx, "payroll.tax")
    async with db.session() as s:
        rows = (await s.execute(text("select e.code, e.full_name, p.category, p.parent_of_disabled, p.declared_investment from hr.tax_profiles p join hr.employees e on e.id=p.employee_id "
                                     "where p.tax_year=:y order by e.code"), {"y": tax_year})).all()
    return [{"employee_code": r[0], "employee_name": r[1], "category": r[2], "parent_of_disabled": r[3], "declared_investment": r[4]} for r in rows]


async def save_profile(ctx: HRRequestContext, code: str, tax_year: str, body: ProfileIn) -> dict:
    rbac.authorize(ctx, "payroll.tax")
    try:
        rules.fiscal_months(tax_year)
    except ValueError as e:
        raise Invalid(str(e)) from None
    async with db.session() as s, s.begin():
        eid = (await s.execute(text("select id from hr.employees where code=:c"), {"c": code.strip().upper()})).scalar()
        if not eid:
            raise NotFound("Employee not found")
        await s.execute(text("insert into hr.tax_profiles (employee_id, tax_year, category, parent_of_disabled, declared_investment, set_by_id, updated_at) "
                             "values (:e,:y,:c,:p,:i,:b,:n) on conflict (employee_id, tax_year) do update set category=excluded.category, "
                             "parent_of_disabled=excluded.parent_of_disabled, declared_investment=excluded.declared_investment, set_by_id=excluded.set_by_id, updated_at=excluded.updated_at"),
                        {"e": eid, "y": tax_year, "c": body.category, "p": body.parent_of_disabled, "i": body.declared_investment, "b": ctx.employee_id, "n": clock.now()})
        s.add(_audit(ctx, "payroll.tax_profile", code.strip().upper(), {"tax_year": tax_year}))
    return {"employee_code": code.strip().upper(), "tax_year": tax_year, **body.model_dump()}


async def my_projection(ctx: HRRequestContext) -> dict:
    """The caller's tax for the current income year, projected from their pay so far and their current salary."""
    rbac.authorize(ctx, "payroll.read_self")
    today = clock.today()
    code = rules.fiscal_year(today.year, today.month)
    async with db.session() as s:
        r = await rules_for(s, code)
        e = (await s.execute(text("select join_date, exit_date, gender, date_of_birth, status from hr.employees where id=:i"), {"i": ctx.employee_id})).first()
        gross = (await s.execute(text("select new_gross from hr.salary_history where employee_id=:i and effective_date <= :d order by effective_date desc, id desc limit 1"),
                                 {"i": ctx.employee_id, "d": today})).scalar()
        if r is None or e is None or gross is None:
            return {"tax_year": code, "available": False, "note": "The tax rules for this income year are not entered yet." if r is None else "No salary on record."}
        months = rules.fiscal_months(code)
        paid_income, paid_tax, n, last_y, last_m = (await s.execute(text(
            "select coalesce(sum(" + rules.TAXABLE_SQL + (" + p.pf_employer" if r.employer_pf_taxable else "") + "),0), coalesce(sum(p.tax),0), count(*), "
            "max(u.year * 100 + u.month) / 100, max(u.year * 100 + u.month) % 100 "
            "from hr.payroll_records p join hr.payroll_runs u on u.id=p.run_id where p.employee_id=:i and u.status='handed_to_finance' "
            "and (u.year, u.month) >= (:fy, :fm) and (u.year, u.month) <= (:ey, :em)"),
            {"i": ctx.employee_id, "fy": months[0][0], "fm": months[0][1], "ey": months[-1][0], "em": months[-1][1]})).one()
        _, pol = await policy.current(s)
        prof = (await s.execute(text("select category, parent_of_disabled, declared_investment from hr.tax_profiles where employee_id=:i and tax_year=:y"),
                                {"i": ctx.employee_id, "y": code})).first() or (None, False, 0)
        after = (last_y, last_m) if n else (0, 0)
        left = [x for x in employed_months(months, e[0], e[1]) if x > after]  # months still to be paid; a missed past month is not income
        allowance = 0  # a benefit allowance is taxable: each month still to be paid carries what its enrolments pay, as its run will
        for y, m in left:
            allowance += sum(a for k, a in (await plans.month_lines(s, y, m, [ctx.employee_id])).get(ctx.employee_id, []) if k == "benefit_allowance")
    remaining = len(left)
    pf = pol.provident_fund
    employer_pf = rules.percent_of(policy.base_amount(gross, pf.base, pol.salary_structure), pf.employer_percent) \
        if r.employer_pf_taxable and pf.enabled and (pf.members == "all" or e[4] != "probation") else 0
    projected = paid_income + (gross + employer_pf) * remaining + allowance
    cat = category_of(prof[0], e[2], e[3], _year_end(months), r.senior_age)
    out = annual(r, projected, cat, prof[1], prof[2])
    return {"tax_year": code, "available": True, "category": cat, "declared_investment": prof[2], **out, "deducted_so_far": paid_tax,
            "months_paid": n, "note": "A projection from your pay so far and your current salary. Bonuses still to come add to it. Finance squares the year."}
