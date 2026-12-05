"""Payroll: calculate, check and hand over. The assistant never pays anyone.

What is here
- `calculate`: the month's pay for every eligible employee, from salary history, attendance and approved unpaid leave, using `rules.py`. Pure reads.
- `preview` and `find_discrepancies`: compare that calculation with a stored run and name every difference. These are what the assistant uses (payroll officer only).
- The run lifecycle, done by people in the payroll screen, never by the assistant: prepare (draft) -> validate (only with zero discrepancies) -> approval by the
  HR manager through the approval engine -> hand-off to Finance. A database trigger stops any change to a run after hand-off; the records hash stops a draft being
  edited between validation, approval and hand-off.
- Salary slips: an employee reads only their own, and only after the run was handed to Finance. Slip reads run under `hr_payroll_reader` with row-level security
  (migration 0006). Disbursement and the bank file stay in Finance's system; nothing here moves money.
Privacy: payroll is personal data. The assistant sees employee codes, never names; the HR manager sees totals, not rows.
"""
import calendar
import csv
import hashlib
import io
import json
from datetime import date, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac
from hr_agent.core.errors import Conflict, Invalid, NotAllowed, NotFound
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.approvals.service import Handler
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.benefits import plans
from hr_agent.modules.leave.service import counted_days
from hr_agent.modules.notifications import service as notifications
from hr_agent.modules.payroll import fund, overtime, policy, rules, settlement, tax
from hr_agent.modules.payroll.adjustments import ALL_DEDUCTIONS, NON_TAXABLE, approved_for

MONEY = ("gross", "overtime_pay", "additions", "absence_deduction", "tax", "pf_employee", "other_deduction", "net_pay", "pf_employer")
_FIELDS = ("gross", "days_unpaid", "overtime_minutes", "overtime_pay", "absence_deduction", "tax", "other_deduction", "additions", "pf_employee", "pf_employer", "net_pay")


def _audit(ctx: HRRequestContext, action: str, target: str, meta: dict | None = None) -> AuditEvent:
    return AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action=action, target=target, status="ok", meta=meta)


def _bounds(year: int, month: int) -> tuple[date, date]:
    if not (2000 <= year <= 2100 and 1 <= month <= 12):
        raise Invalid("Give a valid year and month (1 to 12).")
    return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])


def _label(year: int, month: int) -> str:
    return f"{calendar.month_name[month]} {year}"


# ---- calculation ------------------------------------------------------------------------------------------------------------------------
async def calculate(s: AsyncSession, year: int, month: int, employee_code: str | None = None) -> tuple[dict[int, dict], list[dict]]:
    """(records by employee id, employees left out and why). Eligible: joined on or before the 1st, not onboarding, still employed on the last day.
    Pro-rata pay is not modelled: people who join or leave mid-month are listed in the second value so Finance pays them by hand
    (a leaver's last month is part of the final settlement), never a full month by mistake."""
    first, last = _bounds(year, month)
    code_sql, p = (" and e.code=:c", {"c": employee_code.strip().upper()}) if employee_code else ("", {})
    emps = (await s.execute(text("select e.id, e.code, e.status, e.join_date, e.exit_date, e.gender, e.date_of_birth from hr.employees e where e.status <> 'onboarding' and e.join_date <= :f and (e.exit_date is null or e.exit_date >= :l)" + code_sql),
                            {"f": first, "l": last, **p})).all()
    ids = [e[0] for e in emps]
    gross = dict((await s.execute(text("select distinct on (employee_id) employee_id, new_gross from hr.salary_history where effective_date <= :l and employee_id = any(:ids) "
                                       "order by employee_id, effective_date desc, id desc"), {"l": last, "ids": ids})).all())
    att = {r[0]: (r[1], r[2]) for r in (await s.execute(text(
        "select employee_id, (count(*) filter (where status='absent') + 0.5 * count(*) filter (where status='half_absent'))::float8, coalesce(sum(overtime_minutes),0) "
        "from hr.attendance_records "
        "where work_date between :f and :l and employee_id = any(:ids) group by 1"), {"f": first, "l": last, "ids": ids}))}
    hol = {r[0] for r in await s.execute(text("select holiday_date from hr.holidays where holiday_date between :f and :l"), {"f": first, "l": last})}
    unpaid_leave: dict[int, int] = {}
    for emp, a, b in (await s.execute(text("select employee_id, start_date, end_date from hr.leave_requests where leave_type='unpaid' and status='approved' "
                                           "and start_date <= :l and end_date >= :f and employee_id = any(:ids)"), {"f": first, "l": last, "ids": ids})):
        unpaid_leave[emp] = unpaid_leave.get(emp, 0) + sum(1 for d in counted_days(a, b, "unpaid", hol) if first <= d <= last)
    _, pol = await policy.current(s)
    pf, st = pol.provident_fund, pol.salary_structure
    ot_min = await overtime.counted(s, pol.overtime, ids, first, last)
    adj = await approved_for(s, year, month, ids)
    for eid, extra in (await plans.month_lines(s, year, month, ids)).items():  # benefit premiums and allowances
        adj.setdefault(eid, []).extend(extra)
    ny, nm = (year + 1, 1) if month == 12 else (year, month + 1)  # the allowance still running next month recurs: the tax projection counts it like salary
    recurring = {eid: sum(a for k, a in b if k == "benefit_allowance") for eid, b in (await plans.month_lines(s, ny, nm, ids)).items()}
    out: dict[int, dict] = {}
    people: dict[int, dict] = {}  # for the salary tax
    for eid, code, status, join, exit_, gender, born in emps:
        if eid not in gross:
            continue  # no salary on record: surfaced by find_discrepancies as missing_from_run only if a stored record exists
        g = gross[eid]
        absent = att.get(eid, (0, 0))[0]
        otm = ot_min[eid]["counted"]
        unpaid = absent + unpaid_leave.get(eid, 0)
        ot, ab = overtime.pay(g, otm, pol.overtime, st), rules.absence_deduction(g, unpaid)
        member = pf.enabled and (pf.members == "all" or status != "probation")  # confirmed; a month-end leaver may already be resigned
        pf_base = policy.base_amount(g, pf.base, st)
        pf_e, pf_c = (rules.percent_of(pf_base, pf.employee_percent), rules.percent_of(pf_base, pf.employer_percent)) if member else (0, 0)
        lines = adj.get(eid, [])
        add = sum(a for k, a in lines if k not in ALL_DEDUCTIONS)
        other = sum(a for k, a in lines if k in ALL_DEDUCTIONS)
        untaxed = sum(a for k, a in lines if k in NON_TAXABLE)  # claim reimbursements and loan money are not income
        out[eid] = {"employee_id": eid, "code": code, "gross": g, "days_unpaid": unpaid, "overtime_minutes": otm, "overtime_pay": ot, "absence_deduction": ab, "tax": 0,
                    "other_deduction": other, "additions": add, "pf_employee": pf_e, "pf_employer": pf_c}
        people[eid] = {"income": g + ot + add - untaxed - ab, "regular": g + recurring.get(eid, 0), "pf_employer": pf_c, "join": join, "exit": exit_, "gender": gender, "born": born}
    year_rules = await tax.rules_for(s, rules.fiscal_year(year, month))
    if year_rules is not None and year_rules.employer_pf_taxable:
        for p_ in people.values():
            p_["income"] += p_["pf_employer"]
            p_["regular"] += p_["pf_employer"]
    tds = await tax.monthly(s, year, month, people) if people else {}
    for eid, r in out.items():
        r["tax"] = tds[eid] if tds is not None else rules.monthly_tax(r["gross"])  # no tax year on record: the placeholder rule
        r["net_pay"] = rules.net_pay(r["gross"], r["overtime_pay"], r["absence_deduction"], r["tax"], r["other_deduction"], r["additions"], r["pf_employee"])
    left_out = [{"employee_code": r[0], "reason": "joined during the month (pro-rata pay is not calculated here)", "join_date": r[1]} for r in (await s.execute(text(
        "select code, join_date from hr.employees where status <> 'onboarding' and join_date > :f and join_date <= :l and (exit_date is null or exit_date >= join_date) order by code"),
        {"f": first, "l": last}))]
    left_out += [{"employee_code": r[0], "reason": "left during the month (paid in the final settlement)", "exit_date": r[1]} for r in (await s.execute(text(
        "select code, exit_date from hr.employees where status <> 'onboarding' and join_date <= :f and exit_date >= :f and exit_date < :l order by code"),
        {"f": first, "l": last}))]
    if employee_code:
        left_out = [x for x in left_out if x["employee_code"] == employee_code.strip().upper()]
    joiners = dict((await s.execute(text("select code, id from hr.employees where code = any(:c) and (exit_date is null or exit_date >= :l)"),  # one who also
                                    {"c": [x["employee_code"] for x in left_out if "join_date" in x], "l": last})).all())  # leaves mid-month is settled
    benefit = await plans.month_lines(s, year, month, list(joiners.values())) if joiners else {}
    for x in left_out:  # a joiner's cover already runs this month: Finance adds these to the pro-rata pay by hand, the allowance pro-rated like a settlement's
        if (b := benefit.get(joiners.get(x["employee_code"]))):
            days = min((last - x["join_date"]).days + 1, rules.DAYS_IN_PAY_MONTH)
            x["benefit_lines"] = [{"kind": k, "amount": round(a * days / rules.DAYS_IN_PAY_MONTH) if k == "benefit_allowance" else a} for k, a in b]
    return out, left_out


def _totals(recs) -> dict:
    recs = list(recs)
    return {"employees": len(recs), **{("total_net" if k == "net_pay" else f"total_{k}"): sum(r[k] for r in recs) for k in MONEY}}


async def _run(s: AsyncSession, year: int, month: int, *, lock: bool = False):
    return (await s.execute(text("select id, year, month, status, rules_version, records_hash, prepared_by_id, prepared_at, validated_by_id, validated_at, approved_by_id, approved_at, "
                                 "handed_off_by_id, handed_off_at from hr.payroll_runs where year=:y and month=:m" + (" for update" if lock else "")), {"y": year, "m": month})).mappings().first()


async def _stored(s: AsyncSession, run_id: int) -> dict[int, dict]:
    rows = (await s.execute(text("select r.employee_id, e.code, e.exit_date, r.gross, r.days_unpaid, r.overtime_minutes, r.overtime_pay, r.absence_deduction, r.tax, r.other_deduction, r.additions, "
                                 "r.pf_employee, r.pf_employer, r.net_pay "
                                 "from hr.payroll_records r join hr.employees e on e.id=r.employee_id where r.run_id=:r order by r.employee_id"), {"r": run_id})).mappings().all()
    return {r["employee_id"]: dict(r) for r in rows}


def _hash(stored: dict[int, dict]) -> str:
    rows = [[eid, *(r[k] for k in _FIELDS)] for eid, r in sorted(stored.items())]
    return hashlib.sha256(json.dumps(rows).encode()).hexdigest()


def compare(stored: dict[int, dict], expected: dict[int, dict], first: date) -> list[dict]:
    """Every way a stored run differs from the calculation. `difference` is stored minus expected, in BDT (positive = overpaid)."""
    out: list[dict] = []

    def add(code, kind, difference, detail):
        out.append({"employee_code": code, "kind": kind, "difference": difference, "detail": detail})
    for eid, r in stored.items():
        e, code = expected.get(eid), r["code"]
        if e is None:
            if r["exit_date"] and r["exit_date"] < first:
                add(code, "paid_after_resignation", r["net_pay"], f"left on {r['exit_date'].isoformat()}, before this month")
            else:
                add(code, "not_eligible_for_pay", r["net_pay"], "joined after the start of the month, is still onboarding, or has no salary record")
            continue
        arithmetic = rules.net_pay(r["gross"], r["overtime_pay"], r["absence_deduction"], r["tax"], r["other_deduction"], r["additions"], r["pf_employee"])
        if r["net_pay"] < 0:  # e.g. a recovery larger than the month's pay: split it over months
            add(code, "negative_net_pay", r["net_pay"], f"net pay is {r['net_pay']}; spread the recovery over more months")
        if r["net_pay"] != arithmetic:
            add(code, "net_pay_arithmetic_error", r["net_pay"] - arithmetic, f"net pay is {r['net_pay']} but its own lines add up to {arithmetic}")
        if r["gross"] != e["gross"]:
            add(code, "stale_salary_after_increment" if e["gross"] > r["gross"] else "gross_differs_from_salary_record", r["gross"] - e["gross"],
                f"gross {r['gross']}, salary record says {e['gross']}")
        if r["overtime_pay"] != e["overtime_pay"]:
            add(code, "overtime_paid_without_attendance" if e["overtime_minutes"] == 0 and r["overtime_pay"] > 0 else "overtime_mismatch", r["overtime_pay"] - e["overtime_pay"],
                f"overtime paid {r['overtime_pay']}, attendance supports {e['overtime_pay']} ({e['overtime_minutes']} minutes)")
        if r["absence_deduction"] != e["absence_deduction"] or r["days_unpaid"] != e["days_unpaid"]:
            add(code, "absence_not_deducted" if r["absence_deduction"] < e["absence_deduction"] else "absence_deduction_mismatch", e["absence_deduction"] - r["absence_deduction"],
                f"{e['days_unpaid']} unpaid day(s) support a deduction of {e['absence_deduction']}; the run deducts {r['absence_deduction']} for {r['days_unpaid']} day(s)")
        if r["tax"] != e["tax"]:
            add(code, "tax_mismatch", r["tax"] - e["tax"], f"tax {r['tax']}, rule gives {e['tax']}")
        if r["additions"] != e["additions"] or r["other_deduction"] != e["other_deduction"]:
            add(code, "adjustments_mismatch", (r["additions"] - r["other_deduction"]) - (e["additions"] - e["other_deduction"]),
                f"the run pays {r['additions']} and deducts {r['other_deduction']} in adjustments; approved adjustments are {e['additions']} and {e['other_deduction']}")
        if r["pf_employee"] != e["pf_employee"] or r["pf_employer"] != e["pf_employer"]:
            add(code, "provident_fund_mismatch", e["pf_employee"] - r["pf_employee"],
                f"provident fund {r['pf_employee']} + {r['pf_employer']} (company); the pay policy gives {e['pf_employee']} + {e['pf_employer']}")
    for eid, e in expected.items():
        if eid not in stored:
            add(e["code"], "missing_from_run", -e["net_pay"], "eligible this month but has no record in the run")
    return sorted(out, key=lambda x: (x["employee_code"], x["kind"]))


# ---- reading (payroll officer) ------------------------------------------------------------------------------------------------------------
async def preview(ctx: HRRequestContext, year: int, month: int, employee_code: str | None = None) -> dict:
    """What this month's payroll should be, and how it compares with the stored run. Without a code: totals and counts only (no per-person lines)."""
    rbac.authorize(ctx, "payroll.preview")
    first, _ = _bounds(year, month)
    async with db.session() as s, s.begin():
        expected, left_out = await calculate(s, year, month, employee_code)
        run = await _run(s, year, month)
        stored = await _stored(s, run["id"]) if run else {}
        if employee_code:
            stored = {k: v for k, v in stored.items() if v["code"] == employee_code.strip().upper()}
        diffs = compare(stored, expected, first) if run else []
        s.add(_audit(ctx, "payroll.preview", f"{year}-{month:02d}", {"employee": employee_code}))
    out = {"period": f"{year}-{month:02d}", "rules_version": rules.RULES_VERSION, **_totals(expected.values()), "left_out": left_out,
           "stored_run": {"status": run["status"], "rules_version": run["rules_version"], "records": len(stored), "matches": len(stored) - len({d["employee_code"] for d in diffs}),
                          "employees_with_differences": len({d["employee_code"] for d in diffs})} if run else None}
    if employee_code:
        out["lines"] = [{k: v for k, v in r.items() if k != "employee_id"} for r in expected.values()]
    return out


async def find_discrepancies(ctx: HRRequestContext, year: int, month: int) -> dict:
    """Every difference between the stored run and the recalculation (codes only)."""
    rbac.authorize(ctx, "payroll.preview")
    first, _ = _bounds(year, month)
    async with db.session() as s, s.begin():
        run = await _run(s, year, month)
        if not run:
            raise NotFound(f"There is no payroll run for {_label(year, month)} yet.")
        expected, _ = await calculate(s, year, month)
        found = compare(await _stored(s, run["id"]), expected, first)
        s.add(_audit(ctx, "payroll.discrepancies", f"{year}-{month:02d}", {"found": len(found)}))
    return {"period": f"{year}-{month:02d}", "run_status": run["status"], "rules_version": rules.RULES_VERSION, "count": len(found), "discrepancies": found,
            "note": "Positive difference means overpaid. A handed-off run cannot be changed: Finance corrects it with an adjustment in the next run."}


async def list_runs(ctx: HRRequestContext) -> list[dict]:
    """Runs with status and totals. The HR manager sees summaries only; the payroll officer sees the same plus who did each step."""
    if "payroll.preview" not in rbac.PERMISSIONS.get(ctx.role, set()):
        rbac.authorize(ctx, "payroll.summary")
    async with db.session() as s:
        rows = (await s.execute(text(
            "select r.id, r.year, r.month, r.status, r.rules_version, r.prepared_at, r.validated_at, r.approved_at, r.handed_off_at, count(p.id), coalesce(sum(p.gross),0), coalesce(sum(p.net_pay),0) "
            "from hr.payroll_runs r left join hr.payroll_records p on p.run_id=r.id group by r.id order by r.year desc, r.month desc"))).all()
    return [{"id": r[0], "period": f"{r[1]}-{r[2]:02d}", "status": r[3], "rules_version": r[4], "prepared_at": r[5], "validated_at": r[6], "approved_at": r[7], "handed_off_at": r[8],
             "employees": r[9], "total_gross": r[10], "total_net": r[11]} for r in rows]


# ---- run lifecycle (people, in the payroll screen) --------------------------------------------------------------------------------------
async def prepare_run(ctx: HRRequestContext, year: int, month: int) -> dict:
    """Create the month's draft from the calculation, or recalculate an existing draft. A validated or later run cannot be recalculated (reopen it first)."""
    rbac.authorize(ctx, "payroll.prepare")
    first, _ = _bounds(year, month)
    if first > clock.today().replace(day=1):
        raise Invalid("You cannot prepare payroll for a future month.")
    async with db.session() as s, s.begin():
        run = await _run(s, year, month, lock=True)
        if run and run["status"] != "draft":
            raise Conflict(f"The {_label(year, month)} run is '{run['status']}'. Reopen it to recalculate, or leave it as is.")
        expected, left_out = await calculate(s, year, month)
        pol_version, _ = await policy.current(s)
        now = clock.now()
        if run:
            rid = run["id"]
            await s.execute(text("delete from hr.payroll_records where run_id=:r"), {"r": rid})
            await s.execute(text("update hr.payroll_runs set rules_version=:v, policy_version=:pv, prepared_by_id=:p, prepared_at=:n where id=:r"),
                            {"v": rules.RULES_VERSION, "pv": pol_version, "p": ctx.employee_id, "n": now, "r": rid})
        else:
            rid = (await s.execute(text("insert into hr.payroll_runs (year, month, status, rules_version, policy_version, prepared_by_id, prepared_at) values (:y,:m,'draft',:v,:pv,:p,:n) returning id"),
                                   {"y": year, "m": month, "v": rules.RULES_VERSION, "pv": pol_version, "p": ctx.employee_id, "n": now})).scalar_one()
        if expected:
            await s.execute(text(f"insert into hr.payroll_records (run_id, employee_id, {', '.join(_FIELDS)}) values (:run_id, :employee_id, {', '.join(':' + k for k in _FIELDS)})"),
                            [{"run_id": rid, **{k: r[k] for k in ("employee_id", *_FIELDS)}} for r in expected.values()])
        s.add(_audit(ctx, "payroll.prepare", f"{year}-{month:02d}", {"records": len(expected)}))
    return {"run_id": rid, "period": f"{year}-{month:02d}", "status": "draft", "left_out": left_out, **_totals(expected.values())}


async def reopen_run(ctx: HRRequestContext, year: int, month: int) -> dict:
    """Send a validated (not yet approved) run back to draft, for example after a late correction."""
    rbac.authorize(ctx, "payroll.prepare")
    async with db.session() as s, s.begin():
        run = await _run(s, year, month, lock=True)
        if not run:
            raise NotFound(f"There is no payroll run for {_label(year, month)}.")
        if run["status"] != "validated":
            raise Conflict(f"Only a validated run can be reopened; this one is '{run['status']}'.")
        if (await s.execute(text("select 1 from approval.requests where type='payroll_run' and status='pending' and (payload->>'year')::int=:y and (payload->>'month')::int=:m"), {"y": year, "m": month})).first():
            raise Conflict("The run is waiting for the HR manager's approval; ask them to reject it first.")
        await s.execute(text("update hr.payroll_runs set status='draft', records_hash=null, validated_by_id=null, validated_at=null where id=:r"), {"r": run["id"]})
        s.add(_audit(ctx, "payroll.reopen", f"{year}-{month:02d}"))
    return {"period": f"{year}-{month:02d}", "status": "draft"}


async def validate_run(ctx: HRRequestContext, year: int, month: int) -> dict:
    """Draft -> validated, only if the recalculation finds nothing wrong. Freezes the records with a hash."""
    rbac.authorize(ctx, "payroll.prepare")
    first, _ = _bounds(year, month)
    async with db.session() as s, s.begin():
        run = await _run(s, year, month, lock=True)
        if not run:
            raise NotFound(f"There is no payroll run for {_label(year, month)}.")
        if run["status"] != "draft":
            raise Conflict(f"The run is '{run['status']}', not a draft.")
        stored = await _stored(s, run["id"])
        expected, _ = await calculate(s, year, month)
        found = compare(stored, expected, first)
        if found:
            kinds = sorted({d["kind"] for d in found})
            raise Conflict(f"Cannot validate: {len(found)} discrepancy(ies) ({', '.join(kinds)}). Fix the cause, recalculate the draft and check again.")
        digest = _hash(stored)
        await s.execute(text("update hr.payroll_runs set status='validated', records_hash=:h, validated_by_id=:v, validated_at=:n where id=:r"), {"h": digest, "v": ctx.employee_id, "n": clock.now(), "r": run["id"]})
        s.add(_audit(ctx, "payroll.validate", f"{year}-{month:02d}", {"records": len(stored)}))
    return {"period": f"{year}-{month:02d}", "status": "validated", "records": len(stored), **_totals(stored.values())}


async def submit_for_approval(ctx: HRRequestContext, year: int, month: int) -> dict:
    """Ask the HR manager to approve a validated run (four-eyes: not the person who prepared it)."""
    rbac.authorize(ctx, "payroll.prepare")
    _bounds(year, month)
    async with db.session() as s, s.begin():
        run = await _run(s, year, month, lock=True)
        if not run or run["status"] != "validated":
            raise Conflict("Only a validated run can be sent for approval.")
        if (await s.execute(text("select 1 from approval.requests where type='payroll_run' and status='pending' and (payload->>'year')::int=:y and (payload->>'month')::int=:m"), {"y": year, "m": month})).first():
            raise Conflict("This run is already waiting for approval.")
        stored = await _stored(s, run["id"])
        payload = {"year": year, "month": month, "records_hash": run["records_hash"], "employees": len(stored), "total_net": sum(r["net_pay"] for r in stored.values())}
        req = await approvals.create(s, type_="payroll_run", payload=payload, requested_by_id=ctx.employee_id, required_role="hr_manager", approver_id=None)
        s.add(_audit(ctx, "payroll.submit", f"{year}-{month:02d}", {"approval_id": req.id}))
    return {"submitted": True, "approval_id": req.id, "period": f"{year}-{month:02d}", "approver": "HR manager"}


async def hand_off(ctx: HRRequestContext, year: int, month: int) -> dict:
    """Approved -> handed to Finance, once the month is over. From here the run cannot change. Employees are told their slip is ready."""
    rbac.authorize(ctx, "payroll.prepare")
    _, last = _bounds(year, month)
    async with db.session() as s, s.begin():
        run = await _run(s, year, month, lock=True)
        if not run or run["status"] != "approved":
            raise Conflict("Only an approved run can be handed to Finance.")
        if run["approved_by_id"] == ctx.employee_id:
            raise NotAllowed("You approved this run; someone else hands it to Finance.")
        if clock.today() <= last:
            raise Invalid(f"{_label(year, month)} is not over yet; hand-off is possible from {(last + timedelta(days=1)).isoformat()}.")
        stored = await _stored(s, run["id"])
        tampered = _hash(stored) != run["records_hash"]
        if not tampered:
            await s.execute(text("update hr.payroll_runs set status='handed_to_finance', handed_off_by_id=:h, handed_off_at=:n where id=:r"), {"h": ctx.employee_id, "n": clock.now(), "r": run["id"]})
            await notifications.notify_many(s, list(stored), "payroll", f"Salary slip for {_label(year, month)}", f"Your salary slip for {_label(year, month)} is ready. Open it from your payslips.", f"payslip:{year}-{month:02d}")
            s.add(_audit(ctx, "payroll.hand_off", f"{year}-{month:02d}", {"records": len(stored)}))
    if tampered:
        async with db.session() as s, s.begin():  # the audit row must survive the refusal
            s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="payroll.hand_off", target=f"{year}-{month:02d}", status="blocked", meta={"reason": "records_hash_mismatch"}))
        raise Conflict("The records changed after validation; nothing was handed over. Reopen the run and validate again.")
    return {"period": f"{year}-{month:02d}", "status": "handed_to_finance", "records": len(stored), **_totals(stored.values()),
            "note": "Finance now owns disbursement and the bank file. Employees have been notified that their slips are ready."}


# ---- reading records under row-level security ------------------------------------------------------------------------------------------------
async def _read_records(ctx: HRRequestContext, where: str, params: dict) -> list[dict]:
    """Records the caller may see, whatever the query says: the payroll officer all, anyone else only their own from a handed-off run."""
    async with db.session() as s, s.begin():
        await s.execute(text("select set_config('app.role', :r, true)"), {"r": ctx.role})
        await s.execute(text("select set_config('app.employee_id', :e, true)"), {"e": str(ctx.employee_id)})
        await s.execute(text("SET LOCAL ROLE hr_payroll_reader"))
        rows = (await s.execute(text("select p.employee_id, r.year, r.month, r.status run_status, r.rules_version, r.policy_version, p.gross, p.days_unpaid, p.overtime_minutes, p.overtime_pay, p.absence_deduction, "
                                     f"p.tax, p.other_deduction, p.additions, p.pf_employee, p.pf_employer, p.net_pay from hr.payroll_records p join hr.payroll_runs r on r.id=p.run_id where {where} order by r.year desc, r.month desc"), params)).mappings().all()
    return [dict(r) for r in rows]


async def my_payslips(ctx: HRRequestContext) -> list[dict]:
    """The months for which the caller's own slip is released (run handed to Finance), newest first."""
    rbac.authorize(ctx, "payroll.read_self")
    rows = await _read_records(ctx, "p.employee_id=:e and r.status='handed_to_finance'", {"e": ctx.employee_id})
    return [{"period": f"{r['year']}-{r['month']:02d}", "year": r["year"], "month": r["month"], "month_name": _label(r["year"], r["month"]), "net_pay": r["net_pay"]} for r in rows]


async def my_provident_fund(ctx: HRRequestContext) -> dict:
    """The caller's provident fund so far: their own and the company's contributions in handed-off runs, plus the yearly returns credited."""
    rbac.authorize(ctx, "payroll.read_self")
    rows = await _read_records(ctx, "p.employee_id=:e and r.status='handed_to_finance'", {"e": ctx.employee_id})
    async with db.session() as s:
        _, pol = await policy.current(s)
        own, company = await fund.balance(s, ctx.employee_id)
    return {"offered": pol.provident_fund.enabled, "own": own, "company": company,
            "months": sum(1 for r in rows if r["pf_employee"] or r["pf_employer"]),
            "note": f"Includes the fund's yearly returns. The company's share is yours after {pol.provident_fund.employer_share_vests_after_years} year(s) of service."}


async def get_slip(ctx: HRRequestContext, year: int, month: int, employee_code: str | None = None, *, for_agent: bool = False) -> dict:
    """A salary slip. Own slip: after the run is handed to Finance. Another employee's (payroll officer only): any status, labelled draft until final."""
    _bounds(year, month)
    async with db.session() as s:
        me = (await s.execute(text("select e.code, e.full_name, d.name, g.title from hr.employees e left join hr.departments d on d.id=e.department_id join hr.designations g on g.id=e.designation_id where e.id=:i"),
                              {"i": ctx.employee_id})).first()
        other = None
        if employee_code and (not me or employee_code.strip().upper() != me[0]):
            rbac.authorize(ctx, "payroll.preview")
            other = (await s.execute(text("select e.id, e.code, e.full_name, d.name, g.title from hr.employees e left join hr.departments d on d.id=e.department_id join hr.designations g on g.id=e.designation_id where e.code=:c"),
                                     {"c": employee_code.strip().upper()})).first()
            if not other:
                raise NotFound("Employee not found")
        else:
            rbac.authorize(ctx, "payroll.read_self")
            if not me:
                raise NotFound("Your sign-in has no employee record, so there is no salary slip.")
    target_id, code, name, dept, title = (other if other else (ctx.employee_id, *me))
    final_only = "" if other else " and r.status='handed_to_finance'"  # your own slip is released only after hand-off (the database enforces the same rule)
    rows = await _read_records(ctx, "p.employee_id=:e and r.year=:y and r.month=:m" + final_only, {"e": target_id, "y": year, "m": month})
    if not rows:
        raise NotFound(f"There is no salary slip for {_label(year, month)} yet." + ("" if other else " Slips are released after payroll is handed to Finance."))
    r = rows[0]
    async with db.session() as s:
        structure = (await policy.at_version(s, r["policy_version"])).salary_structure  # the split the run was made with
    basic, house, medical, conveyance = rules.split_gross(r["gross"], structure)
    if other:
        async with db.session() as s, s.begin():
            s.add(_audit(ctx, "payroll.slip_read", code, {"period": f"{year}-{month:02d}"}))
    slip = {"period": f"{year}-{month:02d}", "month_name": _label(year, month), "employee_code": code, "department": dept, "designation": title,
            "status": "final" if r["run_status"] == "handed_to_finance" else f"draft ({r['run_status']})", "rules_version": r["rules_version"],
            "earnings": {"basic": basic, "house_rent": house, "medical": medical, "conveyance": conveyance, "gross": r["gross"], "overtime_pay": r["overtime_pay"], "additions": r["additions"]},
            "deductions": {"absence": r["absence_deduction"], "tax": r["tax"], "provident_fund": r["pf_employee"], "other": r["other_deduction"]}, "net_pay": r["net_pay"],
            "employer_provident_fund": r["pf_employer"],
            "days_unpaid": r["days_unpaid"], "overtime_hours": round(r["overtime_minutes"] / 60, 1), "currency": "BDT"}
    if not for_agent:
        slip["employee_name"] = name
    return slip


async def export_csv(ctx: HRRequestContext, year: int, month: int) -> str:
    """The hand-over file for Finance: employee code and amounts, no names and no bank details (those stay in Finance's system)."""
    rbac.authorize(ctx, "payroll.prepare")
    async with db.session() as s:
        run = await _run(s, year, month)
    if not run or run["status"] not in ("approved", "handed_to_finance"):
        raise Conflict("Only an approved or handed-off run can be exported.")
    rows = await _read_records(ctx, "r.year=:y and r.month=:m", {"y": year, "m": month})
    codes = {}
    async with db.session() as s:
        codes = dict((await s.execute(text("select id, code from hr.employees"))).all())
    out = io.StringIO()
    w = csv.writer(out)
    cols = ("gross", "overtime_pay", "additions", "absence_deduction", "tax", "pf_employee", "other_deduction", "net_pay", "pf_employer")
    w.writerow(["employee_code", *cols])
    for r in sorted(rows, key=lambda x: codes[x["employee_id"]]):
        w.writerow([codes[r["employee_id"]], *(r[k] for k in cols)])
    async with db.session() as s, s.begin():
        s.add(_audit(ctx, "payroll.export", f"{year}-{month:02d}", {"rows": len(rows)}))
    return out.getvalue()


REGISTER_COLUMNS = ("employee_code", "full_name", "department", "run_status", "gross", "overtime_pay", "additions", "absence_deduction", "tax", "pf_employee",
                    "other_deduction", "net_pay", "pf_employer")


async def register(ctx: HRRequestContext, year: int, month: int) -> dict:
    """The payroll register (report library, S5): one line per person with names and amounts, never bank details. The payroll officer only,
    like the hand-over file (the payroll lines are row-level secured). Audited on every run."""
    rbac.authorize(ctx, "payroll.prepare")
    rows = await _read_records(ctx, "r.year=:y and r.month=:m", {"y": year, "m": month})
    async with db.session() as s, s.begin():
        people = {r[0]: r[1:] for r in (await s.execute(text("select e.id, e.code, e.full_name, d.name from hr.employees e left join hr.departments d on d.id=e.department_id "
                                                              "where e.id = any(:ids)"), {"ids": [r["employee_id"] for r in rows]})).all()}
        s.add(_audit(ctx, "payroll.register", f"{year}-{month:02d}", {"rows": len(rows)}))
    out = [[*people[r["employee_id"]], *(r[k] for k in REGISTER_COLUMNS[3:])] for r in rows]
    return {"columns": list(REGISTER_COLUMNS), "rows": sorted(out, key=lambda x: x[0])}


# ---- final settlement estimate -------------------------------------------------------------------------------------------------------------
async def estimate_settlement(ctx: HRRequestContext, employee_code: str, last_working_day: date | None = None, separation_type: str | None = None) -> dict:
    """Read-only final-settlement estimate from the pay policy (see `settlement.py`). Finance calculates the tax and pays the real one."""
    return await settlement.estimate(ctx, employee_code, separation_type, last_working_day)


# ---- approval-engine handler: payroll_run -------------------------------------------------------------------------------------------------------
async def _on_run_approved(s: AsyncSession, req, approver_id: int) -> None:
    p = req.payload
    run = await _run(s, p["year"], p["month"], lock=True)
    if not run or run["status"] != "validated" or run["records_hash"] != p["records_hash"]:
        raise Conflict("The run changed after it was sent for approval; send it again.")
    if _hash(await _stored(s, run["id"])) != p["records_hash"]:
        raise Conflict("The records no longer match the validated run; nothing was approved.")
    if approver_id in (run["prepared_by_id"], run["validated_by_id"]):
        raise NotAllowed("You prepared or validated this run; someone else approves it.")
    await s.execute(text("update hr.payroll_runs set status='approved', approved_by_id=:a, approved_at=:n where id=:r"), {"a": approver_id, "n": clock.now(), "r": run["id"]})
    await notifications.notify(s, req.requested_by_id, "payroll", f"Payroll {_label(p['year'], p['month'])} approved", "The run is approved. Hand it to Finance once the month is over.", f"payroll:{p['year']}-{p['month']:02d}")


async def _on_run_closed(s: AsyncSession, req, status: str) -> None:
    p = req.payload
    await notifications.notify(s, req.requested_by_id, "payroll", f"Payroll {_label(p['year'], p['month'])} {status}", "The run stays validated. Reopen it to correct it, or send it again.", f"payroll:{p['year']}-{p['month']:02d}")


async def _describe_run(s: AsyncSession, req) -> dict:
    """What the HR manager decides on: totals and warnings, never individual salaries."""
    p = req.payload
    run = await _run(s, p["year"], p["month"])
    stored = await _stored(s, run["id"]) if run else {}
    prev = await _run(s, *((p["year"], p["month"] - 1) if p["month"] > 1 else (p["year"] - 1, 12)))
    prev_stored = await _stored(s, prev["id"]) if prev else {}
    changed = sum(1 for k, r in stored.items() if k in prev_stored and prev_stored[k]["gross"] != r["gross"])
    new = len([k for k in stored if prev_stored and k not in prev_stored])
    gone = len([k for k in prev_stored if stored and k not in stored])
    return {"period": f"{p['year']}-{p['month']:02d}", "run_status": run["status"] if run else None, "rules_version": run["rules_version"] if run else None, **_totals(stored.values()),
            "compared_with_previous_run": {"employees_with_salary_change": changed, "joined_the_run": new, "left_the_run": gone} if prev_stored else None,
            "validation": "Passed: no discrepancies at validation time" if run and run["records_hash"] else "Not validated",
            "note": "Approving does not pay anyone. The payroll officer hands the approved run to Finance after month end; Finance owns disbursement."}


approvals.register("payroll_run", Handler(on_approved=_on_run_approved, on_closed=_on_run_closed, describe=_describe_run))
