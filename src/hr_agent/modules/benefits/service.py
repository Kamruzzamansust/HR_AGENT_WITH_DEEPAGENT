"""Dependants and claims (stage S3). People only: the assistant has no tool here.

- Dependants: an employee registers a spouse or child; HR (`benefits.manage`, never for their own) verifies it. Only a verified
  dependant can be named on a medical claim.
- Claims: an employee claims back money spent for work (expense) or on medical care for themselves or a verified dependant, with a
  receipt (PDF, PNG or JPEG, encrypted at rest; the same file is never accepted twice). Limits are pay-policy data (`Policy.claims`):
  an expense claim has a per-claim maximum; medical claims share one yearly cap per employee (calendar year of the spending, pending and
  approved claims count). A claim is made within `claim_within_days` of the spending.
- Approval: the line manager (the HR manager when there is none); a claim above `hr_approval_above` then also goes to the HR manager.
  An HR manager's claim goes to their reporting manager only, and when the first approver is an HR manager there is no second step.
  Nobody approves their own claim. Approval is refused once the person's final settlement is prepared. Once fully approved the claim becomes a `reimbursement` payroll adjustment in the next open month,
  paid with salary and not taxed (`payroll/adjustments.py`). A person who leaves is paid it in the final settlement.
- Receipts are seen by the claimant, the person deciding and HR; every download is audited. What was bought and for whom is hidden from
  the assistant (`claim_details`), as it may be health data.
"""
import contextlib
import hashlib
from datetime import date, timedelta

import filetype
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, crypto, db, rbac, storage
from hr_agent.core.errors import Conflict, DomainError, Invalid, NotAllowed, NotFound
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.approvals.models import ApprovalRequest
from hr_agent.modules.approvals.service import Handler
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.notifications import service as notifications
from hr_agent.modules.payroll import adjustments, policy

RELATIONS = ("spouse", "child")
CATEGORIES = {"expense": ("travel", "meals", "phone", "supplies", "other"),
              "medical": ("consultation", "medicine", "test", "hospital", "other")}
RECEIPT_TYPES = {"application/pdf": "pdf", "image/png": "png", "image/jpeg": "jpg"}
OPEN = ("pending", "approved")


def _audit(ctx: HRRequestContext, action: str, target: str, meta: dict | None = None) -> AuditEvent:
    return AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action=action, target=target, status="ok", meta=meta)


async def _rules(s: AsyncSession) -> policy.Claims:
    _, pol = await policy.current(s)
    return pol.claims


async def _medical_used(s: AsyncSession, eid: int, year: int, skip: int | None = None) -> int:
    return int((await s.execute(text("select coalesce(sum(amount),0) from hr.claims where employee_id=:e and kind='medical' and status in ('pending','approved') "
                                     "and extract(year from spent_on)=:y and id <> coalesce(:k, 0)"), {"e": eid, "y": year, "k": skip})).scalar())


# ---- dependants ---------------------------------------------------------------------------------------------------------------------------
def _dep(r) -> dict:
    return {"id": r[0], "full_name": r[1], "relation": r[2], "birth_date": r[3].isoformat(), "status": r[4]}


async def add_dependant(ctx: HRRequestContext, full_name: str, relation: str, birth_date: date) -> dict:
    rbac.authorize(ctx, "benefits.self")
    name = " ".join((full_name or "").split())
    if not 2 <= len(name) <= 120:
        raise Invalid("Give the dependant's full name.")
    if relation not in RELATIONS:
        raise Invalid("A dependant is a spouse or a child.")
    if birth_date > clock.today():
        raise Invalid("The birth date is in the future.")
    async with db.session() as s, s.begin():
        if (await s.execute(text("select 1 from hr.dependants where employee_id=:e and lower(full_name)=lower(:n) and birth_date=:b and status in ('pending','verified')"),
                            {"e": ctx.employee_id, "n": name, "b": birth_date})).first():
            raise Conflict("This dependant is already registered.")
        did = (await s.execute(text("insert into hr.dependants (employee_id, full_name, relation, birth_date, status, created_at) "
                                    "values (:e,:n,:r,:b,'pending',:t) returning id"),
                               {"e": ctx.employee_id, "n": name, "r": relation, "b": birth_date, "t": clock.now()})).scalar_one()
        s.add(_audit(ctx, "benefits.dependant_add", f"dependant:{did}", {"relation": relation}))
    return {"id": did, "full_name": name, "relation": relation, "birth_date": birth_date.isoformat(), "status": "pending"}


async def remove_dependant(ctx: HRRequestContext, dependant_id: int) -> dict:
    rbac.authorize(ctx, "benefits.self")
    async with db.session() as s, s.begin():
        await s.execute(text("select 1 from hr.employees where id=:i for update"), {"i": ctx.employee_id})  # as an enrolment does
        if (await s.execute(text("select 1 from hr.benefit_enrolments where employee_id=:e and action='join' and status in ('active','pending') "
                                 "and dependant_ids @> to_jsonb(cast(:i as int))"), {"e": ctx.employee_id, "i": dependant_id})).first():
            raise Conflict("This dependant is on your health cover: change the cover first (outside the enrolment window that is a life event HR approves).")
        done = await s.execute(text("update hr.dependants set status='removed' where id=:i and employee_id=:e and status in ('pending','verified','rejected')"),
                               {"i": dependant_id, "e": ctx.employee_id})
        if not done.rowcount:
            raise NotFound("Dependant not found")
        s.add(_audit(ctx, "benefits.dependant_remove", f"dependant:{dependant_id}"))
    return {"id": dependant_id, "status": "removed"}


async def dependants_to_verify(ctx: HRRequestContext) -> list[dict]:
    rbac.authorize(ctx, "benefits.manage")
    async with db.session() as s:
        rows = (await s.execute(text("select d.id, d.full_name, d.relation, d.birth_date, d.status, e.code, e.full_name from hr.dependants d "
                                     "join hr.employees e on e.id=d.employee_id where d.status='pending' order by d.created_at limit 200"))).all()
    return [{**_dep(r), "employee_code": r[5], "employee_name": r[6]} for r in rows]


async def verify_dependant(ctx: HRRequestContext, dependant_id: int, verified: bool) -> dict:
    """HR checks the papers (marriage or birth certificate) outside the system and records the result."""
    rbac.authorize(ctx, "benefits.manage")
    async with db.session() as s, s.begin():
        r = (await s.execute(text("select employee_id, status from hr.dependants where id=:i for update"), {"i": dependant_id})).first()
        if not r or r[1] != "pending":
            raise NotFound("No dependant waiting with that id")
        if r[0] == ctx.employee_id:
            raise NotAllowed("Someone else verifies your own dependants.")
        status = "verified" if verified else "rejected"
        await s.execute(text("update hr.dependants set status=:st, verified_by_id=:b where id=:i"), {"st": status, "b": ctx.employee_id, "i": dependant_id})
        await notifications.notify(s, r[0], "benefits", f"Dependant {status}", f"A dependant you registered was {status} by HR.", f"dependant:{dependant_id}")
        s.add(_audit(ctx, "benefits.dependant_verify", f"dependant:{dependant_id}", {"status": status}))
    return {"id": dependant_id, "status": status}


# ---- claims ---------------------------------------------------------------------------------------------------------------------------
# HR executives manage claims but not the HR managers' own (their manager decides those, and HR executives report to them)
_NOT_HR_MANAGER = "not exists (select 1 from hr.users x where x.employee_id=c.employee_id and x.role='hr_manager')"
_CLAIM = ("select c.id, c.kind, c.category, c.spent_on, c.amount, c.description, c.status, c.stage, c.pay_year, c.pay_month, c.created_at, "
          "d.full_name, d.relation, e.code, e.full_name from hr.claims c join hr.employees e on e.id=c.employee_id left join hr.dependants d on d.id=c.dependant_id ")


def _claim(r) -> dict:
    return {"id": r[0], "kind": r[1], "category": r[2], "spent_on": r[3].isoformat(), "amount": r[4], "description": r[5], "status": r[6],
            "waiting_for": ("line manager" if r[7] == "manager" else "HR manager") if r[6] == "pending" else None,
            "paid_with": f"{r[8]}-{r[9]:02d}" if r[8] else None, "created_at": r[10].isoformat(),
            "for_whom": f"{r[11]} ({r[12]})" if r[11] else "self", "employee_code": r[13], "employee_name": r[14]}


async def mine(ctx: HRRequestContext) -> dict:
    rbac.authorize(ctx, "benefits.self")
    async with db.session() as s:
        c = await _rules(s)
        deps = (await s.execute(text("select id, full_name, relation, birth_date, status from hr.dependants where employee_id=:e and status <> 'removed' "
                                     "order by id"), {"e": ctx.employee_id})).all()
        claims = (await s.execute(text(_CLAIM + "where c.employee_id=:e order by c.created_at desc, c.id desc limit 100"), {"e": ctx.employee_id})).all()
        used = await _medical_used(s, ctx.employee_id, clock.today().year)
    return {"offered": c.enabled, "expense_max_per_claim": c.expense_max_per_claim, "medical_yearly_cap": c.medical_yearly_cap,
            "medical_used_this_year": used, "claim_within_days": c.claim_within_days, "categories": {k: list(v) for k, v in CATEGORIES.items()},
            "dependants": [_dep(r) for r in deps], "claims": [_claim(r) for r in claims]}


async def submit(ctx: HRRequestContext, kind: str, category: str, spent_on: date, amount: int, description: str,
                 dependant_id: int | None, receipt: bytes) -> dict:
    rbac.authorize(ctx, "benefits.self")
    description = " ".join((description or "").split())
    if kind not in CATEGORIES or category not in CATEGORIES[kind]:
        raise Invalid(f"Kind is expense or medical; categories: {', '.join(CATEGORIES.get(kind, CATEGORIES['expense']))}.")
    if not 3 <= len(description) <= 200:
        raise Invalid("Say what the money was spent on (3 to 200 characters).")
    if amount < 1:
        raise Invalid("Give the amount in BDT.")
    if dependant_id is not None and kind != "medical":
        raise Invalid("Only a medical claim can be for a dependant.")
    if spent_on > clock.today():
        raise Invalid("The spending date is in the future.")
    if not receipt or len(receipt) > storage.MAX_BYTES:
        raise Invalid(f"Attach the receipt (at most {storage.MAX_BYTES // (1024 * 1024)} MB).")
    ft = filetype.guess(receipt)
    if ft is None or ft.mime not in RECEIPT_TYPES:
        raise Invalid("The receipt must be a PDF, PNG or JPEG file.")
    digest = crypto.blind_index(hashlib.sha256(receipt).hexdigest())
    key = None
    try:
        async with db.session() as s, s.begin():
            await s.execute(text("select id from hr.employees where id=:i for update"), {"i": ctx.employee_id})  # one claim at a time per person (cap check)
            c = await _rules(s)
            if not c.enabled:
                raise Invalid("The company does not offer claims yet.")
            if spent_on < clock.today() - timedelta(days=c.claim_within_days):
                raise Invalid(f"A claim is made within {c.claim_within_days} days of the spending.")
            if kind == "expense" and amount > c.expense_max_per_claim:
                raise Invalid(f"An expense claim is at most {c.expense_max_per_claim:,} BDT.")
            if kind == "medical":
                if dependant_id is not None and not (await s.execute(text("select 1 from hr.dependants where id=:d and employee_id=:e and status='verified'"),
                                                                     {"d": dependant_id, "e": ctx.employee_id})).first():
                    raise Invalid("Name a dependant HR has verified.")
                used = await _medical_used(s, ctx.employee_id, spent_on.year)
                if used + amount > c.medical_yearly_cap:
                    raise Invalid(f"Medical claims are at most {c.medical_yearly_cap:,} BDT a year; {used:,} is already claimed for {spent_on.year}.")
            if (await s.execute(text("select 1 from hr.claims where receipt_hash=:h and status in ('pending','approved')"), {"h": digest})).first():
                raise Conflict("This receipt was already claimed.")
            if (await s.execute(text("select 1 from hr.final_settlements f where f.employee_id=:e and f.status in ('pending','approved') "
                                     "and f.last_working_day >= (select x.join_date from hr.employees x where x.id=f.employee_id)"), {"e": ctx.employee_id})).first():  # this employment's
                raise Conflict("Your final settlement is already prepared; ask HR to add the claim to it.")
            mgr, code = await _first_approver(s, ctx.employee_id)
            stage = "manager" if mgr else "hr"
            key = storage.put("receipts", receipt)  # only once every rule passed
            cid = (await s.execute(text(
                "insert into hr.claims (employee_id, kind, category, dependant_id, spent_on, amount, description, receipt_file, receipt_hash, status, stage, created_at) "
                "values (:e,:k,:c,:d,:s,:a,:x,:f,:h,'pending',:st,:t) returning id"),
                {"e": ctx.employee_id, "k": kind, "c": category, "d": dependant_id, "s": spent_on, "a": amount, "x": description,
                 "f": f"storage:{key}.{RECEIPT_TYPES[ft.mime]}", "h": digest, "st": stage, "t": clock.now()})).scalar_one()
            req = await _ask(s, cid, code, kind, amount, stage, ctx.employee_id, mgr)
            s.add(_audit(ctx, "benefits.claim_submit", f"claim:{cid}", {"kind": kind, "amount": amount, "approval_id": req.id}))
    except BaseException as e:  # also on cancellation: no receipt file without its claim row
        if key:
            with contextlib.suppress(OSError):
                storage.delete(key)
        if isinstance(e, IntegrityError) and "uq_claims_open_receipt" in str(e.orig):  # the same receipt sent at the same moment by someone else
            raise Conflict("This receipt was already claimed.") from None
        raise
    return {"claim_id": cid, "approval_id": req.id, "status": "pending", "approver": "line manager" if mgr else "HR manager"}


async def _role(s: AsyncSession, eid: int | None) -> str | None:
    return (await s.execute(text("select role from hr.users where employee_id=:e and is_active"), {"e": eid})).scalar() if eid else None


async def _first_approver(s: AsyncSession, eid: int) -> tuple[int | None, str]:
    """(line manager who decides, or None for the HR managers; employee code). An HR manager's claim goes to their own reporting manager."""
    mgr, code = (await s.execute(text("select manager_id, code from hr.employees where id=:i"), {"i": eid})).one()
    mgr = await approvals.deciding_manager(s, mgr)
    if mgr is None and await _role(s, eid) == "hr_manager":
        raise Invalid("Your claim goes to your reporting manager, and you have none who can approve. Ask HR to set one first.")
    return mgr, code


async def _ask(s: AsyncSession, cid: int, code: str, kind: str, amount: int, stage: str, requested_by: int, mgr: int | None) -> ApprovalRequest:
    req = await approvals.create(s, type_="claim", payload={"claim_id": cid, "employee_code": code, "kind": kind, "amount": amount, "stage": stage},
                                 requested_by_id=requested_by, required_role="manager" if stage == "manager" else "hr_manager",
                                 approver_id=mgr if stage == "manager" else None)
    await s.execute(text("update hr.claims set approval_id=:r, stage=:st where id=:i"), {"r": req.id, "st": stage, "i": cid})
    return req


async def cancel(ctx: HRRequestContext, claim_id: int) -> dict:
    rbac.authorize(ctx, "benefits.self")
    async with db.session() as s, s.begin():
        ap = (await s.execute(text("select id from approval.requests where type='claim' and status='pending' and (payload->>'claim_id')::int=:i "
                                   "and requested_by_id=:e for update"), {"i": claim_id, "e": ctx.employee_id})).first()
        if ap is None:
            raise Conflict("No pending claim with that id was found for you.")
        await approvals.close(s, await s.get(ApprovalRequest, ap[0]), "cancelled")
        s.add(_audit(ctx, "benefits.claim_cancel", f"claim:{claim_id}"))
    return {"claim_id": claim_id, "status": "cancelled"}


async def listing(ctx: HRRequestContext, status: str | None = None) -> list[dict]:
    rbac.authorize(ctx, "benefits.manage")
    async with db.session() as s:
        rows = (await s.execute(text(_CLAIM + "where (cast(:st as text) is null or c.status=:st) and (:all or " + _NOT_HR_MANAGER + ") "
                                     "order by c.created_at desc, c.id desc limit 200"), {"st": status, "all": ctx.role == "hr_manager"})).all()
    return [_claim(r) for r in rows]


async def receipt(ctx: HRRequestContext, claim_id: int) -> tuple[bytes, str]:
    """The claimant, whoever may decide the pending approval, or HR. Audited."""
    rbac.authorize(ctx, "benefits.self")
    async with db.session() as s, s.begin():
        r = (await s.execute(text("select c.receipt_file, c.employee_id, c.approval_id, e.code from hr.claims c join hr.employees e on e.id=c.employee_id where c.id=:i"),
                             {"i": claim_id})).first()
        if not r:
            raise NotFound("Claim not found")
        req = await s.get(ApprovalRequest, r[2]) if r[2] else None
        deciding = req is not None and req.status == "pending" and approvals.is_eligible(ctx, req) and rbac.can(ctx, "approval.decide")
        hr_sees = rbac.can(ctx, "benefits.manage") and (ctx.role == "hr_manager" or await _role(s, r[1]) != "hr_manager")
        if not (ctx.employee_id == r[1] or deciding or hr_sees):
            raise NotFound("Claim not found")
        s.add(_audit(ctx, "benefits.receipt_download", f"claim:{claim_id}"))
    key, ext = r[0].removeprefix("storage:").rsplit(".", 1)
    return storage.get(key), f"{r[3]}-claim-{claim_id}-receipt.{ext}"


# ---- approval-engine handler: claim ------------------------------------------------------------------------------------------------------------
async def _lock(s: AsyncSession, req) -> tuple:
    p = req.payload
    row = (await s.execute(text("select c.employee_id, c.kind, c.amount, c.status, c.stage, e.code, c.spent_on from hr.claims c join hr.employees e on e.id=c.employee_id "
                                "where c.id=:i for update of c"), {"i": p["claim_id"]})).first()
    if row is None:
        raise DomainError("claim no longer exists")
    if (row[5], row[1], row[2], row[4]) != (p["employee_code"], p["kind"], p["amount"], p["stage"]):
        raise Conflict("The claim does not match the approval request")
    if row[3] != "pending":
        raise Conflict(f"The claim is already {row[3]}")
    return row


async def _on_approved(s: AsyncSession, req, approver_id: int) -> None:
    eid, kind, amount, _st, stage, code, spent_on = await _lock(s, req)
    cid = req.payload["claim_id"]
    if approver_id == eid:
        raise NotAllowed("You cannot approve your own claim.")
    # the employee row lock orders this against settlement.propose, which locks it too: one of them sees the other
    await s.execute(text("select id from hr.employees where id=:i for update"), {"i": eid})
    if (await s.execute(text("select 1 from hr.claims c join hr.dependants d on d.id=c.dependant_id where c.id=:i and d.status <> 'verified'"),
                        {"i": cid})).first():
        raise Conflict("The dependant on this claim is no longer registered; reject it.")
    c = await _rules(s)
    if kind == "medical" and await _medical_used(s, eid, spent_on.year, skip=cid) + amount > c.medical_yearly_cap:
        raise Conflict("This claim would take the person over the yearly medical cap; reject it.")
    if (stage == "manager" and amount > c.hr_approval_above and await _role(s, eid) != "hr_manager"
            and await _role(s, approver_id) != "hr_manager"):  # an HR manager already decided (or the claim is an HR manager's own)
        await _ask(s, cid, code, kind, amount, "hr", eid, None)
        await notifications.notify(s, eid, "benefits", "Claim approved by your manager", f"Your {kind} claim of {amount:,} BDT now goes to the HR manager.", f"claim:{cid}")
        return
    if (await s.execute(text("select 1 from hr.final_settlements f where f.employee_id=:e and f.status in ('pending','approved') "
                             "and f.last_working_day >= (select x.join_date from hr.employees x where x.id=f.employee_id)"), {"e": eid})).first():  # this employment's (a re-hire's old one does not count)
        raise Conflict("This person's final settlement is already prepared; reject the claim and add it to the settlement instead.")
    leaving = (await s.execute(text("select exit_date from hr.employees where id=:i"), {"i": eid})).scalar()
    y, m = await adjustments.next_open_month(s)
    await s.execute(text("insert into hr.payroll_adjustments (employee_id, year, month, kind, amount, note, status, approval_id, created_by_id, created_at) "
                         "values (:e,:y,:m,'reimbursement',:a,:n,'approved',:r,:e,:t)"),
                    {"e": eid, "y": y, "m": m, "a": amount, "n": f"{kind.capitalize()} claim #{cid}", "r": req.id, "t": clock.now()})
    await s.execute(text("update hr.claims set status='approved', pay_year=:y, pay_month=:m, decided_at=:t where id=:i"), {"y": y, "m": m, "t": clock.now(), "i": cid})
    when = "in your final settlement" if _settled_by_settlement(leaving, y, m) else f"with the {y}-{m:02d} salary"
    await notifications.notify(s, eid, "benefits", "Claim approved", f"Your {kind} claim of {amount:,} BDT will be paid {when}.", f"claim:{cid}")


def _settled_by_settlement(exit_date: date | None, y: int, m: int) -> bool:
    """Is a line for month (y, m) paid by the final settlement rather than a run? Mirrors `payroll/settlement.py` and the run's people:
    a month-end leaver is in their exit month's run; anyone else is in no run from their exit month on."""
    if exit_date is None:
        return False
    month_end = (exit_date + timedelta(days=1)).day == 1
    return (exit_date.year, exit_date.month) < (y, m) or ((exit_date.year, exit_date.month) == (y, m) and not month_end)


async def _on_closed(s: AsyncSession, req, status: str) -> None:
    eid, kind, amount, *_ = await _lock(s, req)
    await s.execute(text("update hr.claims set status=:st, decided_at=:t where id=:i"), {"st": status, "t": clock.now(), "i": req.payload["claim_id"]})
    if status != "cancelled":
        await notifications.notify(s, eid, "benefits", f"Claim {status}", f"Your {kind} claim of {amount:,} BDT was {status}.", f"claim:{req.payload['claim_id']}")


async def _describe(s: AsyncSession, req) -> dict:
    p = req.payload
    row = (await s.execute(text(_CLAIM + "where c.id=:i"), {"i": p["claim_id"]})).first()
    if row is None:
        return {"summary": "Claim (record missing)"}
    x = _claim(row)
    # everything about the spending is in claim_details, hidden from the assistant: even "medical" with an amount is health data
    details = {"kind": x["kind"], "amount": x["amount"], "spent_on": x["spent_on"], "category": x["category"], "description": x["description"], "for": x["for_whom"]}
    c = await _rules(s)
    if x["kind"] == "medical":
        eid = (await s.execute(text("select employee_id, spent_on from hr.claims where id=:i"), {"i": p["claim_id"]})).one()
        details |= {"medical_claimed_this_year": await _medical_used(s, eid[0], eid[1].year), "medical_yearly_cap": c.medical_yearly_cap}
    out = {"employee_code": x["employee_code"], "employee_name": x["employee_name"], "stage": "line manager" if p["stage"] == "manager" else "HR manager",
           "receipt": f"/api/v1/claims/{p['claim_id']}/receipt", "claim_details": details}
    claimant = (await s.execute(text("select employee_id from hr.claims where id=:i"), {"i": p["claim_id"]})).scalar()
    if (p["stage"] == "manager" and x["amount"] > c.hr_approval_above and await _role(s, req.approver_id) != "hr_manager"
            and await _role(s, claimant) != "hr_manager"):
        out["note"] = f"Above {c.hr_approval_above:,} BDT: after you approve, the HR manager approves too."
    return out


approvals.register("claim", Handler(on_approved=_on_approved, on_closed=_on_closed, describe=_describe))
