"""The API's database login (`hr_app`, migration 0014) is least-privilege. Skipped where DATABASE_URL still uses the owner (single-login dev)."""
import pytest
import sqlalchemy as sa

from hr_agent.core.config import settings
from hr_agent.core.db import get_engine

pytestmark = pytest.mark.skipif(not settings.ADMIN_DATABASE_URL, reason="single-login setup: DATABASE_URL is the owner")


def test_the_app_login_is_not_a_superuser_and_cannot_bypass_row_level_security():
    with get_engine().connect() as c:
        user, superuser, bypass = c.execute(sa.text("select current_user, rolsuper, rolbypassrls from pg_roles where rolname=current_user")).one()
    assert user == "hr_app" and not superuser and not bypass


@pytest.mark.parametrize("statement", [
    "update audit.events set status='x' where false",  # the audit log is append-only
    "delete from audit.events where false",
    "truncate audit.events",
    "drop table hr.holidays",  # no schema changes
    "create table hr.not_allowed (id int)",
    "alter table hr.employees add column x int",
    "select * from public.alembic_version",  # migrations are the owner's
    "set session_replication_role = replica",  # cannot switch off triggers
    "create role sneaky",
])
def test_the_app_login_is_refused(statement):
    with get_engine().connect() as c, pytest.raises(sa.exc.ProgrammingError, match="permission denied|must be|InsufficientPrivilege"):
        c.execute(sa.text(statement))


def test_the_app_login_can_still_append_to_the_audit_log_and_use_the_reader_roles():
    with get_engine().begin() as c:
        c.execute(sa.text("insert into audit.events (actor_id, role, action, target, status) values (null, 'system', 'test.db_role', 'x', 'ok')"))
        c.execute(sa.text("set local role hr_payroll_reader"))  # the payroll and grievance reads switch into these roles
        assert c.execute(sa.text("select current_user")).scalar() == "hr_payroll_reader"
        c.execute(sa.text("reset role"))
        c.rollback()
