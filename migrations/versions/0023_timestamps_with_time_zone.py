"""timestamps with time zone

Every timestamp in the application schemas becomes `timestamptz`. Existing values were written in company time (Asia/Dhaka, also the
database time zone), so they are read as Dhaka time: the instant each one names does not change. Views that use a converted column are
dropped and recreated with their grants. LangGraph's own tables (schema public) are left as they are.

Take a database backup first (pg_dump -Fc). Downgrade converts back to Dhaka wall-clock time.

Revision ID: 0023
Revises: 0022
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = '0023'
down_revision: Union[str, Sequence[str], None] = '0022'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SCHEMAS = ("hr", "approval", "audit", "app", "rag")
TZ = "Asia/Dhaka"


def _columns(conn, data_type: str) -> list[tuple[str, str, str]]:
    return conn.execute(sa.text(
        "select c.table_schema, c.table_name, c.column_name from information_schema.columns c join information_schema.tables t "
        "on t.table_schema=c.table_schema and t.table_name=c.table_name where c.data_type=:dt and t.table_type='BASE TABLE' and c.table_schema = any(:s) "
        "order by 1, 2, 3"), {"dt": data_type, "s": list(SCHEMAS)}).all()


def _dependent_views(conn, data_type: str) -> list[dict]:
    """Views that read a column of `data_type` in our schemas, with what is needed to recreate them."""
    names = conn.execute(sa.text(
        "select distinct vn.nspname, v.relname from pg_depend d join pg_rewrite r on r.oid=d.objid join pg_class v on v.oid=r.ev_class "
        "join pg_namespace vn on vn.oid=v.relnamespace join pg_attribute a on a.attrelid=d.refobjid and a.attnum=d.refobjsubid "
        "join pg_class t on t.oid=a.attrelid join pg_namespace tn on tn.oid=t.relnamespace "
        "where format_type(a.atttypid, a.atttypmod)=:dt and tn.nspname = any(:s) and v.oid <> t.oid and v.relkind='v'"), {"dt": data_type, "s": list(SCHEMAS)}).all()
    out = []
    for schema, name in names:
        reg = f"{schema}.{name}"
        out.append({"name": reg, "sql": conn.execute(sa.text("select pg_get_viewdef(cast(:v as regclass), true)"), {"v": reg}).scalar(),
                    "comment": conn.execute(sa.text("select obj_description(cast(:v as regclass), 'pg_class')"), {"v": reg}).scalar(),
                    "grants": conn.execute(sa.text("select grantee, privilege_type from information_schema.role_table_grants where table_schema=:s and table_name=:n "
                                                   "and grantee <> current_user"), {"s": schema, "n": name}).all()})
    return out


def _convert(to_type: str, from_type: str) -> None:
    conn = op.get_bind()
    views = _dependent_views(conn, from_type)
    for v in views:
        op.execute(f"DROP VIEW {v['name']}")
    for schema, table, column in _columns(conn, from_type):
        op.execute(f'ALTER TABLE {schema}."{table}" ALTER COLUMN "{column}" TYPE {to_type} USING "{column}" AT TIME ZONE \'{TZ}\'')
    for v in views:
        op.execute(f"CREATE VIEW {v['name']} AS {v['sql']}")
        if v["comment"]:
            op.execute(sa.text(f"COMMENT ON VIEW {v['name']} IS :c").bindparams(c=v["comment"]))
        for grantee, privilege in v["grants"]:
            op.execute(f'GRANT {privilege} ON {v["name"]} TO "{grantee}"')


def upgrade() -> None:
    _convert("timestamptz", "timestamp without time zone")


def downgrade() -> None:
    _convert("timestamp without time zone", "timestamp with time zone")
