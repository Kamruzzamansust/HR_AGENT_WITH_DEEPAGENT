"""ticket details

Help desk tickets keep what the person wrote (the form and the assistant tool both sent it, and it was dropped).

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-01 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0010'
down_revision: Union[str, Sequence[str], None] = '0009'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('hr_tickets', sa.Column('details', sa.Text(), nullable=True), schema='hr')


def downgrade() -> None:
    op.drop_column('hr_tickets', 'details', schema='hr')
