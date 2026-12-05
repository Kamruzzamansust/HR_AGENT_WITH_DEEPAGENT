"""Internal e-signature (stage S4). People only: the assistant has no tool here.

A module asks a person to sign one exact file (`request`): a letter after approval, or a policy version HR marked signature-required. The
file's SHA-256 is recorded then. To sign, the person reads the file, asks for a one-time code (6 digits, in-app notification, valid
`CODE_MINUTES`, at most `CODES_PER_HOUR` an hour, `MAX_ATTEMPTS` wrong tries per code), and types their full name as on record plus the
code. Signing re-reads the file and refuses if its hash changed. The record keeps the hash, typed name, time, login and client address;
the code is stored only as an HMAC and the notice that carried it is blanked once used.

Legal note: this is a record of acceptance, not a digital signature under the ICT Act 2006 (that needs a licensed certifying authority).
A certified provider can replace `sign` behind the same `request` and registry.
"""
import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import timedelta
from typing import Awaitable, Callable

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac
from hr_agent.core.config import settings
from hr_agent.core.errors import Conflict, Invalid, NotFound
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.notifications import service as notifications

CODE_MINUTES = 10
CODES_PER_HOUR = 5
MAX_ATTEMPTS = 5


@dataclass
class Subject:
    file: Callable[[AsyncSession, int], Awaitable[bytes]]  # the exact bytes the person signs
    on_signed: Callable[[AsyncSession, dict], Awaitable[None]]  # in the signing transaction


_SUBJECTS: dict[str, Subject] = {}


def register(kind: str, subject: Subject) -> None:
    _SUBJECTS[kind] = subject


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _mac(rid: int, code: str) -> str:
    key = hashlib.sha256(b"hr-agent e-signature code:" + settings.JWT_SECRET.encode()).digest()
    return hmac.new(key, f"{rid}:{code}".encode(), hashlib.sha256).hexdigest()


def _norm(name: str) -> str:
    return " ".join((name or "").split()).casefold()


async def request(s: AsyncSession, kind: str, subject_id: int, employee_id: int, title: str, data: bytes) -> int:
    """Ask a person to sign these exact bytes (in the caller's transaction). An open or signed request for the same thing is reused."""
    if kind not in _SUBJECTS:
        raise Invalid(f"Unknown signature kind {kind!r}.")
    row = (await s.execute(text("select id from hr.signature_requests where kind=:k and subject_id=:s and employee_id=:e and status in ('pending','signed')"),
                           {"k": kind, "s": subject_id, "e": employee_id})).scalar()
    if row:
        return row
    rid = (await s.execute(text("insert into hr.signature_requests (kind, subject_id, employee_id, title, document_sha256, status, code_attempts, codes_sent, created_at) "
                                "values (:k,:s,:e,:t,:h,'pending',0,0,:n) returning id"),
                           {"k": kind, "s": subject_id, "e": employee_id, "t": title[:200], "h": sha256(data), "n": clock.now()})).scalar_one()
    await notifications.notify(s, employee_id, "signature", "Please sign", f"{title[:200]}: read it and sign on the Sign page.", f"signature:{rid}")
    return rid


async def cancel(s: AsyncSession, kind: str, subject_id: int) -> None:
    """The thing to sign was withdrawn: open requests for it are cancelled (signed ones stay as they are)."""
    await s.execute(text("update hr.signature_requests set status='cancelled', code_hash=null where kind=:k and subject_id=:s and status='pending'"),
                    {"k": kind, "s": subject_id})


_COLS = "id, kind, subject_id, employee_id, title, document_sha256, status, signed_name, signed_at, created_at"


def _out(r) -> dict:
    return {"id": r[0], "kind": r[1], "subject_id": r[2], "title": r[4], "document_sha256": r[5], "status": r[6], "signed_name": r[7],
            "signed_at": r[8].isoformat() if r[8] else None, "created_at": r[9].isoformat()}


async def mine(ctx: HRRequestContext) -> list[dict]:
    rbac.authorize(ctx, "signature.self")
    async with db.session() as s:
        rows = (await s.execute(text(f"select {_COLS} from hr.signature_requests where employee_id=:e and status <> 'cancelled' "
                                     "order by status='signed', created_at desc limit 100"), {"e": ctx.employee_id})).all()
    return [_out(r) for r in rows]


async def _own(s: AsyncSession, ctx: HRRequestContext, rid: int, *, lock: bool = False):
    r = (await s.execute(text(f"select {_COLS}, code_hash, code_expires_at, code_attempts, codes_sent, codes_window_at, code_notification_id "
                              "from hr.signature_requests where id=:i and employee_id=:e" + (" for update" if lock else "")),
                         {"i": rid, "e": ctx.employee_id})).first()
    if r is None:
        raise NotFound("No signature request with that id for you")
    return r


async def file(ctx: HRRequestContext, rid: int) -> tuple[bytes, str]:
    """The exact file to read before signing (the caller's own request)."""
    rbac.authorize(ctx, "signature.self")
    async with db.session() as s:
        r = await _own(s, ctx, rid)
        data = await _SUBJECTS[r[1]].file(s, r[2])
    return data, r[4]


async def send_code(ctx: HRRequestContext, rid: int) -> dict:
    rbac.authorize(ctx, "signature.self")
    now = clock.now()
    async with db.session() as s, s.begin():
        r = await _own(s, ctx, rid, lock=True)
        if r[6] != "pending":
            raise Conflict(f"This request is already {r[6]}.")
        sent, window = (r[13], r[14]) if r[14] and now - r[14] < timedelta(hours=1) else (0, now)
        if sent >= CODES_PER_HOUR:
            raise Conflict(f"At most {CODES_PER_HOUR} codes an hour; try again later.")
        code = f"{secrets.randbelow(10**6):06d}"
        if r[15]:  # the earlier code no longer works: do not leave it readable
            await s.execute(text("update hr.notifications set body='Signing code replaced.' where id=:i and employee_id=:e"), {"i": r[15], "e": ctx.employee_id})
        nid = (await s.execute(text("insert into hr.notifications (employee_id, kind, title, body, ref, created_at) values (:e,'signature',:t,:b,:r,:n) returning id"),
                               {"e": ctx.employee_id, "t": "Your signing code", "b": f"Code {code} to sign \"{r[4][:120]}\". It works for {CODE_MINUTES} minutes. Never share it.",
                                "r": f"signature:{rid}", "n": now})).scalar_one()
        await s.execute(text("update hr.signature_requests set code_hash=:h, code_expires_at=:x, code_attempts=0, codes_sent=:c, codes_window_at=:w, code_notification_id=:nid "
                             "where id=:i"), {"h": _mac(rid, code), "x": now + timedelta(minutes=CODE_MINUTES), "c": sent + 1, "w": window, "nid": nid, "i": rid})
    return {"id": rid, "sent": True, "expires_in_minutes": CODE_MINUTES}


async def sign(ctx: HRRequestContext, rid: int, full_name: str, code: str, client: str | None = None) -> dict:
    rbac.authorize(ctx, "signature.self")
    now = clock.now()
    async with db.session() as s, s.begin():
        r = await _own(s, ctx, rid, lock=True)
        if r[6] != "pending":
            raise Conflict(f"This request is already {r[6]}.")
        if not r[10] or r[11] is None or r[11] < now:
            raise Invalid("Ask for a signing code first (or a new one: it has expired).")
        wrong = not hmac.compare_digest(r[10], _mac(rid, (code or "").strip()))
        if wrong:  # the failed try is saved (this transaction commits), then the call fails below
            tries = r[12] + 1
            await s.execute(text("update hr.signature_requests set code_attempts=:a" + (", code_hash=null" if tries >= MAX_ATTEMPTS else "") + " where id=:i"),
                            {"a": tries, "i": rid})
    if wrong:
        raise Invalid("That code is not right; ask for a new one." if tries >= MAX_ATTEMPTS else "That code is not right.")
    async with db.session() as s, s.begin():
        r = await _own(s, ctx, rid, lock=True)  # again under lock: nothing changed between the code check and signing
        if r[6] != "pending" or not r[10] or not hmac.compare_digest(r[10], _mac(rid, (code or "").strip())):
            raise Conflict("The request changed meanwhile; try again.")
        legal = (await s.execute(text("select full_name from hr.employees where id=:e"), {"e": ctx.employee_id})).scalar()
        if _norm(full_name) != _norm(legal):
            raise Invalid("Type your full name exactly as it is on your record.")
        data = await _SUBJECTS[r[1]].file(s, r[2])
        if sha256(data) != r[5]:
            raise Conflict("The document changed since you were asked to sign; ask HR to send it again.")
        await s.execute(text("update hr.signature_requests set status='signed', signed_name=:n, signed_at=:t, signed_user_id=:u, signed_from=:f, code_hash=null "
                             "where id=:i"), {"n": " ".join(full_name.split())[:100], "t": now, "u": int(ctx.user_id), "f": (client or "")[:45] or None, "i": rid})
        if r[15]:
            await s.execute(text("update hr.notifications set body='Signing code used.' where id=:i and employee_id=:e"), {"i": r[15], "e": ctx.employee_id})
        await _SUBJECTS[r[1]].on_signed(s, {"id": rid, "kind": r[1], "subject_id": r[2], "employee_id": r[3], "signed_at": now})
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="signature.sign", target=f"signature:{rid}", status="ok",
                         meta={"kind": r[1], "subject_id": r[2], "sha256": r[5]}))
    return {"id": rid, "status": "signed", "signed_at": now.isoformat(), "document_sha256": r[5]}


async def listing(ctx: HRRequestContext, status: str | None = None, kind: str | None = None, employee_code: str | None = None) -> list[dict]:
    """HR (`signature.verify`): signature requests, newest first, to open a record's evidence. HR executives do not see the HR managers' own,
    nor receipts of a show-cause notice (kind `charge`): those reveal a disciplinary case. Nobody sees their own here (that is /signatures/me)."""
    rbac.authorize(ctx, "signature.verify")
    hide = "" if ctx.role == "hr_manager" else ("and x.kind <> 'charge' and not exists (select 1 from hr.users u where u.employee_id=x.employee_id "
                                                "and u.role='hr_manager') ")
    cols = ", ".join(f"x.{c.strip()}" for c in _COLS.split(","))
    async with db.session() as s, s.begin():
        rows = (await s.execute(text(f"select {cols}, e.code, e.full_name from hr.signature_requests x join hr.employees e on e.id=x.employee_id "
                                     "where (cast(:st as text) is null or x.status=:st) and (cast(:k as text) is null or x.kind=:k) "
                                     "and (cast(:c as text) is null or e.code=upper(:c)) and x.employee_id <> :me " + hide +
                                     "order by x.created_at desc, x.id desc limit 300"),
                                {"st": status, "k": kind, "c": employee_code, "me": ctx.employee_id})).all()
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="signature.list", target="signature_requests", status="ok",
                         meta={"status": status, "kind": kind, "employee_code": employee_code}))
    return [{**_out(r), "employee_code": r[10], "employee_name": r[11]} for r in rows]


async def evidence(ctx: HRRequestContext, rid: int) -> dict:
    """The signing record and whether the file still matches it. The signer, or HR (HR executives not for the HR managers' own)."""
    rbac.authorize(ctx, "signature.self")
    async with db.session() as s:
        r = (await s.execute(text(f"select {_COLS}, signed_user_id, signed_from, exists (select 1 from hr.users u where u.employee_id=x.employee_id and u.role='hr_manager' and u.is_active), "
                                  "(select code from hr.employees where id=x.employee_id) from hr.signature_requests x where id=:i"), {"i": rid})).first()
        if r is None:
            raise NotFound("No signature request with that id")
        own = r[3] == ctx.employee_id
        if not own and not (rbac.can(ctx, "signature.verify") and (ctx.role == "hr_manager" or (not r[12] and r[1] != "charge"))):
            raise NotFound("No signature request with that id")
        intact = sha256(await _SUBJECTS[r[1]].file(s, r[2])) == r[5]
    if not own:
        async with db.session() as s, s.begin():
            s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="signature.verify", target=f"signature:{rid}", status="ok", meta=None))
    return {**_out(r), "employee_code": r[13], "signed_from": r[11] if own or ctx.role == "hr_manager" else None, "file_intact": intact}
