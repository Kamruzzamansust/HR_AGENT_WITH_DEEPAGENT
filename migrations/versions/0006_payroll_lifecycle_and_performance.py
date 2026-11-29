"""payroll run lifecycle and performance

Payroll runs get who-did-what columns and a records hash. Two triggers make the run state machine and the hand-off immutability hold even if application code is wrong,
and payroll records get row-level security (reads run as hr_payroll_reader). Training records remember who assigned them.

Revision ID: 0006
Revises: 0005
Create Date: 2026-11-27

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0006'
down_revision: Union[str, Sequence[str], None] = '0005'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

RUN_COLS = (("rules_version", sa.String(length=40)), ("records_hash", sa.String(length=64)))
RUN_STEPS = ("prepared", "validated", "approved", "handed_off")


def upgrade() -> None:
    """Upgrade schema."""
    for name, typ in RUN_COLS:
        op.add_column('payroll_runs', sa.Column(name, typ, nullable=True), schema='hr')
    for step in RUN_STEPS:
        op.add_column('payroll_runs', sa.Column(f'{step}_by_id', sa.Integer(), nullable=True), schema='hr')
        op.add_column('payroll_runs', sa.Column(f'{step}_at', sa.DateTime(), nullable=True), schema='hr')
        op.create_foreign_key(f'fk_payroll_runs_{step}_by', 'payroll_runs', 'employees', [f'{step}_by_id'], ['id'], source_schema='hr', referent_schema='hr')
    op.add_column('training_records', sa.Column('assigned_by_id', sa.Integer(), nullable=True), schema='hr')
    op.create_foreign_key('fk_training_records_assigned_by', 'training_records', 'employees', ['assigned_by_id'], ['id'], source_schema='hr', referent_schema='hr')

    # --- state machine and immutability, enforced in the database ---------------------------------------------------------------
    op.execute("""CREATE OR REPLACE FUNCTION hr.guard_payroll_run() RETURNS trigger LANGUAGE plpgsql AS $f$
    BEGIN
      IF TG_OP = 'DELETE' THEN
        IF OLD.status <> 'draft' THEN RAISE EXCEPTION 'payroll run %-% is % and cannot be deleted', OLD.year, OLD.month, OLD.status; END IF;
        RETURN OLD;
      END IF;
      IF OLD.status = 'handed_to_finance' THEN RAISE EXCEPTION 'payroll run %-% was handed to Finance and cannot change', OLD.year, OLD.month; END IF;
      IF NEW.year <> OLD.year OR NEW.month <> OLD.month THEN RAISE EXCEPTION 'a payroll run cannot change its month'; END IF;
      IF NEW.status <> OLD.status AND (OLD.status, NEW.status) NOT IN
         (('draft','validated'), ('validated','draft'), ('validated','approved'), ('approved','handed_to_finance')) THEN
        RAISE EXCEPTION 'payroll run cannot go from % to %', OLD.status, NEW.status;
      END IF;
      RETURN NEW;
    END $f$""")
    op.execute("CREATE TRIGGER payroll_run_guard BEFORE UPDATE OR DELETE ON hr.payroll_runs FOR EACH ROW EXECUTE FUNCTION hr.guard_payroll_run()")
    op.execute("""CREATE OR REPLACE FUNCTION hr.guard_payroll_record() RETURNS trigger LANGUAGE plpgsql AS $f$
    DECLARE st text;
    BEGIN
      SELECT status INTO st FROM hr.payroll_runs WHERE id = OLD.run_id;
      IF st IS NOT NULL AND st <> 'draft' THEN RAISE EXCEPTION 'records of a % payroll run cannot change', st; END IF;
      IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
      RETURN NEW;
    END $f$""")
    op.execute("CREATE TRIGGER payroll_record_guard BEFORE UPDATE OR DELETE ON hr.payroll_records FOR EACH ROW EXECUTE FUNCTION hr.guard_payroll_record()")

    # --- row-level security on payroll records (the app connects as a superuser, which bypasses RLS; reads run as hr_payroll_reader) -----
    op.execute("""DO $$ BEGIN
        IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'hr_payroll_reader') THEN CREATE ROLE hr_payroll_reader NOLOGIN NOSUPERUSER NOBYPASSRLS; END IF;
    END $$""")
    op.execute("GRANT USAGE ON SCHEMA hr TO hr_payroll_reader")
    op.execute("GRANT SELECT ON hr.payroll_records, hr.payroll_runs TO hr_payroll_reader")
    op.execute("ALTER TABLE hr.payroll_records ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE hr.payroll_records FORCE ROW LEVEL SECURITY")
    op.execute("""CREATE POLICY payroll_read ON hr.payroll_records FOR SELECT USING (
        current_setting('app.role', true) = 'payroll_officer'
        OR (employee_id = NULLIF(current_setting('app.employee_id', true), '')::int
            AND EXISTS (SELECT 1 FROM hr.payroll_runs r WHERE r.id = run_id AND r.status = 'handed_to_finance')))""")


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("DROP POLICY IF EXISTS payroll_read ON hr.payroll_records")
    op.execute("ALTER TABLE hr.payroll_records NO FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE hr.payroll_records DISABLE ROW LEVEL SECURITY")
    op.execute("REVOKE ALL ON hr.payroll_records, hr.payroll_runs FROM hr_payroll_reader")
    op.execute("REVOKE ALL ON SCHEMA hr FROM hr_payroll_reader")
    op.execute("DROP TRIGGER IF EXISTS payroll_record_guard ON hr.payroll_records")
    op.execute("DROP TRIGGER IF EXISTS payroll_run_guard ON hr.payroll_runs")
    op.execute("DROP FUNCTION IF EXISTS hr.guard_payroll_record()")
    op.execute("DROP FUNCTION IF EXISTS hr.guard_payroll_run()")
    op.drop_constraint('fk_training_records_assigned_by', 'training_records', schema='hr', type_='foreignkey')
    op.drop_column('training_records', 'assigned_by_id', schema='hr')
    for step in reversed(RUN_STEPS):
        op.drop_constraint(f'fk_payroll_runs_{step}_by', 'payroll_runs', schema='hr', type_='foreignkey')
        op.drop_column('payroll_runs', f'{step}_at', schema='hr')
        op.drop_column('payroll_runs', f'{step}_by_id', schema='hr')
    for name, _ in reversed(RUN_COLS):
        op.drop_column('payroll_runs', name, schema='hr')
