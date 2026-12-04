"""document files and assets

Employee documents can carry an uploaded file (stored encrypted outside the database, see core/storage.py), and the company tracks
assets (laptops, phones, cards) handed to people, with a history of who held each one.

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-01 15:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0012'
down_revision: Union[str, Sequence[str], None] = '0011'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    for name, col in (('storage_key', sa.String(80)), ('file_name', sa.String(120)), ('content_type', sa.String(40)), ('size_bytes', sa.Integer()),
                      ('uploaded_by_id', sa.Integer()), ('uploaded_at', sa.DateTime())):
        op.add_column('employee_documents', sa.Column(name, col, nullable=True), schema='hr')
    op.create_foreign_key('fk_employee_documents_uploaded_by', 'employee_documents', 'employees', ['uploaded_by_id'], ['id'], source_schema='hr', referent_schema='hr')
    op.create_table('assets',
    sa.Column('asset_tag', sa.String(length=30), nullable=False),
    sa.Column('category', sa.String(length=20), nullable=False),
    sa.Column('description', sa.String(length=120), nullable=False),
    sa.Column('serial_no', sa.String(length=60), nullable=True),
    sa.Column('status', sa.String(length=12), nullable=False),
    sa.Column('assigned_to_id', sa.Integer(), nullable=True),
    sa.Column('id', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['assigned_to_id'], ['hr.employees.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('asset_tag'),
    schema='hr'
    )
    op.create_table('asset_assignments',
    sa.Column('asset_id', sa.Integer(), nullable=False),
    sa.Column('employee_id', sa.Integer(), nullable=False),
    sa.Column('assigned_on', sa.Date(), nullable=False),
    sa.Column('returned_on', sa.Date(), nullable=True),
    sa.Column('note', sa.String(length=200), nullable=True),
    sa.Column('id', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['asset_id'], ['hr.assets.id'], ),
    sa.ForeignKeyConstraint(['employee_id'], ['hr.employees.id'], ),
    sa.PrimaryKeyConstraint('id'),
    schema='hr'
    )


def downgrade() -> None:
    op.drop_table('asset_assignments', schema='hr')
    op.drop_table('assets', schema='hr')
    op.drop_constraint('fk_employee_documents_uploaded_by', 'employee_documents', schema='hr', type_='foreignkey')
    for name in ('uploaded_at', 'uploaded_by_id', 'size_bytes', 'content_type', 'file_name', 'storage_key'):
        op.drop_column('employee_documents', name, schema='hr')
