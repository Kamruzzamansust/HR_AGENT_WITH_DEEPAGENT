"""Finding bookkeeping shared by every scheduled check: record once, tell people once, resolve when the condition clears."""
import json
from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.core import clock
from hr_agent.modules.notifications import service as notifications


@dataclass
class Finding:
    key: str  # unique per monitor and condition; usually includes the person and the period, so a new month is a new finding
    detail: str  # short, closed vocabulary, no free text about a person
    severity: str = "warning"  # info | warning | critical
    employee_id: int | None = None
    ref: str | None = None
    data: dict = field(default_factory=dict)  # numbers and dates only
    rules_version: str | None = None
    notify: list[int] = field(default_factory=list)  # employee ids to tell when the finding is first raised
    notice_title: str = ""
    notice_body: str = ""
    task: dict | None = None  # {"title", "owner", "due"} -> an HR task when first raised


async def record(s: AsyncSession, monitor: str, f: Finding, now: datetime) -> bool:
    """Insert the finding, or refresh `last_seen` of the one already open. Returns True only when it is raised for the first time (or comes back after being resolved)."""
    row = (await s.execute(text(
        "insert into hr.monitor_findings (monitor, dedupe_key, employee_id, ref, severity, detail, data, rules_version, status, first_seen, last_seen) "
        "values (:m,:k,:e,:r,:sv,:d,cast(:data as json),:v,'open',:n,:n) "
        "on conflict (monitor, dedupe_key) do update set last_seen=:n, data=cast(:data as json), "
        "status=case when hr.monitor_findings.status='resolved' then 'open' else hr.monitor_findings.status end, "
        "resolved_at=case when hr.monitor_findings.status='resolved' then null else hr.monitor_findings.resolved_at end, "
        "first_seen=case when hr.monitor_findings.status='resolved' then :n else hr.monitor_findings.first_seen end "
        "returning (xmax = 0) or (first_seen = :n)"),
        {"m": monitor, "k": f.key, "e": f.employee_id, "r": f.ref, "sv": f.severity, "d": f.detail[:200], "data": json.dumps(f.data, default=str), "v": f.rules_version, "n": now})).scalar()
    return bool(row)


async def reconcile(s: AsyncSession, monitor: str, seen_keys: set[str], now: datetime) -> int:
    """Resolve every open or acknowledged finding of this monitor that was not reported in this run."""
    res = await s.execute(text("update hr.monitor_findings set status='resolved', resolved_at=:n where monitor=:m and status<>'resolved' and not (dedupe_key = any(:k))"),
                          {"n": now, "m": monitor, "k": list(seen_keys)})
    return res.rowcount


async def apply_effects(s: AsyncSession, monitor: str, f: Finding) -> None:
    """Notify the people and open the HR task that go with a newly raised finding."""
    if f.notify and f.notice_title:
        await notifications.notify_many(s, f.notify, "monitor", f.notice_title, f.notice_body or f.detail, f.ref)
    if f.task:
        await s.execute(text("insert into hr.hr_tasks (workflow, workflow_id, title, owner_department, related_employee_id, due_date, status) values (:w, null, :t, :o, :e, :d, 'open')"),
                        {"w": f"monitor:{monitor}", "t": f.task["title"][:120], "o": f.task.get("owner", "HR"), "e": f.employee_id, "d": f.task.get("due") or clock.today()})
