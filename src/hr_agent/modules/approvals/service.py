"""Approval engine (plan §3.3, kind B): someone *else* decides, a deterministic handler executes.

The agent never approves anything. It creates a request; an authorised human decides through the API; the handler for that
request type runs inside the same database transaction as the decision, so a decision and its effect commit together or not at all.
"""
import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Awaitable, Callable

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac
from hr_agent.core.errors import Conflict, DomainError, Expired, NotAllowed, NotFound
from hr_agent.modules.approvals.models import ApprovalRequest
from hr_agent.modules.audit import service as audit
from hr_agent.modules.audit.models import AuditEvent

DEFAULT_TTL_DAYS = 14


@dataclass(frozen=True)
class Handler:
    on_approved: Callable[[AsyncSession, ApprovalRequest, int], Awaitable[None]]  # (session, request, approver employee id)
    on_closed: Callable[[AsyncSession, ApprovalRequest, str], Awaitable[None]]  # rejected | expired | cancelled
    describe: Callable[[AsyncSession, ApprovalRequest], Awaitable[dict]]  # what the approver needs to see


HANDLERS: dict[str, Handler] = {}


def register(type_: str, handler: Handler) -> None:
    HANDLERS[type_] = handler


def payload_hash(payload: dict) -> str:
    # same canonical form as the seed data, so seeded requests verify too
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def now() -> datetime:
    return clock.now()


async def create(s: AsyncSession, *, type_: str, payload: dict, requested_by_id: int, required_role: str,
                 approver_id: int | None, ttl_days: int = DEFAULT_TTL_DAYS) -> ApprovalRequest:
    """Add a pending request in the caller's transaction. Fails closed for unknown request types."""
    if type_ not in HANDLERS:
        raise DomainError(f"no handler registered for '{type_}'")
    req = ApprovalRequest(type=type_, payload=payload, payload_hash=payload_hash(payload), requested_by_id=requested_by_id,
                          required_role=required_role, approver_id=approver_id, status="pending", created_at=now(),
                          expires_at=now() + timedelta(days=ttl_days))
    s.add(req)
    await s.flush()
    return req


async def deciding_manager(s: AsyncSession, manager_id: int | None) -> int | None:
    """`manager_id` if that person has an active login that can decide approvals; otherwise None (the role's holders decide instead)."""
    if manager_id is None:
        return None
    role = (await s.execute(text("select role from hr.users where employee_id=:m and is_active"), {"m": manager_id})).scalar()
    return manager_id if "approval.decide" in rbac.PERMISSIONS.get(role or "", set()) else None


def is_eligible(ctx: HRRequestContext, req: ApprovalRequest) -> bool:
    """A named approver (e.g. the reporting manager) is the only one who may decide; otherwise anyone holding the required role."""
    if req.approver_id is not None:
        return ctx.employee_id == req.approver_id
    return ctx.role == req.required_role


async def close(s: AsyncSession, req: ApprovalRequest, status: str, *, reason: str | None = None) -> None:
    """Move a pending request to rejected / expired / cancelled and run its handler's cleanup (caller holds the row lock)."""
    req.status, req.decided_at, req.reason = status, now(), reason
    await HANDLERS[req.type].on_closed(s, req, status)


async def _decide(ctx: HRRequestContext, approval_id: int, decision: str, reason: str | None) -> str:
    async with db.session() as s, s.begin():
        req = (await s.execute(select(ApprovalRequest).where(ApprovalRequest.id == approval_id).with_for_update())).scalar_one_or_none()
        if not req or not (is_eligible(ctx, req) or req.requested_by_id == ctx.employee_id):
            raise NotFound("Approval request not found")
        if req.requested_by_id == ctx.employee_id:
            raise NotAllowed("You cannot decide your own request")  # four-eyes
        if req.status != "pending":
            raise Conflict(f"Request is already {req.status}")
        meta = {"type": req.type, "decision": decision}
        if req.expires_at and req.expires_at <= now():
            await close(s, req, "expired")
            s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="approval.expired", target=f"approval:{req.id}", status="ok", meta=meta))
            return "expired"
        if payload_hash(req.payload) != req.payload_hash:
            s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="approval.decide", target=f"approval:{req.id}", status="blocked",
                             meta={**meta, "reason": "payload_hash_mismatch"}))
            return "tampered"  # leave pending for investigation; nothing executes
        if decision == "approve":
            await HANDLERS[req.type].on_approved(s, req, ctx.employee_id)
            req.status, req.approver_id, req.decided_at, req.reason = "approved", ctx.employee_id, now(), (reason or None)
        else:
            await close(s, req, "rejected", reason=reason)
            req.approver_id = ctx.employee_id
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action=f"approval.{decision}", target=f"approval:{req.id}", status="ok", meta=meta))
        return req.status


async def decide(ctx: HRRequestContext, approval_id: int, decision: str, reason: str | None = None) -> str:
    """Approve or reject. Returns the final status; raises DomainError subclasses for everything else."""
    if decision not in ("approve", "reject"):
        raise DomainError("decision must be 'approve' or 'reject'")
    rbac.authorize(ctx, "approval.decide")
    reason = (reason or "").strip()[:200] or None
    try:
        status = await _decide(ctx, approval_id, decision, reason)
    except DomainError as exc:
        await audit.record(ctx, "approval.decide", target=f"approval:{approval_id}", status="denied", meta={"reason": type(exc).__name__})
        raise
    if status == "expired":
        raise Expired("Request has expired")
    if status == "tampered":
        raise Conflict("Request failed its integrity check and was not executed")
    return status


AGENT_HIDDEN = {"candidate_name", "email_draft", "offer_terms", "claim_details", "loan_terms", "enrolment_details", "letter_details"}  # shown to the human approver, never to the assistant/LLM provider (offer_terms: pay; claim_details: what was bought, for whom: may be health data; loan_terms: pay; enrolment_details: life events, family)

AGENT_HIDDEN_TYPES = {"disciplinary_demotion"}  # the assistant never sees disciplinary matters, not even that one is waiting (a dismissal's case is only in the hidden "details")


async def list_pending(ctx: HRRequestContext, *, for_agent: bool = False) -> list[dict]:
    """Pending, unexpired requests this caller may decide. `for_agent` removes candidate personal data."""
    rbac.authorize(ctx, "approval.list")
    async with db.session() as s:
        rows = (await s.execute(select(ApprovalRequest).where(ApprovalRequest.status == "pending", ApprovalRequest.expires_at > now())
                                .order_by(ApprovalRequest.created_at))).scalars().all()
        out = []
        for r in rows:
            if is_eligible(ctx, r) and r.requested_by_id != ctx.employee_id and not (for_agent and r.type in AGENT_HIDDEN_TYPES):
                view = await HANDLERS[r.type].describe(s, r)
                out.append({"id": r.id, "type": r.type, "required_role": r.required_role, "created_at": r.created_at.isoformat(),
                            "expires_at": r.expires_at.isoformat() if r.expires_at else None,
                            **({k: v for k, v in view.items() if k not in AGENT_HIDDEN} if for_agent else view)})
    return out


async def count_mine_pending(ctx: HRRequestContext) -> int:
    """How many of the caller's own requests are still waiting for a decision."""
    rbac.authorize(ctx, "approval.read_self")
    async with db.session() as s:
        return (await s.execute(select(func.count()).select_from(ApprovalRequest).where(
            ApprovalRequest.requested_by_id == ctx.employee_id, ApprovalRequest.status == "pending", ApprovalRequest.expires_at > now()))).scalar_one()


async def count_pending(ctx: HRRequestContext) -> int:
    """Same requests as `list_pending`, counted in one query (no per-request detail). The eligibility rule mirrors `is_eligible`."""
    rbac.authorize(ctx, "approval.list")
    eligible = (ApprovalRequest.approver_id == ctx.employee_id) | (ApprovalRequest.approver_id.is_(None) & (ApprovalRequest.required_role == ctx.role))
    async with db.session() as s:
        return (await s.execute(select(func.count()).select_from(ApprovalRequest).where(
            ApprovalRequest.status == "pending", ApprovalRequest.expires_at > now(), ApprovalRequest.requested_by_id != ctx.employee_id, eligible))).scalar_one()


async def list_mine(ctx: HRRequestContext, limit: int = 30) -> list[dict]:
    """The caller's own requests and their status. No payload: some proposals carry figures the proposer must not see (for example a promotion's new pay)."""
    rbac.authorize(ctx, "approval.read_self")
    async with db.session() as s:
        rows = (await s.execute(select(ApprovalRequest).where(ApprovalRequest.requested_by_id == ctx.employee_id)
                                .order_by(ApprovalRequest.created_at.desc(), ApprovalRequest.id.desc()).limit(max(1, min(limit, 100))))).scalars().all()
    return [{"id": r.id, "type": r.type, "status": "expired" if r.status == "pending" and r.expires_at and r.expires_at <= now() else r.status,
             "created_at": r.created_at.isoformat(), "decided_at": r.decided_at.isoformat() if r.decided_at else None} for r in rows]


async def get(ctx: HRRequestContext, approval_id: int) -> dict:
    """Detail for an eligible approver or the requester. Anyone else gets NotFound."""
    async with db.session() as s:
        r = await s.get(ApprovalRequest, approval_id)
        if not r or not (is_eligible(ctx, r) or r.requested_by_id == ctx.employee_id):
            raise NotFound("Approval request not found")
        return {"id": r.id, "type": r.type, "status": r.status, "required_role": r.required_role, "created_at": r.created_at.isoformat(),
                "expires_at": r.expires_at.isoformat() if r.expires_at else None, **await HANDLERS[r.type].describe(s, r)}


async def expire_overdue() -> int:
    """Close every pending request past its expiry (for a scheduled job). Returns how many were closed."""
    n = 0
    async with db.session() as s, s.begin():
        rows = (await s.execute(select(ApprovalRequest).where(ApprovalRequest.status == "pending", ApprovalRequest.expires_at <= now())
                                .with_for_update(skip_locked=True))).scalars().all()
        for r in rows:
            await close(s, r, "expired")
            s.add(AuditEvent(actor_id=None, role="system", action="approval.expired", target=f"approval:{r.id}", status="ok", meta={"type": r.type}))
            n += 1
    return n
