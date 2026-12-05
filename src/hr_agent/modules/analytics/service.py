"""Run guarded, read-only analytics queries. Aggregates only: the views contain no individual records."""
import hashlib
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import db, rbac
from hr_agent.core.errors import Invalid
from hr_agent.modules.analytics import catalog, sql_guard
from hr_agent.modules.audit import service as audit

TIMEOUT = "5s"


def _jsonable(v):
    if isinstance(v, Decimal):
        return int(v) if v == v.to_integral_value() else float(v)
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    return v


async def _execute(ctx: HRRequestContext, safe_sql: str) -> tuple[list[str], list[tuple]]:
    """Read-only transaction, 5 s timeout, executed as the no-login role that can only SELECT the analytics views."""
    try:
        async with db.session() as s, s.begin():
            await s.execute(text("SET TRANSACTION READ ONLY"))
            await s.execute(text("SELECT set_config('app.role', :r, true)"), {"r": ctx.role})  # second layer inside the payroll and gender views
            await s.execute(text(f"SET LOCAL statement_timeout = '{TIMEOUT}'"))
            await s.execute(text("SET LOCAL search_path = analytics"))
            await s.execute(text("SET LOCAL ROLE hr_analytics_ro"))
            res = await (await s.connection()).exec_driver_sql(safe_sql)
            return list(res.keys()), [tuple(r) for r in res.fetchall()]
    except DBAPIError as exc:
        msg = str(exc.orig).lower()
        if "statement timeout" in msg or "canceling statement" in msg:
            raise Invalid(f"The query took longer than {TIMEOUT}. Select fewer columns or filter it.") from exc
        if "permission denied" in msg:
            raise Invalid("The database refused that query: it is not allowed to read that.") from exc
        raise Invalid("The database could not run that query. Check the column and view names in list_analytics_views.") from exc


async def run_sql(ctx: HRRequestContext, sql: str, *, audited: bool = True) -> dict:
    """`audited=False` only for fixed queries whose caller writes its own audit row (the dashboards: one row per view, not per chart)."""
    rbac.authorize(ctx, "analytics.query")
    try:
        safe_sql, used = sql_guard.validate(sql, set(catalog.allowed_views(ctx)))
    except sql_guard.GuardRejected as exc:
        await audit.record(ctx, "analytics.query", target=hashlib.sha256(sql.encode()).hexdigest()[:16], status="denied", meta={"reason": str(exc)[:150]})
        raise
    columns, rows = await _execute(ctx, safe_sql)
    truncated = len(rows) > sql_guard.MAX_ROWS
    rows = rows[:sql_guard.MAX_ROWS]
    if audited:
        await audit.record(ctx, "analytics.query", target=",".join(used), meta={"sql": safe_sql[:300], "rows": len(rows)})
    return {"views": used, "columns": columns, "rows": [[_jsonable(v) for v in r] for r in rows], "row_count": len(rows), "truncated": truncated}
