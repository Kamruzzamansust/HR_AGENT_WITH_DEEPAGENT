"""half days: leave days and unpaid days in halves (double precision), half-day leave requests

Revision ID: 0034
Revises: 0033
Create Date: 2026-12-04 23:30:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = '0034'
down_revision: Union[str, Sequence[str], None] = '0033'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

COLUMNS = [("leave_balances", "entitled"), ("leave_balances", "used"), ("leave_balances", "pending"), ("leave_balances", "carried_forward"),
           ("leave_requests", "days"), ("payroll_records", "days_unpaid")]
VIEW = "analytics.v_leave_utilisation"  # reads leave_balances: dropped while the types change, then made again with its grants
SUMS = ("sum(b.entitled)", "sum(b.used)", "sum(b.pending)")  # numeric in the view, as before (round(double, int) does not exist)


def _retype(type_: str) -> None:
    c = op.get_bind()
    body = c.execute(sa.text(f"select pg_get_viewdef('{VIEW}'::regclass, true)")).scalar()
    grants = c.execute(sa.text("select grantee, privilege_type from information_schema.role_table_grants where table_schema='analytics' "
                               "and table_name='v_leave_utilisation' and grantee <> current_user")).all()
    op.execute(f"drop view {VIEW}")
    for table, col in COLUMNS:
        using = f" using round({col})::integer" if type_ == "integer" else ""
        op.execute(f"alter table hr.{table} alter column {col} type {type_}{using}")
    for x in SUMS:
        body = body.replace(f"{x}::numeric", x)
        if type_ != "integer":
            body = body.replace(x, f"{x}::numeric")
    op.execute(f"create view {VIEW} as {body}")
    for grantee, priv in grants:
        op.execute(f'grant {priv} on {VIEW} to "{grantee}"')


def upgrade() -> None:
    _retype("double precision")
    op.add_column('leave_requests', sa.Column('half_day', sa.Boolean(), server_default=sa.false(), nullable=False), schema='hr')


def downgrade() -> None:
    op.drop_column('leave_requests', 'half_day', schema='hr')
    _retype("integer")
