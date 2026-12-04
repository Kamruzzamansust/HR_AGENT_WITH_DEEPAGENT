"""hr_app role

The API, the workers and the voice and interview workers connect as `hr_app`, not as the owner:
- no superuser, no role or database creation, no schema changes, no bypass of row-level security
- read and write on application tables; the audit log can only be read and appended to, never changed or deleted
- no access to `alembic_version` (migrations run as the owner, ADMIN_DATABASE_URL)
- member of the four reader roles the app switches into (SET LOCAL ROLE) for row-level-security reads
- on the row-level-security tables, a policy for `hr_app` keeps the reach the app had as owner; the reader roles stay restricted

The role is created without a login. `python -m hr_agent.core.dbsetup` turns the login on with the password from DATABASE_URL,
so no secret is written into a migration.

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-02 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


revision: str = '0014'
down_revision: Union[str, Sequence[str], None] = '0013'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

APP_SCHEMAS = "hr, approval, app, rag"
READERS = "hr_rag_reader, hr_analytics_ro, hr_grievance_reader, hr_payroll_reader"
RLS_TABLES = ("hr.grievances", "hr.payroll_records", "rag.documents", "rag.document_chunks")
LANGGRAPH = ("checkpoint_migrations", "checkpoints", "checkpoint_blobs", "checkpoint_writes", "store_migrations", "store")


def upgrade() -> None:
    op.execute("""DO $$ BEGIN
        IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'hr_app') THEN
            CREATE ROLE hr_app NOLOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
        END IF;
        EXECUTE format('GRANT CONNECT ON DATABASE %I TO hr_app', current_database());
    END $$""")
    op.execute(f"GRANT USAGE ON SCHEMA {APP_SCHEMAS}, audit, analytics, public TO hr_app")
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA {APP_SCHEMAS} TO hr_app")
    op.execute(f"GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA {APP_SCHEMAS}, audit, public TO hr_app")
    op.execute("GRANT SELECT, INSERT ON audit.events TO hr_app")  # append-only
    op.execute("GRANT SELECT ON ALL TABLES IN SCHEMA analytics TO hr_app")
    op.execute("GRANT EXECUTE ON FUNCTION analytics.k(bigint) TO hr_app")
    # on a fresh database the LangGraph tables do not exist yet: `python -m hr_agent.core.dbsetup` creates them later and grants them itself
    op.execute(f"""DO $$ DECLARE t text; BEGIN
        FOREACH t IN ARRAY ARRAY[{', '.join(f"'{t}'" for t in LANGGRAPH)}] LOOP
            IF to_regclass('public.' || t) IS NOT NULL THEN
                EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON public.%I TO hr_app', t);
            END IF;
        END LOOP;
    END $$""")
    op.execute(f"GRANT {READERS} TO hr_app")
    # tables and sequences the owner creates later (new migrations) are covered without another grant
    op.execute(f"ALTER DEFAULT PRIVILEGES IN SCHEMA {APP_SCHEMAS} GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO hr_app")
    op.execute(f"ALTER DEFAULT PRIVILEGES IN SCHEMA {APP_SCHEMAS}, audit GRANT USAGE, SELECT ON SEQUENCES TO hr_app")
    for t in RLS_TABLES:
        op.execute(f"CREATE POLICY app_all ON {t} FOR ALL TO hr_app USING (true) WITH CHECK (true)")


def downgrade() -> None:
    for t in RLS_TABLES:
        op.execute(f"DROP POLICY IF EXISTS app_all ON {t}")
    op.execute(f"ALTER DEFAULT PRIVILEGES IN SCHEMA {APP_SCHEMAS}, audit REVOKE USAGE, SELECT ON SEQUENCES FROM hr_app")
    op.execute(f"ALTER DEFAULT PRIVILEGES IN SCHEMA {APP_SCHEMAS} REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLES FROM hr_app")
    op.execute(f"REVOKE {READERS} FROM hr_app")
    op.execute("""DO $$ BEGIN
        EXECUTE format('REVOKE ALL ON DATABASE %I FROM hr_app', current_database());
    END $$""")
    op.execute(f"REVOKE ALL ON ALL TABLES IN SCHEMA {APP_SCHEMAS}, audit, analytics, public FROM hr_app")
    op.execute(f"REVOKE ALL ON ALL SEQUENCES IN SCHEMA {APP_SCHEMAS}, audit, public FROM hr_app")
    op.execute("REVOKE EXECUTE ON FUNCTION analytics.k(bigint) FROM hr_app")
    op.execute(f"REVOKE USAGE ON SCHEMA {APP_SCHEMAS}, audit, analytics, public FROM hr_app")
    op.execute("DROP ROLE IF EXISTS hr_app")
