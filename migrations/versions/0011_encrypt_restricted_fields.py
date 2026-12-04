"""encrypt restricted fields

National ID, tax ID and bank account are encrypted in place (core/crypto.py), and a blind index lets the shared-bank-account check
work without decrypting. Needs FIELD_ENCRYPTION_KEY. Downgrade decrypts them back.

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-01 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from hr_agent.core import crypto


revision: str = '0011'
down_revision: Union[str, Sequence[str], None] = '0010'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

FIELDS = ('nid_number', 'tin_number', 'bank_account')


def upgrade() -> None:
    for f in FIELDS:
        op.alter_column('employees', f, type_=sa.String(255), existing_type=sa.String(40), schema='hr')
    op.add_column('employees', sa.Column('bank_account_index', sa.String(64), nullable=True), schema='hr')
    op.create_index('ix_hr_employees_bank_account_index', 'employees', ['bank_account_index'], schema='hr')
    conn = op.get_bind()
    for eid, nid, tin, acct in conn.execute(sa.text("select id, nid_number, tin_number, bank_account from hr.employees")).all():
        conn.execute(sa.text("update hr.employees set nid_number=:n, tin_number=:t, bank_account=:a, bank_account_index=:x where id=:i"),
                     {"n": crypto.encrypt_existing(nid), "t": crypto.encrypt_existing(tin), "a": crypto.encrypt_existing(acct),
                      "x": crypto.blind_index(crypto.decrypt(acct)), "i": eid})


def downgrade() -> None:
    conn = op.get_bind()
    for eid, nid, tin, acct in conn.execute(sa.text("select id, nid_number, tin_number, bank_account from hr.employees")).all():
        conn.execute(sa.text("update hr.employees set nid_number=:n, tin_number=:t, bank_account=:a where id=:i"),
                     {"n": crypto.decrypt(nid), "t": crypto.decrypt(tin), "a": crypto.decrypt(acct), "i": eid})
    op.drop_index('ix_hr_employees_bank_account_index', table_name='employees', schema='hr')
    op.drop_column('employees', 'bank_account_index', schema='hr')
    for f in FIELDS:
        op.alter_column('employees', f, type_=sa.String(40), existing_type=sa.String(255), schema='hr')
