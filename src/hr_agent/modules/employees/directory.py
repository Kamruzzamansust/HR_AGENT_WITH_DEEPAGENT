"""The people directory, the employee 360 view, HR create and edit, and the org chart.

Who sees what is decided here, field group by field group:
- everyone signed in (`directory.read`): name, code, work email, department, designation, manager, location of current employees
- the person, their manager and HR: employment details and history
- the person and HR: personal details (phone, birth date) and documents
- `employee.read_restricted`: national ID, tax ID and bank account, masked to the last four characters
Changes of department, designation, manager or status are not edits: they go through the transfer, promotion and offboarding workflows,
which need an approval. HR reading another person's record is audited.
"""
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, crypto, db, rbac
from hr_agent.core.errors import Conflict, Invalid, NotFound
from hr_agent.core.pagination import PageParams
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.employees import history
from hr_agent.modules.employees.service import PHONE

CURRENT = ("active", "probation", "onboarding")
STATUSES = ("active", "probation", "onboarding", "resigned", "terminated")
EDITABLE = ("full_name", "phone", "work_location", "shift_id", "probation_end", "contract_end")  # anything else changes through a workflow

_COLS = ("e.id, e.code, e.full_name, e.email, d.code dept_code, d.name dept, g.title designation, m.code manager_code, m.full_name manager, "
         "e.work_location, e.status, e.join_date, e.employment_type")
_FROM = ("from hr.employees e left join hr.departments d on d.id=e.department_id left join hr.designations g on g.id=e.designation_id "
         "left join hr.employees m on m.id=e.manager_id ")
_BASE = f"select {_COLS} {_FROM}"


def _card(r, hr: bool) -> dict:
    out = {"employee_code": r.code, "full_name": r.full_name, "email": r.email, "department": r.dept, "designation": r.designation,
           "manager_code": r.manager_code, "manager": r.manager, "work_location": r.work_location}
    if hr:
        out |= {"status": r.status, "join_date": r.join_date.isoformat(), "employment_type": r.employment_type}
    return out


async def directory(ctx: HRRequestContext, page: PageParams, *, q: str | None = None, department: str | None = None, status: str | None = None) -> dict:
    """Search people. Only HR sees former employees and the status, join date and employment type columns."""
    rbac.authorize(ctx, "directory.read")
    hr = rbac.can(ctx, "employee.read_all")
    where, p = ["true"], {"lim": page.page_size, "off": page.offset}
    if status and hr:
        if status not in STATUSES:
            raise Invalid(f"Status must be one of {', '.join(STATUSES)}.")
        where.append("e.status = :st")
        p["st"] = status
    else:
        where.append("e.status = any(:cur)")
        p["cur"] = list(CURRENT)
    if q and q.strip():
        where.append("(e.full_name ilike :q or e.code ilike :q or e.email ilike :q)")
        p["q"] = f"%{q.strip()[:60]}%"
    if department:
        where.append("d.code = :dc")
        p["dc"] = department
    cond = " and ".join(where)
    async with db.session() as s:
        total = (await s.execute(text(f"select count(*) from hr.employees e left join hr.departments d on d.id=e.department_id where {cond}"), p)).scalar_one()
        rows = (await s.execute(text(_BASE + f"where {cond} order by e.full_name, e.code limit :lim offset :off"), p)).all()
    return {"items": [_card(r, hr) for r in rows], "total": total, "page": page.page, "page_size": page.page_size}


async def _row(s: AsyncSession, code: str):
    r = (await s.execute(text(f"select {_COLS}, e.manager_id, e.phone, e.date_of_birth, e.gender, e.probation_end, e.contract_end, e.exit_date, "
                              f"e.nid_number, e.tin_number, e.bank_account, sh.name shift {_FROM}left join hr.shifts sh on sh.id=e.shift_id where e.code=:c"),
                         {"c": code})).first()
    if r is None:
        raise NotFound(f"No employee {code}.")
    return r


def _iso(v) -> str | None:
    return v.isoformat() if v else None


async def profile(ctx: HRRequestContext, code: str) -> dict:
    """One person's record, with only the field groups the caller may see."""
    rbac.authorize(ctx, "directory.read")
    hr = rbac.can(ctx, "employee.read_all")
    async with db.session() as s:
        r = await _row(s, code)
        is_self, is_manager = r.id == ctx.employee_id, r.manager_id == ctx.employee_id
        if r.status not in CURRENT and not (hr or is_self):
            raise NotFound(f"No employee {code}.")  # former employees are not in the directory
        out = {**_card(r, hr), "sections": ["basic"]}
        reports = (await s.execute(text("select code, full_name from hr.employees where manager_id=:i and status = any(:cur) order by full_name"),
                                   {"i": r.id, "cur": list(CURRENT)})).all()
        out["direct_reports"] = [{"employee_code": x[0], "full_name": x[1]} for x in reports]
        if hr or is_self or is_manager:
            out["sections"].append("employment")
            out["employment"] = {"status": r.status, "join_date": _iso(r.join_date), "employment_type": r.employment_type, "shift": r.shift,
                                 "probation_end": _iso(r.probation_end), "contract_end": _iso(r.contract_end), "exit_date": _iso(r.exit_date)}
            hist = (await s.execute(text(
                "select h.event_type, h.effective_date, fd.name, td.name, fg.title, tg.title, h.note from hr.employment_history h "
                "left join hr.departments fd on fd.id=h.from_department_id left join hr.departments td on td.id=h.to_department_id "
                "left join hr.designations fg on fg.id=h.from_designation_id left join hr.designations tg on tg.id=h.to_designation_id "
                "where h.employee_id=:i order by h.effective_date desc, h.id desc"), {"i": r.id})).all()
            out["history"] = [{"event": h[0], "effective_date": _iso(h[1]), "from_department": h[2], "to_department": h[3],
                               "from_designation": h[4], "to_designation": h[5], "note": h[6]} for h in hist]
        if hr or is_self:
            out["sections"].append("personal")
            out["personal"] = {"phone": r.phone, "date_of_birth": _iso(r.date_of_birth), "gender": r.gender}
            docs = (await s.execute(text("select id, doc_type, status, expires_on, file_name, uploaded_at from hr.employee_documents where employee_id=:i order by doc_type"),
                                    {"i": r.id})).all()
            out["documents"] = [{"id": d[0], "doc_type": d[1], "status": d[2], "expires_on": _iso(d[3]), "file_name": d[4], "uploaded_at": _iso(d[5])} for d in docs]
        if rbac.can(ctx, "employee.read_restricted"):
            out["sections"].append("restricted")
            out["restricted"] = {"nid_number": crypto.mask(r.nid_number), "tin_number": crypto.mask(r.tin_number), "bank_account": crypto.mask(r.bank_account)}
        if not is_self and ({"personal", "restricted"} & set(out["sections"])):
            s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="employee.read", target=f"employee:{r.id}", status="ok",
                             meta={"sections": out["sections"]}))
            await s.commit()
    return out


async def _next_code(s: AsyncSession) -> str:
    await s.execute(text("select pg_advisory_xact_lock(hashtext('hr.employees.code'))"))  # two HR users creating at once get different codes
    n = (await s.execute(text("select coalesce(max(substring(code from 'EMP-([0-9]+)')::int), 0) from hr.employees where code ~ '^EMP-[0-9]+$'"))).scalar_one()
    return f"EMP-{n + 1:03d}"


async def _ref_id(s: AsyncSession, sql: str, value, what: str) -> int | None:
    if value in (None, ""):
        return None
    found = (await s.execute(text(sql), {"v": value})).scalar()
    if found is None:
        raise Invalid(f"Unknown {what}: {value}.")
    return found


async def create(ctx: HRRequestContext, data: dict) -> dict:
    """A new hire. The record starts as 'onboarding'; finishing the onboarding workflow makes it active and creates the sign-in."""
    rbac.authorize(ctx, "employee.create")
    async with db.session() as s, s.begin():
        out = await insert(s, ctx, data)
    return {k: v for k, v in out.items() if k != "employee_id"}


async def insert(s, ctx: HRRequestContext, data: dict) -> dict:
    """The new-hire insert in the caller's transaction (also used when a hire is made from an accepted offer). The caller authorises."""
    if data["employment_type"] == "contract" and not data.get("contract_end"):
        raise Invalid("A contract employee needs a contract end date.")
    if (await s.execute(text("select 1 from hr.employees where lower(email)=lower(:e)"), {"e": data["email"]})).first():
        raise Conflict("Someone already has that work email.")
    dept = await _ref_id(s, "select id from hr.departments where code=:v", data["department_code"], "department")
    desig = await _ref_id(s, "select id from hr.designations where id=:v", data["designation_id"], "designation")
    dept_of_desig = (await s.execute(text("select department_id from hr.designations where id=:i"), {"i": desig})).scalar()
    if dept_of_desig is not None and dept_of_desig != dept:
        raise Invalid("That designation belongs to another department.")
    mgr = await _ref_id(s, "select id from hr.employees where code=:v and status = any(array['active','probation'])", data.get("manager_code"), "manager")
    shift = await _ref_id(s, "select id from hr.shifts where id=:v", data.get("shift_id"), "shift")
    code = await _next_code(s)
    shared = data.get("bank_account") and (await s.execute(text("select 1 from hr.employees where bank_account_index=:x"),
                                                            {"x": crypto.blind_index(data["bank_account"])})).first()
    eid = (await s.execute(text(
        "insert into hr.employees (code, full_name, email, phone, gender, date_of_birth, department_id, designation_id, manager_id, shift_id, work_location, "
        "join_date, employment_type, status, contract_end, nid_number, tin_number, bank_account, bank_account_index) values "
        "(:code,:name,:email,:phone,:gender,:dob,:dept,:desig,:mgr,:shift,:loc,:join,:etype,'onboarding',:cend,:nid,:tin,:acct,:idx) returning id"),
        {"code": code, "name": data["full_name"].strip(), "email": data["email"].strip().lower(), "phone": data["phone"].strip(), "gender": data["gender"],
         "dob": data["date_of_birth"], "dept": dept, "desig": desig, "mgr": mgr, "shift": shift, "loc": data["work_location"].strip(),
         "join": data["join_date"], "etype": data["employment_type"], "cend": data.get("contract_end"),
         "nid": crypto.encrypt(data.get("nid_number") or ""), "tin": crypto.encrypt(data.get("tin_number") or ""),
         "acct": crypto.encrypt(data.get("bank_account") or ""), "idx": crypto.blind_index(data.get("bank_account"))})).scalar_one()
    await history.start(s, eid, data["join_date"], {"department_id": dept, "designation_id": desig, "manager_id": mgr, "shift_id": shift,
                                                     "work_location": data["work_location"].strip()})
    s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="employee.create", target=f"employee:{eid}", status="ok", meta={"code": code}))
    return {"employee_id": eid, "employee_code": code, "status": "onboarding",
            "warnings": ["Another employee has the same bank account. The payroll check will flag it until it is corrected."] if shared else [],
            "next_step": "Start onboarding for this person. When its tasks are done, they become active and can sign in."}


async def update(ctx: HRRequestContext, code: str, changes: dict) -> dict:
    """Plain corrections only. The changed field names are audited, never the values."""
    rbac.authorize(ctx, "employee.update")
    changes = {k: (v.strip() if isinstance(v, str) else v) for k, v in changes.items() if k in EDITABLE}
    if not changes:
        raise Invalid(f"Nothing to change. Editable fields: {', '.join(EDITABLE)}. Department, designation, manager and status change through a workflow.")
    if "full_name" in changes and not changes["full_name"]:
        raise Invalid("The name cannot be empty.")
    if "phone" in changes and not PHONE.match(changes["phone"] or ""):
        raise Invalid("Enter a phone number with digits only (a leading + and spaces or dashes are fine).")
    async with db.session() as s, s.begin():
        eid = (await s.execute(text("select id from hr.employees where code=:c for update"), {"c": code})).scalar()
        if eid is None:
            raise NotFound(f"No employee {code}.")
        if "shift_id" in changes:
            await _ref_id(s, "select id from hr.shifts where id=:v", changes["shift_id"], "shift")
        job = {k: changes.pop(k) for k in ("shift_id", "work_location") if k in changes}
        if job:  # part of the dated job record: changes from today (from the first day for someone not yet joined)
            join = (await s.execute(text("select join_date from hr.employees where id=:i"), {"i": eid})).scalar()
            await history.record(s, eid, max(clock.today(), join), "shift_change" if set(job) == {"shift_id"} else "correction", job)
        if changes:
            sets = ", ".join(f"{k}=:{k}" for k in changes)
            await s.execute(text(f"update hr.employees set {sets} where id=:id"), {**changes, "id": eid})  # keys come from EDITABLE only
        changes = {**changes, **job}
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="employee.update", target=f"employee:{eid}", status="ok",
                         meta={"fields": sorted(changes)}))
    return await profile(ctx, code)


async def org_chart(ctx: HRRequestContext) -> list[dict]:
    """Every current employee with their manager's code; the page builds the tree."""
    rbac.authorize(ctx, "directory.read")
    async with db.session() as s:
        rows = (await s.execute(text(_BASE + "where e.status = any(:cur) order by e.full_name"), {"cur": list(CURRENT)})).all()
    return [{"employee_code": r.code, "full_name": r.full_name, "designation": r.designation, "department": r.dept, "manager_code": r.manager_code} for r in rows]

