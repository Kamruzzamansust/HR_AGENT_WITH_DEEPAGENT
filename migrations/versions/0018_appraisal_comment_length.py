"""appraisal comment length

A manager's review comment may be up to 1000 characters (review_forms); closing a cycle copies it into performance_reviews, which
held only 300. Widen it so nothing is cut from the permanent record.

Revision ID: 0018
Revises: 0017
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = '0018'
down_revision: Union[str, Sequence[str], None] = '0017'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column('performance_reviews', 'manager_comment', type_=sa.String(length=1000), existing_type=sa.String(length=300), schema='hr')


def downgrade() -> None:
    op.execute("UPDATE hr.performance_reviews SET manager_comment = left(manager_comment, 300)")
    op.alter_column('performance_reviews', 'manager_comment', type_=sa.String(length=300), existing_type=sa.String(length=1000), schema='hr')
