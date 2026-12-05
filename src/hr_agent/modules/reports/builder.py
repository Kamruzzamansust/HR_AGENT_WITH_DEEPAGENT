"""The report builder: a form (view, columns, filters, sort, limit) becomes one SELECT on an analytics view the caller may query.

No free SQL: names are checked against the catalog, values become typed literals (sqlglot builds the statement), and the result still goes
through the SQL guard, the read-only role and the timeout in `analytics/service.run_sql`. The views hold aggregates only.
"""
from datetime import date

from sqlglot import exp

from hr_agent.agents.context import HRRequestContext
from hr_agent.core.errors import Invalid
from hr_agent.modules.analytics import catalog
from hr_agent.modules.analytics import service as analytics
from hr_agent.modules.analytics.sql_guard import DIALECT, MAX_ROWS

OPS = {"eq": exp.EQ, "ne": exp.NEQ, "lt": exp.LT, "le": exp.LTE, "gt": exp.GT, "ge": exp.GTE}
ALL_OPS = (*OPS, "in", "contains", "is_null", "not_null")
MAX_FILTERS, MAX_IN, MAX_TEXT = 10, 50, 100


def _literal(kind: str, value, column: str) -> exp.Expression:
    """One typed value for a column of `kind` (catalog type). Anything else is refused, never quoted through."""
    if kind == "bool":
        if not isinstance(value, bool):
            raise Invalid(f"{column}: give true or false.")
        return exp.Boolean(this=value)
    if kind in ("int", "numeric"):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise Invalid(f"{column}: give a number.")
        return exp.Literal.number(value)
    if not isinstance(value, str) or not value.strip() or len(value) > MAX_TEXT:
        raise Invalid(f"{column}: give a value of 1 to {MAX_TEXT} characters.")
    if kind == "date":
        try:
            date.fromisoformat(value)
        except ValueError:
            raise Invalid(f"{column}: give a date as YYYY-MM-DD.") from None
        return exp.cast(exp.Literal.string(value), "date")
    return exp.Literal.string(value.strip())


def to_sql(ctx: HRRequestContext, spec: dict) -> tuple[str, str]:
    """(sql, title) for a builder spec. Raises Invalid for anything outside the caller's catalog."""
    if not isinstance(spec, dict):
        raise Invalid("The report definition is not valid.")
    views = catalog.allowed_views(ctx)
    view = views.get(spec.get("view") or "")
    if view is None:
        raise Invalid(f"Choose one of the views you may use: {', '.join(sorted(views)) or 'none'}.")
    kinds = {n: t for n, t, _ in view.columns}
    cols = spec.get("columns") or list(kinds)
    if not isinstance(cols, list) or not cols or any(c not in kinds for c in cols) or len(set(cols)) != len(cols):
        raise Invalid(f"Columns must come from {view.name}: {', '.join(kinds)}.")
    q = exp.select(*(exp.column(c) for c in cols)).from_(exp.table_(view.name, db="analytics"))

    filters = spec.get("filters") or []
    if not isinstance(filters, list) or len(filters) > MAX_FILTERS:
        raise Invalid(f"At most {MAX_FILTERS} filters.")
    for f in filters:
        if not isinstance(f, dict) or f.get("column") not in kinds or f.get("op") not in ALL_OPS:
            raise Invalid(f"A filter needs a column of {view.name} and one of: {', '.join(ALL_OPS)}.")
        c, op, v, kind = exp.column(f["column"]), f["op"], f.get("value"), kinds[f["column"]]
        if op == "is_null":
            cond = exp.Is(this=c, expression=exp.Null())
        elif op == "not_null":
            cond = exp.Not(this=exp.Is(this=c, expression=exp.Null()))
        elif op == "in":
            if not isinstance(v, list) or not 1 <= len(v) <= MAX_IN:
                raise Invalid(f"{f['column']}: 'in' takes a list of 1 to {MAX_IN} values.")
            cond = exp.In(this=c, expressions=[_literal(kind, x, f["column"]) for x in v])
        elif op == "contains":
            if kind != "text":
                raise Invalid(f"{f['column']}: 'contains' is for text columns.")
            text_ = _literal(kind, v, f["column"]).name.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")  # a literal match, no wildcards
            cond = exp.ILike(this=c, expression=exp.Literal.string(f"%{text_}%"))
        else:
            cond = OPS[op](this=c, expression=_literal(kind, v, f["column"]))
        q = q.where(cond)

    sort = spec.get("sort") or []
    if not isinstance(sort, list) or len(sort) > 3 or any(not isinstance(o, dict) or o.get("column") not in cols for o in sort):
        raise Invalid("Sort by up to 3 of the chosen columns.")
    for o in sort:
        q = q.order_by(exp.Ordered(this=exp.column(o["column"]), desc=bool(o.get("desc"))))
    limit = spec.get("limit")
    if limit is not None:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= MAX_ROWS:
            raise Invalid(f"Limit is 1 to {MAX_ROWS} rows.")
        q = q.limit(limit)
    return q.sql(dialect=DIALECT), view.description


async def run(ctx: HRRequestContext, spec: dict, *, audited: bool = True) -> dict:
    sql, _ = to_sql(ctx, spec)
    return await analytics.run_sql(ctx, sql, audited=audited)  # the guard, the read-only role and the audit row, as for any analytics query
