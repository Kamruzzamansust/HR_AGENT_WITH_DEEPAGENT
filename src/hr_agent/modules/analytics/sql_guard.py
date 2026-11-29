"""SQL guard for the analytics assistant (plan §5.3). Fail closed: anything not clearly a harmless read of an allowed view is refused.

Layers, outermost first: this guard (parse, allowlist, forced LIMIT) -> the database role `hr_analytics_ro` (SELECT on the analytics views only)
-> a read-only transaction -> a statement timeout. The guard executes the SQL it re-rendered itself, never the caller's original text.
"""
import re

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

from hr_agent.core.errors import Invalid

MAX_ROWS = 500
MAX_SQL_CHARS = 4000
DIALECT = "postgres"

# Never allowed anywhere in the statement, including inside a CTE or subquery.
_FORBIDDEN = tuple(getattr(exp, n) for n in (
    "Insert", "Update", "Delete", "Merge", "Create", "Drop", "Alter", "Command", "Copy", "Into", "Lock", "Set", "Use", "Transaction", "Commit", "Rollback",
    "Grant", "Pragma", "Analyze", "Describe", "TruncateTable", "Kill", "Parameter", "Placeholder", "Pseudocolumn", "Fetch") if hasattr(exp, n))
_UNION = tuple(getattr(exp, n) for n in ("Union", "Intersect", "Except") if hasattr(exp, n))

# Functions sqlglot does not model (they parse as Anonymous) that are safe to call. Anything else anonymous (pg_sleep, pg_read_file, lo_import,
# current_setting, set_config, dblink...) is refused.
SAFE_ANONYMOUS = frozenset({"abs", "ceil", "ceiling", "floor", "trunc", "lower", "upper", "initcap", "length", "replace", "split_part", "left", "right", "concat",
                            "date_part", "age", "make_date", "to_date", "to_number", "greatest", "least", "nullif", "percentile_cont", "stddev", "variance", "mode"})
_BAD_NAME = re.compile(r"^(pg_|lo_|dblink|set_config|current_setting|nextval|setval|txid|query_to_|xpath|copy|file_|inet_)", re.I)


class GuardRejected(Invalid):
    """The query is not allowed. The message says why, so an analyst or the assistant can fix it."""


def _table_name(t: exp.Table) -> tuple[str, str, str]:
    return (t.catalog or "").lower(), (t.db or "").lower(), (t.name or "").lower()


def validate(sql: str, allowed: set[str]) -> tuple[str, list[str]]:
    """Return (sql_to_execute, views_used). Raises GuardRejected."""
    if not sql or not sql.strip():
        raise GuardRejected("Empty query.")
    if len(sql) > MAX_SQL_CHARS:
        raise GuardRejected(f"Query is longer than {MAX_SQL_CHARS} characters.")
    try:
        statements = [s for s in sqlglot.parse(sql, read=DIALECT) if s is not None]
    except SqlglotError as exc:
        raise GuardRejected(f"Could not parse the query: {str(exc).splitlines()[0][:150]}")
    if len(statements) != 1:
        raise GuardRejected("Send exactly one SELECT statement.")
    tree = statements[0]
    if not isinstance(tree, (exp.Select, *_UNION)):
        raise GuardRejected("Only SELECT queries are allowed.")
    for node in tree.walk():
        node = node[0] if isinstance(node, tuple) else node
        if isinstance(node, _FORBIDDEN):
            raise GuardRejected(f"Not allowed in an analytics query: {type(node).__name__.upper()}.")
        if isinstance(node, exp.Select) and node.args.get("locks"):
            raise GuardRejected("Row locking (FOR UPDATE / FOR SHARE) is not allowed.")

    cte_names = {c.alias_or_name.lower() for c in tree.find_all(exp.CTE)}
    used: list[str] = []
    for t in tree.find_all(exp.Table):
        if not isinstance(t.this, exp.Identifier):
            raise GuardRejected("Table functions are not allowed; query the analytics views.")
        catalog, schema, name = _table_name(t)
        if catalog:
            raise GuardRejected("Cross-database names are not allowed.")
        if not schema and name in cte_names:
            continue
        if schema not in ("", "analytics"):
            raise GuardRejected(f"Schema '{schema}' is not available. Use the analytics views only.")
        if name not in allowed:
            raise GuardRejected(f"'{name}' is not an analytics view you may query. Allowed: {', '.join(sorted(allowed))}.")
        used.append(name)
    if not used:
        raise GuardRejected("Query a view from the analytics catalog (list_analytics_views).")

    for f in tree.find_all(exp.Func):
        if isinstance(f, exp.Anonymous):
            fname = f.name.lower()
            if _BAD_NAME.match(fname) or fname not in SAFE_ANONYMOUS:
                raise GuardRejected(f"Function '{f.name}' is not allowed.")
        elif _BAD_NAME.match(f.sql(dialect=DIALECT).split("(")[0].strip()):
            raise GuardRejected("That function is not allowed.")

    for node in tree.walk():  # comments are never executed or passed through
        (node[0] if isinstance(node, tuple) else node).comments = None
    tree = _force_limit(tree)
    return tree.sql(dialect=DIALECT), sorted(set(used))


def _force_limit(tree: exp.Expression) -> exp.Expression:
    """Cap rows at MAX_ROWS + 1 (the extra row lets the service report truncation). A smaller caller limit is kept."""
    lim = tree.args.get("limit")
    if lim is not None:
        e = lim.expression
        if not (isinstance(e, exp.Literal) and e.is_int):
            raise GuardRejected("LIMIT must be a plain number.")
        if int(e.name) <= MAX_ROWS + 1:
            return tree
    return tree.limit(MAX_ROWS + 1, copy=True)
