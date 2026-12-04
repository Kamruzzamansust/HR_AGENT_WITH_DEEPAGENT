"""Each application keeps the CV it was submitted with.

A candidate who applies again with a new CV no longer replaces the CV of their earlier applications. Readers use
`coalesce(applications.cv_file, candidates.cv_file)`, so seed CVs (kept on the candidate) still work.

Revision ID: 0015
Revises: 0014
"""
import sqlalchemy as sa
from alembic import op

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("applications", sa.Column("cv_file", sa.String(length=200), nullable=True), schema="hr")


def downgrade() -> None:
    op.drop_column("applications", "cv_file", schema="hr")
