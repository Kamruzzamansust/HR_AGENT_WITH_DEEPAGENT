"""grievance notes row-level security

The confidential case notes get the same database-level isolation as the cases: reads run as hr_grievance_reader and see notes only
for cases assigned to the caller, or every case for the HR manager. The person who raised a case never reads the officer's notes.
The application login (hr_app) keeps a write policy, as for the other row-level-security tables (0014).

Revision ID: 0021
Revises: 0020
"""
from typing import Sequence, Union

from alembic import op

revision: str = '0021'
down_revision: Union[str, Sequence[str], None] = '0020'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("GRANT SELECT ON hr.grievance_notes TO hr_grievance_reader")
    op.execute("ALTER TABLE hr.grievance_notes ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE hr.grievance_notes FORCE ROW LEVEL SECURITY")
    op.execute("""CREATE POLICY notes_read ON hr.grievance_notes FOR SELECT TO hr_grievance_reader USING (EXISTS (
        SELECT 1 FROM hr.grievances g WHERE g.id = grievance_id AND (
            current_setting('app.role', true) = 'hr_manager'
            OR g.assigned_officer_id = NULLIF(current_setting('app.employee_id', true), '')::int)))""")
    op.execute("""DO $$ BEGIN
        IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'hr_app') THEN
            EXECUTE 'CREATE POLICY app_all ON hr.grievance_notes FOR ALL TO hr_app USING (true) WITH CHECK (true)';
        END IF;
    END $$""")


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS app_all ON hr.grievance_notes")
    op.execute("DROP POLICY IF EXISTS notes_read ON hr.grievance_notes")
    op.execute("ALTER TABLE hr.grievance_notes NO FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE hr.grievance_notes DISABLE ROW LEVEL SECURITY")
    op.execute("REVOKE SELECT ON hr.grievance_notes FROM hr_grievance_reader")
