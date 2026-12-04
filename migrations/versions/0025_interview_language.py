"""interview language

hr.ai_interviews.language: en | bn, chosen by the candidate on the first join (null until then; old rows mean English).

Revision ID: 0025
Revises: 0024
Create Date: 2026-12-03 10:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0025'
down_revision: Union[str, Sequence[str], None] = '0024'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('ai_interviews', sa.Column('language', sa.String(length=2), nullable=True), schema='hr')
    op.create_check_constraint('ck_ai_interviews_language', 'ai_interviews', "language in ('en', 'bn')", schema='hr')


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint('ck_ai_interviews_language', 'ai_interviews', schema='hr')
    op.drop_column('ai_interviews', 'language', schema='hr')
