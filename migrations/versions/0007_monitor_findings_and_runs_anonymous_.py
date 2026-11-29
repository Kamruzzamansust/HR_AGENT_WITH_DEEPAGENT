"""monitor findings and runs, anonymous feedback

Findings and run logs for the scheduled monitors; voluntary feedback rows that carry no employee id, plus a receipts table (one per person per month) that is not linked to a row.

Revision ID: 0007
Revises: 0006
Create Date: 2026-11-28 14:43:05.173912

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0007'
down_revision: Union[str, Sequence[str], None] = '0006'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""

    op.create_table('monitor_runs',
    sa.Column('monitor', sa.String(length=40), nullable=False),
    sa.Column('started_at', sa.DateTime(), nullable=False),
    sa.Column('finished_at', sa.DateTime(), nullable=True),
    sa.Column('status', sa.String(length=10), nullable=False),
    sa.Column('found', sa.Integer(), nullable=False),
    sa.Column('new', sa.Integer(), nullable=False),
    sa.Column('resolved', sa.Integer(), nullable=False),
    sa.Column('error', sa.String(length=200), nullable=True),
    sa.Column('id', sa.Integer(), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    schema='hr'
    )
    op.create_index(op.f('ix_hr_monitor_runs_monitor'), 'monitor_runs', ['monitor'], unique=False, schema='hr')
    op.create_table('feedback',
    sa.Column('month', sa.Date(), nullable=False),
    sa.Column('department_id', sa.Integer(), nullable=True),
    sa.Column('topic', sa.String(length=20), nullable=False),
    sa.Column('rating', sa.Integer(), nullable=False),
    sa.Column('sentiment', sa.Integer(), nullable=True),
    sa.Column('comment', sa.String(length=500), nullable=True),
    sa.Column('id', sa.Integer(), nullable=False),
    sa.CheckConstraint('rating between 1 and 5', name='ck_feedback_rating'),
    sa.ForeignKeyConstraint(['department_id'], ['hr.departments.id'], ),
    sa.PrimaryKeyConstraint('id'),
    schema='hr'
    )
    op.create_index(op.f('ix_hr_feedback_month'), 'feedback', ['month'], unique=False, schema='hr')
    op.create_table('feedback_receipts',
    sa.Column('employee_id', sa.Integer(), nullable=False),
    sa.Column('month', sa.Date(), nullable=False),
    sa.Column('id', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['employee_id'], ['hr.employees.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('employee_id', 'month', name='uq_feedback_receipt'),
    schema='hr'
    )
    op.create_table('monitor_findings',
    sa.Column('monitor', sa.String(length=40), nullable=False),
    sa.Column('dedupe_key', sa.String(length=120), nullable=False),
    sa.Column('employee_id', sa.Integer(), nullable=True),
    sa.Column('ref', sa.String(length=40), nullable=True),
    sa.Column('severity', sa.String(length=10), nullable=False),
    sa.Column('detail', sa.String(length=200), nullable=False),
    sa.Column('data', sa.JSON(), nullable=True),
    sa.Column('rules_version', sa.String(length=40), nullable=True),
    sa.Column('status', sa.String(length=14), nullable=False),
    sa.Column('first_seen', sa.DateTime(), nullable=False),
    sa.Column('last_seen', sa.DateTime(), nullable=False),
    sa.Column('resolved_at', sa.DateTime(), nullable=True),
    sa.Column('acknowledged_by_id', sa.Integer(), nullable=True),
    sa.Column('acknowledged_at', sa.DateTime(), nullable=True),
    sa.Column('note', sa.String(length=200), nullable=True),
    sa.Column('id', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['acknowledged_by_id'], ['hr.employees.id'], ),
    sa.ForeignKeyConstraint(['employee_id'], ['hr.employees.id'], ),
    sa.PrimaryKeyConstraint('id'),
    schema='hr'
    )
    op.create_index('uq_monitor_finding_key', 'monitor_findings', ['monitor', 'dedupe_key'], unique=True, schema='hr')



def downgrade() -> None:
    """Downgrade schema."""

    op.drop_index('uq_monitor_finding_key', table_name='monitor_findings', schema='hr')
    op.drop_table('monitor_findings', schema='hr')
    op.drop_table('feedback_receipts', schema='hr')
    op.drop_index(op.f('ix_hr_feedback_month'), table_name='feedback', schema='hr')
    op.drop_table('feedback', schema='hr')
    op.drop_index(op.f('ix_hr_monitor_runs_monitor'), table_name='monitor_runs', schema='hr')
    op.drop_table('monitor_runs', schema='hr')

