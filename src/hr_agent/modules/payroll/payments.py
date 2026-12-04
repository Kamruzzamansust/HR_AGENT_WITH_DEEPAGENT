"""Salary payment details and payment files (S2).

Payment details: how a person is paid, by bank transfer (BEFTN: the branch's 9-digit routing number and the account number) or by mobile
wallet (bKash, Nagad, Rocket). A changed account is the classic payroll fraud, so a change is a request: HR or payroll asks, the HR manager
approves (an HR manager's own goes to their reporting manager), nobody changes their own, the person is told, and an account already used by
someone else is refused. Account and wallet numbers are stored encrypted, also inside the approval request, and shown to the last four.

Payment files: for a run already handed to Finance, payroll asks for the bank file or the wallet file; the HR manager approves; the requester
downloads it once. The file is built at download from the run's net pay and the details then on record, in the column layout the company set
in the pay policy (each bank asks for its own). People without usable details are listed as exceptions and left out (paid another way).
Downloads are audited with the file's SHA-256 and never cached. The assistant has no tool here and never sees an account or wallet number.
"""
import csv
import hashlib
import io
import json
import re
from typing import Literal

from pydantic import BaseModel, Field
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, crypto, db, rbac
from hr_agent.core.errors import Conflict, Invalid, NotAllowed, NotFound
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.approvals.models import ApprovalRequest
from hr_agent.modules.approvals.service import Handler
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.notifications import service as notifications
from hr_agent.modules.payroll import policy
from hr_agent.modules.payroll.compensation import _approver

WALLETS = ("bkash", "nagad", "rocket")
ROUTING = re.compile(r"^\d{9}$")
ACCOUNT = re.compile(r"^[0-9A-Za-z-]{6,30}$")
WALLET = re.compile(r"^01[3-9]\d{8}$")  # Bangladesh mobile number


def _audit(ctx: HRRequestContext, action: str, target: str, meta: dict | None = None) -> AuditEvent:
    return AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action=action, target=target, status="ok", meta=meta)


def _last4(plain: str | None) -> str | None:
    return f"****{plain[-4:]}" if plain else None


# ---- payment details ---------------------------------------------------------------------------------------------------------------------
class DetailsIn(BaseModel):
    method: Literal["bank", "bkash", "nagad", "rocket"]
    routing_number: str | None = Field(default=None, max_length=9)
    account_number: str | None = Field(default=None, max_length=30)  # empty: keep the account on record
    wallet_number: str | None = Field(default=None, max_length=11)
    reason: str = Field(min_length=5, max_length=200)


async def _wallet_taken(s: AsyncSession, wallet: str, employee_id: int) -> bool:
    return (await s.execute(text("select 1 from hr.payment_details where wallet_index=:x and employee_id<>:i"),
                            {"x": crypto.blind_index(wallet), "i": employee_id})).first() is not None


async def _employee(s: AsyncSession, code: str):
    e = (await s.execute(text("select id, code, full_name, bank_account, status from hr.employees where code=:c"), {"c": (code or "").strip().upper()})).mappings().first()
    if not e:
        raise NotFound("Employee not found")
    return e


async def view(ctx: HRRequestContext, code: str) -> dict:
    """Method, routing number and the last four of the account or wallet, plus any change waiting for approval."""
    rbac.authorize(ctx, "payment.details")
    async with db.session() as s:
        e = await _employee(s, code)
        d = (await s.execute(text("select method, routing_number, wallet_number, updated_at from hr.payment_details where employee_id=:i"), {"i": e["id"]})).mappings().first()
        pending = (await s.execute(text("select id from approval.requests where type='payment_details' and status='pending' and payload->>'employee_code'=:c"),
                                   {"c": e["code"]})).scalar()
    return {"employee_code": e["code"], "method": d["method"] if d else None, "routing_number": d["routing_number"] if d else None,
            "account_number": crypto.mask(e["bank_account"]), "wallet_number": crypto.mask(d["wallet_number"]) if d else None,
            "updated_at": d["updated_at"].isoformat() if d else None, "pending_approval_id": pending}


async def propose_change(ctx: HRRequestContext, code: str, body: DetailsIn) -> dict:
    rbac.authorize(ctx, "payment.details")
    routing, account, wallet = (body.routing_number or "").strip(), (body.account_number or "").replace(" ", ""), (body.wallet_number or "").strip()
    if body.method == "bank":
        if not ROUTING.match(routing):
            raise Invalid("The branch routing number is 9 digits.")
        if account and not ACCOUNT.match(account):
            raise Invalid("The account number is 6 to 30 letters, digits or hyphens.")
        wallet = ""
    else:
        if not WALLET.match(wallet):
            raise Invalid("The wallet number is an 11-digit mobile number starting 01.")
        routing, account = "", ""
    async with db.session() as s, s.begin():
        e = await _employee(s, code)
        if e["id"] == ctx.employee_id:
            raise NotAllowed("You cannot change your own payment details; ask HR.")
        if body.method == "bank" and not account and not crypto.decrypt(e["bank_account"]):
            raise Invalid("There is no account number on record: give one.")
        if (await s.execute(text("select 1 from approval.requests where type='payment_details' and status='pending' and payload->>'employee_code'=:c"), {"c": e["code"]})).first():
            raise Conflict(f"{e['code']} already has a payment details change waiting for approval.")
        if account and (await s.execute(text("select 1 from hr.employees where bank_account_index=:x and id<>:i"),
                                        {"x": crypto.blind_index(account), "i": e["id"]})).first():
            raise Conflict("That account number is already on record for another person.")
        if wallet and await _wallet_taken(s, wallet, e["id"]):
            raise Conflict("That wallet number is already on record for another person.")
        payload = {"employee_code": e["code"], "method": body.method, "routing_number": routing or None,
                   "account_number_enc": crypto.encrypt(account) if account else None, "account_last4": _last4(account),
                   "wallet_number_enc": crypto.encrypt(wallet) if wallet else None, "wallet_last4": _last4(wallet), "reason": body.reason.strip()}
        req = await approvals.create(s, type_="payment_details", payload=payload, requested_by_id=ctx.employee_id, required_role="hr_manager",
                                     approver_id=await _approver(s, e["id"]))
        s.add(_audit(ctx, "payroll.payment_details_propose", e["code"], {"approval_id": req.id, "method": body.method}))
    return {"approval_id": req.id, "status": "pending", "employee_code": e["code"]}


async def _on_details_approved(s: AsyncSession, req, approver_id: int) -> None:
    p = req.payload
    e = await _employee(s, p["employee_code"])
    if approver_id == e["id"]:
        raise NotAllowed("You cannot approve a change to your own payment details.")
    if p["account_number_enc"]:
        plain = crypto.decrypt(p["account_number_enc"])
        idx = crypto.blind_index(plain)
        if (await s.execute(text("select 1 from hr.employees where bank_account_index=:x and id<>:i"), {"x": idx, "i": e["id"]})).first():
            raise Conflict("That account number is now on record for another person; nothing was changed.")
        await s.execute(text("update hr.employees set bank_account=:a, bank_account_index=:x where id=:i"), {"a": p["account_number_enc"], "x": idx, "i": e["id"]})
    widx = None
    if p["wallet_number_enc"]:
        wallet = crypto.decrypt(p["wallet_number_enc"])
        if await _wallet_taken(s, wallet, e["id"]):
            raise Conflict("That wallet number is now on record for another person; nothing was changed.")
        widx = crypto.blind_index(wallet)
    await s.execute(text(
        "insert into hr.payment_details (employee_id, method, routing_number, wallet_number, wallet_index, approval_id, updated_at) values (:e,:m,:r,:w,:x,:a,:n) "
        "on conflict (employee_id) do update set method=excluded.method, routing_number=excluded.routing_number, wallet_number=excluded.wallet_number, "
        "wallet_index=excluded.wallet_index, approval_id=excluded.approval_id, updated_at=excluded.updated_at"),
        {"e": e["id"], "m": p["method"], "r": p["routing_number"], "w": p["wallet_number_enc"], "x": widx, "a": req.id, "n": clock.now()})
    await notifications.notify(s, e["id"], "payroll", "Salary payment details changed",
                               "Your salary payment details were changed. If you did not ask for this, contact HR at once.", None)
    await notifications.notify(s, req.requested_by_id, "payroll", "Payment details approved", f"The payment details of {e['code']} were changed.", None)


async def _on_details_closed(s: AsyncSession, req, status: str) -> None:
    await notifications.notify(s, req.requested_by_id, "payroll", f"Payment details change {status}",
                               f"The payment details change for {req.payload['employee_code']} was {status}; nothing changed.", None)


async def _describe_details(s: AsyncSession, req) -> dict:
    p = req.payload
    e = await _employee(s, p["employee_code"])
    cur = (await s.execute(text("select method, routing_number, wallet_number from hr.payment_details where employee_id=:i"), {"i": e["id"]})).first()
    return {"employee_code": e["code"], "employee_name": e["full_name"],
            "now": f"{cur[0]}, routing {cur[1] or '-'}, account {crypto.mask(e['bank_account']) or '-'}, wallet {crypto.mask(cur[2]) or '-'}" if cur
            else f"no payment details; account {crypto.mask(e['bank_account']) or '-'}",
            "new_method": p["method"], "new_routing_number": p["routing_number"], "new_account": p["account_last4"] or "unchanged", "new_wallet": p["wallet_last4"],
            "reason": p["reason"], "note": "Check the change with the person before approving. They are told when it is approved."}


# ---- payment files ------------------------------------------------------------------------------------------------------------------------
async def _run(s: AsyncSession, year: int, month: int):
    r = (await s.execute(text("select id, status from hr.payroll_runs where year=:y and month=:m"), {"y": year, "m": month})).first()
    if not r:
        raise NotFound(f"No payroll run for {year}-{month:02d}.")
    if r[1] != "handed_to_finance":
        raise Conflict(f"The {year}-{month:02d} run is '{r[1]}'. A payment file is made only after the run is handed to Finance.")
    return r[0]


async def _lines(s: AsyncSession, run_id: int, kind: str) -> tuple[list[dict], list[str]]:
    """Lines for the file (decrypted numbers, so call only to count or to build the file) and the codes that cannot be paid this way."""
    rows = (await s.execute(text(
        "select e.code, e.full_name, e.bank_account, d.method, d.routing_number, d.wallet_number, p.net_pay from hr.payroll_records p "
        "join hr.employees e on e.id=p.employee_id left join hr.payment_details d on d.employee_id=e.id where p.run_id=:r and p.net_pay > 0 order by e.code"),
        {"r": run_id})).mappings().all()
    lines, exceptions = [], []
    for r in rows:
        if r["method"] is None:
            exceptions.append(r["code"])  # no payment details on record: in neither file
        elif kind == "bank" and r["method"] == "bank":
            acct = crypto.decrypt(r["bank_account"])
            if r["routing_number"] and acct and ACCOUNT.match(acct.replace(" ", "")):
                lines.append({"employee_code": r["code"], "account_name": r["full_name"], "account_number": acct.replace(" ", ""),
                              "routing_number": r["routing_number"], "wallet_provider": "", "wallet_number": "", "amount": r["net_pay"]})
            else:
                exceptions.append(r["code"])
        elif kind == "wallet" and r["method"] in WALLETS:
            w = crypto.decrypt(r["wallet_number"])
            if w and WALLET.match(w):
                lines.append({"employee_code": r["code"], "account_name": r["full_name"], "account_number": "", "routing_number": "",
                              "wallet_provider": r["method"], "wallet_number": w, "amount": r["net_pay"]})
            else:
                exceptions.append(r["code"])
    return lines, exceptions


def _content(lines: list[dict]) -> str:
    """Keyed hash of every line (numbers included): what was approved is what is downloaded. Keyed, so the hash reveals no account."""
    return crypto.blind_index(json.dumps(lines, sort_keys=True, separators=(",", ":")))


async def request_file(ctx: HRRequestContext, year: int, month: int, kind: str) -> dict:
    rbac.authorize(ctx, "payroll.prepare")
    if kind not in ("bank", "wallet"):
        raise Invalid("The file is 'bank' or 'wallet'.")
    async with db.session() as s, s.begin():
        run_id = await _run(s, year, month)
        await s.execute(text("select id from hr.payroll_runs where id=:r for update"), {"r": run_id})
        lines, exceptions = await _lines(s, run_id, kind)
        open_ = (await s.execute(text("select id, status, approval_id, content_hash from hr.payment_files where run_id=:r and kind=:k "
                                      "and status in ('pending','approved') for update"), {"r": run_id, "k": kind})).first()
        if open_ and open_[3] == _content(lines):
            raise Conflict(f"A {kind} file for {year}-{month:02d} is already waiting for approval or download.")
        if open_:  # payment details changed since: the old file can never be approved or downloaded, so it gives way to this one
            if open_[1] == "pending":
                old = (await s.execute(select(ApprovalRequest).where(ApprovalRequest.id == open_[2]).with_for_update())).scalar_one()
                await approvals.close(s, old, "cancelled", reason="Payment details changed; a new file was requested.")
            await s.execute(text("update hr.payment_files set status='stale' where id=:i"), {"i": open_[0]})
        if not lines:
            raise Invalid(f"Nobody in the {year}-{month:02d} run is paid by {kind} with complete details.")
        total = sum(x["amount"] for x in lines)
        req = await approvals.create(s, type_="payment_file", payload={"year": year, "month": month, "kind": kind, "people": len(lines), "total": total},
                                     requested_by_id=ctx.employee_id, required_role="hr_manager", approver_id=None)
        fid = (await s.execute(text("insert into hr.payment_files (run_id, kind, status, people, total, approval_id, requested_by_id, created_at, content_hash) "
                                    "values (:r,:k,'pending',:n,:t,:a,:b,:now,:h) returning id"),
                               {"r": run_id, "k": kind, "n": len(lines), "t": total, "a": req.id, "b": ctx.employee_id, "now": clock.now(),
                                "h": _content(lines)})).scalar_one()
        s.add(_audit(ctx, "payroll.payment_file_request", f"{year}-{month:02d}", {"kind": kind, "file_id": fid, "people": len(lines), "total": total}))
    return {"file_id": fid, "approval_id": req.id, "status": "pending", "people": len(lines), "total": total, "exceptions": exceptions}


async def _on_file_approved(s: AsyncSession, req, approver_id: int) -> None:
    p = req.payload
    f = (await s.execute(text("select id, run_id, status, content_hash from hr.payment_files where approval_id=:a for update"), {"a": req.id})).first()
    if not f or f[2] != "pending":
        raise Conflict("This payment file is no longer waiting for approval.")
    lines, _ = await _lines(s, f[1], p["kind"])
    if _content(lines) != f[3]:
        raise Conflict("Payment details changed since the request; payroll must ask for the file again (that replaces this request).")
    await s.execute(text("update hr.payment_files set status='approved' where id=:i"), {"i": f[0]})
    await notifications.notify(s, req.requested_by_id, "payroll", "Payment file approved",
                               f"The {p['kind']} file for {p['year']}-{p['month']:02d} is approved; download it once from the payroll screen.", None)


async def _on_file_closed(s: AsyncSession, req, status: str) -> None:
    await s.execute(text("update hr.payment_files set status='rejected' where approval_id=:a and status='pending'"), {"a": req.id})
    await notifications.notify(s, req.requested_by_id, "payroll", f"Payment file {status}",
                               f"The {req.payload['kind']} file for {req.payload['year']}-{req.payload['month']:02d} was {status}.", None)


async def _describe_file(s: AsyncSession, req) -> dict:
    p = req.payload
    f = (await s.execute(text("select run_id from hr.payment_files where approval_id=:a"), {"a": req.id})).first()
    exceptions = (await _lines(s, f[0], p["kind"]))[1] if f else []
    return {"period": f"{p['year']}-{p['month']:02d}", "file": "bank transfer (BEFTN)" if p["kind"] == "bank" else "mobile wallet", "people": p["people"],
            "file_total": p["total"], "not_in_file": len(exceptions),
            "note": "Approving lets the requester download the file once. It does not pay anyone: Finance uploads it to the bank."}


def _cell(v) -> str:
    s = str(v)
    return "'" + s if s[:1] in ("=", "+", "-", "@") else s  # a spreadsheet must not run a formula from a name


async def download(ctx: HRRequestContext, file_id: int) -> tuple[str, bytes]:
    rbac.authorize(ctx, "payroll.prepare")
    async with db.session() as s, s.begin():
        f = (await s.execute(text("select f.id, f.run_id, f.kind, f.status, f.people, f.total, f.requested_by_id, r.year, r.month, f.content_hash from hr.payment_files f "
                                  "join hr.payroll_runs r on r.id=f.run_id where f.id=:i for update of f"), {"i": file_id})).mappings().first()
        if not f or f["requested_by_id"] != ctx.employee_id:
            raise NotFound("Payment file not found")  # only the requester downloads it
        if f["status"] != "approved":
            raise Conflict("This file is not approved, or was already downloaded. Ask for a new one if needed.")
        lines, _ = await _lines(s, f["run_id"], f["kind"])
        if _content(lines) != f["content_hash"]:  # marked stale (committed), so a new request is allowed; nothing is handed out
            await s.execute(text("update hr.payment_files set status='stale' where id=:i"), {"i": file_id})
            data = None
        else:
            data = await _build(s, f, lines)
            digest = hashlib.sha256(data).hexdigest()
            await s.execute(text("update hr.payment_files set status='downloaded', downloaded_at=:n, sha256=:h where id=:i"), {"n": clock.now(), "h": digest, "i": file_id})
            s.add(_audit(ctx, "payroll.payment_file_download", f"{f['year']}-{f['month']:02d}", {"file_id": file_id, "kind": f["kind"], "sha256": digest, "people": len(lines)}))
    if data is None:
        raise Conflict("Payment details changed since approval; this file was withdrawn. Ask for the file again.")
    return f"salary-{f['kind']}-{f['year']}-{f['month']:02d}.csv", data


async def _build(s: AsyncSession, f, lines: list[dict]) -> bytes:
    _, pol = await policy.current(s)
    layout = pol.payment_files
    cols = layout.bank_columns if f["kind"] == "bank" else layout.wallet_columns
    ref = layout.reference.replace("{period}", f"{f['year']}-{f['month']:02d}")
    out = io.StringIO()
    w = csv.writer(out, delimiter="\t" if layout.delimiter == "tab" else layout.delimiter, lineterminator="\r\n")
    if layout.header_row:
        w.writerow([c.header for c in cols])
    for x in lines:
        w.writerow([_cell(ref if c.field == "reference" else x[c.field]) for c in cols])
    return out.getvalue().encode()


async def files(ctx: HRRequestContext, year: int, month: int) -> list[dict]:
    rbac.authorize(ctx, "payroll.prepare")
    async with db.session() as s:
        rows = (await s.execute(text("select f.id, f.kind, f.status, f.people, f.total, e.full_name, f.created_at, f.downloaded_at, f.sha256, f.requested_by_id=:me "
                                     "from hr.payment_files f join hr.payroll_runs r on r.id=f.run_id join hr.employees e on e.id=f.requested_by_id "
                                     "where r.year=:y and r.month=:m order by f.id desc"), {"y": year, "m": month, "me": ctx.employee_id})).all()
    return [{"id": r[0], "kind": r[1], "status": r[2], "people": r[3], "total": r[4], "requested_by": r[5], "created_at": r[6].isoformat(),
             "downloaded_at": r[7].isoformat() if r[7] else None, "sha256": r[8], "mine": r[9]} for r in rows]


approvals.register("payment_details", Handler(on_approved=_on_details_approved, on_closed=_on_details_closed, describe=_describe_details))
approvals.register("payment_file", Handler(on_approved=_on_file_approved, on_closed=_on_file_closed, describe=_describe_file))
approvals.AGENT_HIDDEN |= {"account_number_enc", "wallet_number_enc", "account_last4", "wallet_last4", "now", "new_account", "new_wallet", "new_routing_number"}
