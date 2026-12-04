"""one document per type

Each person has at most one record per document type, so two uploads at the same moment cannot create two rows.

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-01 18:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


revision: str = '0013'
down_revision: Union[str, Sequence[str], None] = '0012'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_unique_constraint('uq_employee_documents_employee_doc_type', 'employee_documents', ['employee_id', 'doc_type'], schema='hr')


def downgrade() -> None:
    op.drop_constraint('uq_employee_documents_employee_doc_type', 'employee_documents', schema='hr', type_='unique')
