"""Run the scheduled checks and read what they found.

`run_monitor` is the only writer. It has no caller identity (Celery Beat or a test calls it) and records a system audit event. The read side authorises every call: HR roles read monitor findings and
compliance findings, the anomaly findings need their own permission, and findings about pay need the payroll permission as well. Reads that name people are audited.
"""
import logging
from datetime import date, datetime

from sqlalchemy import text

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac
from hr_agent.core.errors import Invalid, NotFound
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.audit import service as audit
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.insights import anomalies
from hr_agent.modules.monitoring import compliance, detectors
from hr_agent.modules.monitoring.findings import Finding, apply_effects, reconcile, record
from hr_agent.modules.notifications import service as notifications

log = logging.getLogger(__name__)


def _registry() -> dict:
    """Every check by its monitor name. Compliance and anomaly checks are prefixed, and their new findings are announced once per run to the HR manager instead of one by one."""
    reg = {name: fn for name, fn in detectors.DETECTORS.items()}
    reg.update({f"compliance:{name}": fn for name, fn in compliance.CHECKS.items()})
    reg.update({f"anomaly:{name}": fn for name, fn in anomalies.DETECTORS.items()})
    return reg


REGISTRY = _registry()
SUMMARY_PREFIXES = ("compliance:", "anomaly:")
PERMISSION_FOR_PREFIX = {"compliance:": "compliance.read", "anomaly:": "anomaly.read"}
PAYROLL_ANOMALIES = {f"anomaly:{n}" for n in anomalies.PAYROLL_DETECTORS}


def permission_for(monitor: str) -> str:
    if monitor in PAYROLL_ANOMALIES:
        return "anomaly.payroll"
    for prefix, perm in PERMISSION_FOR_PREFIX.items():
        if monitor.startswith(prefix):
            return perm
    return "monitor.read"


def visible_monitors(ctx: HRRequestContext) -> list[str]:
    perms = rbac.PERMISSIONS.get(ctx.role, set())
    return [m for m in REGISTRY if permission_for(m) in perms]


async def run_monitor(name: str, today: date | None = None) -> dict:
    """Run one check, record its findings, notify once, open tasks, resolve what cleared, and log the run. Safe to run twice: the second run raises nothing new."""
    if name not in REGISTRY:
        raise Invalid(f"Unknown monitor '{name}'")
    today = today or clock.today()
    started = datetime.now()
    try:
        async with db.session() as s, s.begin():
            found: list[Finding] = await REGISTRY[name](s, today)
            fresh = [f for f in found if await record(s, name, f, started)]
            resolved = await reconcile(s, name, {f.key for f in found}, started)
            if name.startswith(SUMMARY_PREFIXES):
                if fresh:
                    top = max(fresh, key=lambda f: ("info", "warning", "critical").index(f.severity))
                    await notifications.notify_many(s, await detectors.hr_ids(s, ("hr_manager",)), "monitor", top.notice_title or name, f"{len(fresh)} new finding(s) from '{name}'. Open the findings list for details.", name)
            else:
                for f in fresh:
                    await apply_effects(s, name, f)
            await s.execute(text("insert into hr.monitor_runs (monitor, started_at, finished_at, status, found, new, resolved) values (:m,:a,:b,'ok',:f,:n,:r)"),
                            {"m": name, "a": started, "b": datetime.now(), "f": len(found), "n": len(fresh), "r": resolved})
            s.add(AuditEvent(actor_id=None, role="system", action="monitor.run", target=name, status="ok", meta={"found": len(found), "new": len(fresh), "resolved": resolved}))
    except Exception as exc:
        log.exception("monitor %s failed", name)
        async with db.session() as s, s.begin():
            await s.execute(text("insert into hr.monitor_runs (monitor, started_at, finished_at, status, found, new, resolved, error) values (:m,:a,:b,'failed',0,0,0,:e)"),
                            {"m": name, "a": started, "b": datetime.now(), "e": type(exc).__name__})
        raise
    return {"monitor": name, "found": len(found), "new": len(fresh), "resolved": resolved}


async def expire_approvals() -> int:
    """Scheduled job: close approvals past their expiry (the approval engine records and notifies)."""
    return await approvals.expire_overdue()


# ---- read side -----------------------------------------------------------------------------------------------------------------------------
def _row(r) -> dict:
    return {"id": r[0], "monitor": r[1], "employee_code": r[2], "ref": r[3], "severity": r[4], "detail": r[5], "data": r[6], "rules_version": r[7], "status": r[8],
            "first_seen": r[9], "last_seen": r[10], "acknowledged": r[11] is not None, "note": r[12]}


_COLS = ("f.id, f.monitor, e.code, f.ref, f.severity, f.detail, f.data, f.rules_version, f.status, f.first_seen, f.last_seen, f.acknowledged_at, f.note "
         "from hr.monitor_findings f left join hr.employees e on e.id=f.employee_id")


async def list_findings(ctx: HRRequestContext, *, monitor: str | None = None, status: str = "open", employee_code: str | None = None, limit: int = 100) -> list[dict]:
    """Open (or acknowledged, resolved) findings for the monitors this role may see. Reads that can name people are audited."""
    allowed = visible_monitors(ctx)
    if not allowed:
        raise rbac.Forbidden(f"role '{ctx.role}' may not read monitor findings")
    if monitor is not None:
        if monitor not in REGISTRY:
            raise Invalid(f"Unknown monitor '{monitor}'")
        if monitor not in allowed:
            raise rbac.Forbidden(f"role '{ctx.role}' may not read '{monitor}' findings")
        allowed = [monitor]
    if status not in ("open", "acknowledged", "resolved", "all"):
        raise Invalid("status must be open, acknowledged, resolved or all")
    where, p = ["f.monitor = any(:m)"], {"m": allowed, "n": max(1, min(limit, 200))}
    if status != "all":
        where.append("f.status = :s")
        p["s"] = status
    if employee_code:
        where.append("e.code = :c")
        p["c"] = employee_code.upper()
    async with db.session() as s:
        rows = (await s.execute(text(f"select {_COLS} where {' and '.join(where)} order by case f.severity when 'critical' then 0 when 'warning' then 1 else 2 end, f.first_seen desc, f.id limit :n"), p)).all()
    await audit.record(ctx, "monitor.read", target=monitor or "all", meta={"count": len(rows), "status": status})
    return [_row(r) for r in rows]


async def overview(ctx: HRRequestContext) -> list[dict]:
    """Per monitor: how many findings are open, and when it last ran and with what result."""
    allowed = visible_monitors(ctx)
    if not allowed:
        raise rbac.Forbidden(f"role '{ctx.role}' may not read monitor findings")
    async with db.session() as s:
        counts = dict((await s.execute(text("select monitor, count(*) from hr.monitor_findings where status='open' and monitor = any(:m) group by 1"), {"m": allowed})).all())
        last = {r[0]: r for r in (await s.execute(text(
            "select distinct on (monitor) monitor, finished_at, status, found, new from hr.monitor_runs where monitor = any(:m) order by monitor, id desc"), {"m": allowed})).all()}
    return [{"monitor": m, "open_findings": counts.get(m, 0), "last_run": last[m][1] if m in last else None, "last_status": last[m][2] if m in last else "never run",
             "last_found": last[m][3] if m in last else None} for m in allowed]


async def acknowledge(ctx: HRRequestContext, finding_id: int, note: str | None = None) -> dict:
    """A person takes ownership of a finding. It stays open until the condition clears; nothing is decided about anyone."""
    async with db.session() as s, s.begin():
        row = (await s.execute(text("select monitor, status from hr.monitor_findings where id=:i for update"), {"i": finding_id})).first()
        if not row or row[0] not in visible_monitors(ctx):
            raise NotFound("Finding not found")  # a role that may not see it gets the same answer as a missing id
        if row[1] == "resolved":
            raise Invalid("This finding is already resolved")
        await s.execute(text("update hr.monitor_findings set status='acknowledged', acknowledged_by_id=:u, acknowledged_at=:n, note=:t where id=:i"),
                        {"u": ctx.employee_id, "n": datetime.now(), "t": (note or "")[:200] or None, "i": finding_id})
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="monitor.acknowledge", target=f"finding:{finding_id}", status="ok", meta={"monitor": row[0]}))
    return {"id": finding_id, "status": "acknowledged"}


async def run_now(ctx: HRRequestContext, name: str) -> dict:
    """The HR manager can run a check on demand (the same code the schedule runs)."""
    rbac.authorize(ctx, "monitor.run")
    if name not in REGISTRY or name not in visible_monitors(ctx):
        raise NotFound("Monitor not found")
    result = await run_monitor(name)
    await audit.record(ctx, "monitor.run_now", target=name, meta=result)
    return result
