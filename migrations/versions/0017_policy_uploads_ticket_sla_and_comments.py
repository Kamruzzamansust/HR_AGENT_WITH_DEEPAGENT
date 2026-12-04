"""policy uploads, ticket SLA and comments

Policy library: HR uploads a document (stored encrypted, indexed by a background job); a new version names the one it supersedes,
which is retired once the new one is indexed. Help desk: tickets get an assignee, a priority with a due time (the SLA) and the time
of the first HR reply; replies live in `ticket_comments` (internal notes are HR-only). Existing tickets get the normal allowance.

Revision ID: 0017
Revises: 0016
Create Date: 2026-12-01 10:48:00.948855

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0017'
down_revision: Union[str, Sequence[str], None] = '0016'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('ticket_comments',
    sa.Column('ticket_id', sa.Integer(), nullable=False),
    sa.Column('author_id', sa.Integer(), nullable=False),
    sa.Column('body', sa.Text(), nullable=False),
    sa.Column('internal', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.Column('id', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['author_id'], ['hr.employees.id'], ),
    sa.ForeignKeyConstraint(['ticket_id'], ['hr.hr_tickets.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    schema='hr'
    )
    op.create_index(op.f('ix_hr_ticket_comments_ticket_id'), 'ticket_comments', ['ticket_id'], unique=False, schema='hr')
    op.add_column('hr_tickets', sa.Column('assignee_id', sa.Integer(), nullable=True), schema='hr')
    op.add_column('hr_tickets', sa.Column('priority', sa.String(length=8), server_default='normal', nullable=False), schema='hr')
    op.add_column('hr_tickets', sa.Column('due_at', sa.DateTime(), nullable=True), schema='hr')
    op.add_column('hr_tickets', sa.Column('first_response_at', sa.DateTime(), nullable=True), schema='hr')
    op.create_foreign_key('fk_hr_tickets_assignee', 'hr_tickets', 'employees', ['assignee_id'], ['id'], source_schema='hr', referent_schema='hr')
    op.execute("UPDATE hr.hr_tickets SET due_at = created_at + interval '3 days'")  # the normal allowance (relations/service.py SLA_DAYS)
    op.add_column('documents', sa.Column('uploaded_by_id', sa.Integer(), nullable=True), schema='rag')
    op.add_column('documents', sa.Column('uploaded_at', sa.DateTime(), nullable=True), schema='rag')
    op.add_column('documents', sa.Column('index_status', sa.String(length=12), nullable=True), schema='rag')
    op.add_column('documents', sa.Column('supersedes_id', sa.Integer(), nullable=True), schema='rag')
    op.create_foreign_key('fk_documents_uploaded_by', 'documents', 'employees', ['uploaded_by_id'], ['id'], source_schema='rag', referent_schema='hr')
    op.create_foreign_key('fk_documents_supersedes', 'documents', 'documents', ['supersedes_id'], ['id'], source_schema='rag', referent_schema='rag', ondelete='SET NULL')


def downgrade() -> None:
    op.drop_constraint('fk_documents_supersedes', 'documents', schema='rag', type_='foreignkey')
    op.drop_constraint('fk_documents_uploaded_by', 'documents', schema='rag', type_='foreignkey')
    for col in ('supersedes_id', 'index_status', 'uploaded_at', 'uploaded_by_id'):
        op.drop_column('documents', col, schema='rag')
    op.drop_constraint('fk_hr_tickets_assignee', 'hr_tickets', schema='hr', type_='foreignkey')
    for col in ('first_response_at', 'due_at', 'priority', 'assignee_id'):
        op.drop_column('hr_tickets', col, schema='hr')
    op.drop_index(op.f('ix_hr_ticket_comments_ticket_id'), table_name='ticket_comments', schema='hr')
    op.drop_table('ticket_comments', schema='hr')
