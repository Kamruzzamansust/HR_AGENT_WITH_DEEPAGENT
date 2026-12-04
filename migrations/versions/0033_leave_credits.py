"""leave credits: compensatory days for work on a day off, HR manual credits, and the compensatory leave policy

Revision ID: 0033
Revises: 0032
Create Date: 2026-12-04 22:00:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = '0033'
down_revision: Union[str, Sequence[str], None] = '0032'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('leave_policies', sa.Column('expires_after_days', sa.Integer(), nullable=True), schema='hr')
    op.add_column('leave_policies', sa.Column('min_worked_minutes', sa.Integer(), nullable=True), schema='hr')
    op.create_table(
        'leave_credits',
        sa.Column('employee_id', sa.Integer(), nullable=False),
        sa.Column('leave_type', sa.String(length=20), nullable=False),
        sa.Column('kind', sa.String(length=12), nullable=False),
        sa.Column('days', sa.Integer(), nullable=False),
        sa.Column('year', sa.Integer(), nullable=True),
        sa.Column('work_date', sa.Date(), nullable=True),
        sa.Column('expires_on', sa.Date(), nullable=True),
        sa.Column('reason', sa.String(length=200), nullable=False),
        sa.Column('status', sa.String(length=12), nullable=False),
        sa.Column('requested_by_id', sa.Integer(), nullable=False),
        sa.Column('decided_by_id', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('decided_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('id', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['employee_id'], ['hr.employees.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['requested_by_id'], ['hr.employees.id']),
        sa.ForeignKeyConstraint(['decided_by_id'], ['hr.employees.id']),
        sa.PrimaryKeyConstraint('id'),
        schema='hr',
    )
    op.create_index(op.f('ix_hr_leave_credits_employee_id'), 'leave_credits', ['employee_id'], unique=False, schema='hr')
    op.create_index('uq_leave_credits_worked_day', 'leave_credits', ['employee_id', 'work_date'], unique=True, schema='hr',
                    postgresql_where=sa.text("kind = 'worked_day' and status in ('pending', 'approved')"))
    # demo rules (placeholders for HR/legal): a day lapses 60 days after it was worked and needs 6 hours of work; only where policies exist
    op.execute("insert into hr.leave_policies (leave_type, name, annual_quota, carry_forward_max, paid, requires_document, gender, version, "
               "expires_after_days, min_worked_minutes) select 'compensatory', 'Compensatory Leave', null, 0, true, false, null, '2026.1', 60, 360 "
               "where exists (select 1 from hr.leave_policies) on conflict (leave_type) do nothing")


def downgrade() -> None:
    op.execute("delete from hr.leave_policies where leave_type='compensatory'")
    op.drop_index('uq_leave_credits_worked_day', table_name='leave_credits', schema='hr')
    op.drop_index(op.f('ix_hr_leave_credits_employee_id'), table_name='leave_credits', schema='hr')
    op.drop_table('leave_credits', schema='hr')
    op.drop_column('leave_policies', 'min_worked_minutes', schema='hr')
    op.drop_column('leave_policies', 'expires_after_days', schema='hr')
