"""Statutory payroll outputs (S2): the employee's tax deduction certificate, the employer's salary statements for the withholding returns,
the payroll journal for accounting, and the parallel-run check against the old payroll.

- Certificate: per income year (July to June), each month's taxable income and the tax deducted, from runs handed to Finance. The employee
  downloads their own (with their full TIN); payroll can print anyone's (TIN masked). Challan references are Finance's records, not kept here.
- Salary statement: one line per person for the income year, or for one month, with the TIN, for the employer's returns. Payroll only,
  audited, never cached.
- Journal: the month's payroll as balanced debit and credit lines, on the company's account codes from the pay policy the run used.
- Reconciliation: payroll uploads the old system's figures for a month (CSV with employee_code and any of gross, tax, net_pay...); the run is
  compared person by person within a tolerance. Nothing is stored: two months that reconcile are the S2 go-live check.
The assistant has no tool here.
"""
import calendar
import csv
import io
import math
from datetime import date
from html import escape

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, crypto, db, rbac
from hr_agent.core.errors import Conflict, Invalid, NotFound
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.benefits import plans
from hr_agent.modules.payroll import gratuity, policy, rules, slip, tax

COMPANY = "Meghna Digital Ltd."
_PAID = "p.gross + p.overtime_pay + p.additions - p.absence_deduction"  # everything paid before deductions (the net-pay identity)
_INCOME = rules.TAXABLE_SQL  # taxable salary: without reimbursements and loan money
COMPARED = ("gross", "overtime_pay", "absence_deduction", "additions", "other_deduction", "tax", "pf_employee", "net_pay")
MAX_UPLOAD = 2_000_000


def _audit(ctx: HRRequestContext, action: str, target: str, meta: dict | None = None) -> AuditEvent:
    return AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action=action, target=target, status="ok", meta=meta)


def _cell(v) -> str:
    s = str(v if v is not None else "")
    return "'" + s if s[:1] in ("=", "+", "-", "@") else s


def _months(code: str) -> list[tuple[int, int]]:
    try:
        return rules.fiscal_months(code)
    except ValueError as e:
        raise Invalid(str(e)) from None


async def _income_sql(s: AsyncSession, code: str) -> str:
    r = await tax.rules_for(s, code)
    return _INCOME + (" + p.pf_employer" if r is not None and r.employer_pf_taxable else "")


# ---- certificate -------------------------------------------------------------------------------------------------------------------------
async def certificate(ctx: HRRequestContext, tax_year: str, employee_code: str | None = None) -> tuple[str, bytes]:
    months = _months(tax_year)
    async with db.session() as s, s.begin():
        if employee_code is None:
            rbac.authorize(ctx, "payroll.read_self")
            eid = ctx.employee_id
        else:
            rbac.authorize(ctx, "payroll.prepare")
            eid = (await s.execute(text("select id from hr.employees where code=:c"), {"c": employee_code.strip().upper()})).scalar()
            if eid is None:
                raise NotFound("Employee not found")
        e = (await s.execute(text("select e.code, e.full_name, e.tin_number, g.title from hr.employees e left join hr.designations g on g.id=e.designation_id where e.id=:i"),
                             {"i": eid})).first()
        rows = (await s.execute(text(
            f"select u.year, u.month, {await _income_sql(s, tax_year)}, p.tax from hr.payroll_records p join hr.payroll_runs u on u.id=p.run_id "
            "where p.employee_id=:i and u.status='handed_to_finance' and (u.year, u.month) >= (:fy, :fm) and (u.year, u.month) <= (:ey, :em) order by u.year, u.month"),
            {"i": eid, "fy": months[0][0], "fm": months[0][1], "ey": months[-1][0], "em": months[-1][1]})).all()
        if not rows:
            raise NotFound(f"No salary was paid in {tax_year} from runs handed to Finance.")
        s.add(_audit(ctx, "payroll.tax_certificate", e[0], {"tax_year": tax_year}))
    tin = crypto.decrypt(e[2]) if employee_code is None else crypto.mask(e[2])
    income, deducted = sum(r[2] for r in rows), sum(r[3] for r in rows)
    body = "".join(f"<tr><td>{calendar.month_name[m]} {y}</td><td class='r'>{v:,}</td><td class='r'>{t:,}</td></tr>" for y, m, v, t in rows)
    html = (f"<h1>{escape(COMPANY)}</h1><p class='muted'>Certificate of tax deducted at source from salary, income year {escape(tax_year)} "
            f"(Income Tax Act 2023, section 86)</p>"
            f"<p>{escape(e[1])}<br>{escape(e[0])}, {escape(e[3] or '-')}<br>TIN: {escape(tin or 'not on record')}</p>"
            "<h2>Salary paid and tax deducted (BDT)</h2><table width='100%'><tr><td><b>Month</b></td><td class='r'><b>Taxable income</b></td><td class='r'><b>Tax deducted</b></td></tr>"
            f"{body}<tr class='total'><td>Total</td><td class='r'>{income:,}</td><td class='r'>{deducted:,}</td></tr></table>"
            f"<p class='muted'>Issued {clock.today().isoformat()} from the payroll runs handed to Finance. The tax was deposited by the employer; challan and "
            "e-payment references are held by Finance. Confidential: personal data.</p>")
    return f"tax-certificate-{e[0]}-{tax_year}.pdf", slip.pdf(html)


# ---- salary statement (withholding returns) ----------------------------------------------------------------------------------------------
async def statement(ctx: HRRequestContext, tax_year: str, month: int | None = None) -> tuple[str, str]:
    rbac.authorize(ctx, "payroll.prepare")
    rbac.authorize(ctx, "employee.read_restricted")  # the TIN is shown in full
    months = _months(tax_year)
    if month is not None:
        months = [x for x in months if x[1] == month]
        if not months:
            raise Invalid("The month is 1 to 12.")
    async with db.session() as s, s.begin():
        rows = (await s.execute(text(
            f"select e.code, e.full_name, e.tin_number, count(*), sum({await _income_sql(s, tax_year)}), sum(p.tax) from hr.payroll_records p "
            "join hr.payroll_runs u on u.id=p.run_id join hr.employees e on e.id=p.employee_id where u.status='handed_to_finance' "
            "and (u.year, u.month) >= (:fy, :fm) and (u.year, u.month) <= (:ey, :em) group by e.code, e.full_name, e.tin_number order by e.code"),
            {"fy": months[0][0], "fm": months[0][1], "ey": months[-1][0], "em": months[-1][1]})).all()
        s.add(_audit(ctx, "payroll.tax_statement", tax_year + (f"/{month:02d}" if month else ""), {"people": len(rows)}))
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["employee_code", "name", "tin", "months_paid", "taxable_income", "tax_deducted"])
    for code, name, tin, n, income, deducted in rows:
        w.writerow([_cell(code), _cell(name), _cell(crypto.decrypt(tin)), n, income, deducted])
    w.writerow(["TOTAL", "", "", "", sum(r[4] for r in rows), sum(r[5] for r in rows)])
    return f"salary-statement-{tax_year}{f'-{month:02d}' if month else ''}.csv", out.getvalue()


# ---- journal -----------------------------------------------------------------------------------------------------------------------------
async def journal(ctx: HRRequestContext, year: int, month: int) -> tuple[str, str]:
    rbac.authorize(ctx, "payroll.prepare")
    async with db.session() as s, s.begin():
        run = (await s.execute(text("select id, status, policy_version from hr.payroll_runs where year=:y and month=:m"), {"y": year, "m": month})).first()
        if not run:
            raise NotFound(f"No payroll run for {year}-{month:02d}.")
        if run[1] not in ("approved", "handed_to_finance"):
            raise Conflict("Only an approved or handed-off run has a journal.")
        acc = (await policy.at_version(s, run[2])).journal_accounts
        wrong = (await s.execute(text(
            f"select e.code from hr.payroll_records p join hr.employees e on e.id=p.employee_id where p.run_id=:r "
            f"and p.net_pay <> {_PAID} - p.tax - p.pf_employee - p.other_deduction order by e.code"), {"r": run[0]})).scalars().all()
        if wrong:  # the journal must balance; a stored record that does not add up is a payroll error to fix first
            raise Conflict(f"Net pay does not add up for {', '.join(wrong[:20])}; the journal would not balance. Fix the run first.")
        paid, er_pf, net, tx, pf, other = (await s.execute(text(
            f"select coalesce(sum({_PAID}),0), coalesce(sum(p.pf_employer),0), coalesce(sum(p.net_pay),0), coalesce(sum(p.tax),0), "
            "coalesce(sum(p.pf_employee + p.pf_employer),0), coalesce(sum(p.other_deduction),0) from hr.payroll_records p where p.run_id=:r"), {"r": run[0]})).one()
        # claims and loans are not salary: their own accounts (the run's approved adjustments of those kinds, for the people in it)
        kinds = dict((await s.execute(text(
            "select a.kind, sum(a.amount) from hr.payroll_adjustments a join hr.payroll_records p on p.employee_id=a.employee_id and p.run_id=:r "
            "where a.year=:y and a.month=:m and a.status='approved' and a.kind in ('reimbursement','loan_disbursement','loan_recovery') group by 1"),
            {"r": run[0], "y": year, "m": month})).all())
        reimbursed, lent, repaid = (int(kinds.get(k, 0)) for k in ("reimbursement", "loan_disbursement", "loan_recovery"))
        # the employees' insurance premium share is owed to the insurer (enrolments for a closed month no longer change)
        ids = list((await s.execute(text("select employee_id from hr.payroll_records where run_id=:r"), {"r": run[0]})).scalars())
        premiums = sum(a for lines_ in (await plans.month_lines(s, year, month, ids)).values() for k, a in lines_ if k == "benefit_premium")
        salary, other = paid - reimbursed - lent, other - repaid - premiums
        if salary < 0 or other < 0:  # the stored run no longer matches its adjustments or enrolments: the journal would not make sense
            raise Conflict("The run's claims, loans or benefit premiums do not match its records; the journal would not balance. Check the run first.")
        # what Finance books: posted once the run is handed off; before that a preview that stores nothing
        g_now, g_before = await gratuity.posted(s, year, month, persist=run[1] == "handed_to_finance")
        s.add(_audit(ctx, "payroll.journal_export", f"{year}-{month:02d}"))
    lines = [(acc.salary_expense, "Salaries and allowances", salary, 0), (acc.employer_pf_expense, "Provident fund, company share", er_pf, 0),
             (acc.net_pay_payable, "Net salary payable", 0, net), (acc.tax_payable, "Tax deducted at source payable", 0, tx),
             (acc.pf_payable, "Provident fund payable", 0, pf), (acc.other_deductions, "Recoveries and other deductions", 0, other),
             (acc.reimbursement_expense, "Expense and medical claims reimbursed", reimbursed, 0)]
    if lent or repaid:  # one receivable account: net of money lent and instalments recovered this month
        lines.append((acc.staff_loans_receivable, "Staff loans (lent less recovered)", max(lent - repaid, 0), max(repaid - lent, 0)))
    lines.append((acc.benefit_premiums_payable, "Insurance premiums, employees' share", 0, premiums))
    g = g_now - g_before  # gratuity provision: the change against the figure last posted; a fall reverses the entry
    lines += [(acc.gratuity_expense, "Gratuity provision for the month", max(g, 0), max(-g, 0)),
              (acc.gratuity_liability, "Gratuity provision (liability)", max(-g, 0), max(g, 0))]
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["date", "account", "description", "debit", "credit", "reference"])
    posted = date(year, month, calendar.monthrange(year, month)[1]).isoformat()
    for account, desc, d, c in lines:
        if d or c:
            w.writerow([posted, _cell(account), desc, d, c, f"PAYROLL-{year}-{month:02d}"])
    return f"payroll-journal-{year}-{month:02d}.csv", out.getvalue()


# ---- parallel run --------------------------------------------------------------------------------------------------------------------------
async def reconcile(ctx: HRRequestContext, year: int, month: int, content: bytes, tolerance: int = 0) -> dict:
    """Compares the old payroll's figures with the run, person by person. Read-only."""
    rbac.authorize(ctx, "payroll.prepare")
    if len(content) > MAX_UPLOAD:
        raise Invalid("The file is larger than 2 MB.")
    if not 0 <= tolerance <= 1000:
        raise Invalid("The tolerance is 0 to 1,000 BDT.")
    try:
        reader = csv.DictReader(io.StringIO(content.decode("utf-8-sig")))
        header = [h.strip().lower() for h in (reader.fieldnames or [])]
    except UnicodeDecodeError:
        raise Invalid("The file is not UTF-8 text.") from None
    fields = [f for f in COMPARED if f in header]
    if "employee_code" not in header or not fields:
        raise Invalid(f"The first row names the columns: employee_code and any of {', '.join(COMPARED)}.")
    old: dict[str, dict] = {}
    for n, raw in enumerate(reader, start=2):
        if None in raw:  # DictReader keeps values past the header under the key None (a list)
            raise Invalid(f"Line {n}: more values than columns.")
        row = {k.strip().lower(): (v or "").strip() for k, v in raw.items()}
        code = row["employee_code"].upper()
        if not code:
            continue
        if code in old:
            raise Invalid(f"Line {n}: {code} appears twice.")
        try:
            nums = {f: float(row[f].replace(",", "")) for f in fields}
            if not all(math.isfinite(v) and abs(v) < 1e12 for v in nums.values()):
                raise ValueError
            old[code] = {f: int(round(v)) for f, v in nums.items()}
        except ValueError:
            raise Invalid(f"Line {n}: an amount is not a number.") from None
        if len(old) > 5000:
            raise Invalid("At most 5,000 people per file.")
    async with db.session() as s, s.begin():
        if not (await s.execute(text("select 1 from hr.payroll_runs where year=:y and month=:m"), {"y": year, "m": month})).first():
            raise NotFound(f"No payroll run for {year}-{month:02d}.")
        new = {r["code"]: dict(r) for r in (await s.execute(text(
            f"select e.code, {', '.join('p.' + f for f in fields)} from hr.payroll_records p join hr.payroll_runs u on u.id=p.run_id "
            "join hr.employees e on e.id=p.employee_id where u.year=:y and u.month=:m"), {"y": year, "m": month})).mappings()}
        s.add(_audit(ctx, "payroll.reconcile", f"{year}-{month:02d}", {"people_old": len(old), "fields": fields, "tolerance": tolerance}))
    diffs = [{"employee_code": c, "field": f, "old": old[c][f], "run": new[c][f], "difference": new[c][f] - old[c][f]}
             for c in sorted(set(old) & set(new)) for f in fields if abs(new[c][f] - old[c][f]) > tolerance]
    only_old, only_run = sorted(set(old) - set(new)), sorted(set(new) - set(old))
    return {"period": f"{year}-{month:02d}", "fields": fields, "tolerance": tolerance, "compared": len(set(old) & set(new)),
            "people_with_differences": len({d["employee_code"] for d in diffs}), "differences": diffs[:500], "only_in_old": only_old, "only_in_run": only_run,
            "reconciled": not diffs and not only_old and not only_run,
            "totals": {f: {"old": sum(v[f] for v in old.values()), "run": sum(v[f] for v in new.values())} for f in fields}}
