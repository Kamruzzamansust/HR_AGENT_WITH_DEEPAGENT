"""home office requests and policy; wallet blind index; payment file content hash

Revision ID: 0035
Revises: 0034
Create Date: 2026-12-05 00:30:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = '0035'
down_revision: Union[str, Sequence[str], None] = '0034'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'home_office_policy',
        sa.Column('enabled', sa.Boolean(), nullable=False),
        sa.Column('max_days_per_month', sa.Integer(), nullable=False),
        sa.Column('set_by_id', sa.Integer(), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('id', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['set_by_id'], ['hr.employees.id']),
        sa.PrimaryKeyConstraint('id'),
        schema='hr',
    )
    op.execute("insert into hr.home_office_policy (id, enabled, max_days_per_month) values (1, false, 4)")  # off until the HR manager turns it on
    op.create_table(
        'home_office_requests',
        sa.Column('employee_id', sa.Integer(), nullable=False),
        sa.Column('start_date', sa.Date(), nullable=False),
        sa.Column('end_date', sa.Date(), nullable=False),
        sa.Column('days', sa.Integer(), nullable=False),
        sa.Column('reason', sa.String(length=200), nullable=False),
        sa.Column('status', sa.String(length=12), nullable=False),
        sa.Column('approver_id', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('decided_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('id', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['employee_id'], ['hr.employees.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['approver_id'], ['hr.employees.id']),
        sa.PrimaryKeyConstraint('id'),
        schema='hr',
    )
    op.create_index(op.f('ix_hr_home_office_requests_employee_id'), 'home_office_requests', ['employee_id'], unique=False, schema='hr')
    op.add_column('payment_details', sa.Column('wallet_index', sa.String(length=64), nullable=True), schema='hr')
    op.create_index(op.f('ix_hr_payment_details_wallet_index'), 'payment_details', ['wallet_index'], unique=False, schema='hr')
    op.add_column('payment_files', sa.Column('content_hash', sa.String(length=64), nullable=True), schema='hr')
    # existing wallets get their index from the app's key (keyed HMAC, see core/crypto.py); none without a key or a wallet
    from hr_agent.core import crypto
    c = op.get_bind()
    for i, enc in c.execute(sa.text("select id, wallet_number from hr.payment_details where wallet_number is not null")).all():
        c.execute(sa.text("update hr.payment_details set wallet_index=:x where id=:i"), {"x": crypto.blind_index(crypto.decrypt(enc)), "i": i})


def downgrade() -> None:
    op.drop_column('payment_files', 'content_hash', schema='hr')
    op.drop_index(op.f('ix_hr_payment_details_wallet_index'), table_name='payment_details', schema='hr')
    op.drop_column('payment_details', 'wallet_index', schema='hr')
    op.drop_index(op.f('ix_hr_home_office_requests_employee_id'), table_name='home_office_requests', schema='hr')
    op.drop_table('home_office_requests', schema='hr')
    op.drop_table('home_office_policy', schema='hr')
