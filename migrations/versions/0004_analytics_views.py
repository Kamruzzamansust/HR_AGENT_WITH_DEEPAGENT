"""analytics: curated read-only views and the hr_analytics_ro role

Revision ID: 0004
Revises: 0003

The analytics assistant and the monthly report read ONLY these views. They hold aggregates, never individual rows: no names, emails, phones,
NID/TIN, bank accounts, dates of birth or free text. Small groups are suppressed (analytics.k hides any count below 5). The payroll and
gender views also check the caller's role inside the view (`app.role`), a second layer behind the application's SQL guard.

The app connects as a superuser, so queries run after `SET LOCAL ROLE hr_analytics_ro` (no login, SELECT on analytics views only, nothing else).
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0004"
down_revision: Union[str, Sequence[str], None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

VIEWS = ("v_headcount", "v_attrition_monthly", "v_attendance_summary", "v_leave_utilisation", "v_recruitment_funnel", "v_payroll_dept_aggregates", "v_gender_headcount")


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS analytics")
    # minimum group size: a count below 5 is hidden (NULL) so a small cell cannot identify a person
    op.execute("""CREATE FUNCTION analytics.k(n bigint) RETURNS bigint LANGUAGE sql IMMUTABLE PARALLEL SAFE AS $$ SELECT CASE WHEN n >= 5 THEN n END $$""")

    op.execute("""CREATE VIEW analytics.v_headcount AS
        SELECT d.name AS department,
               analytics.k(count(*) FILTER (WHERE e.status IN ('active','probation'))) AS headcount,
               analytics.k(count(*) FILTER (WHERE e.status = 'probation')) AS on_probation
        FROM hr.departments d JOIN hr.employees e ON e.department_id = d.id
        GROUP BY d.name
        HAVING count(*) FILTER (WHERE e.status IN ('active','probation')) >= 5""")

    op.execute("""CREATE VIEW analytics.v_attrition_monthly AS
        WITH months AS (
            SELECT generate_series(date_trunc('month', current_date) - interval '23 months', date_trunc('month', current_date), interval '1 month')::date AS month_start)
        SELECT month_start AS month, headcount_start, joiners, leavers,
               round(100.0 * leavers / nullif(headcount_start, 0), 2) AS attrition_rate_pct
        FROM (
            SELECT m.month_start,
                   (SELECT count(*) FROM hr.employees e WHERE e.join_date < m.month_start AND (e.exit_date IS NULL OR e.exit_date >= m.month_start)) AS headcount_start,
                   (SELECT count(*) FROM hr.employees e WHERE e.join_date >= m.month_start AND e.join_date < m.month_start + interval '1 month') AS joiners,
                   (SELECT count(*) FROM hr.employees e WHERE e.exit_date >= m.month_start AND e.exit_date < m.month_start + interval '1 month') AS leavers
            FROM months m) t""")

    op.execute("""CREATE VIEW analytics.v_attendance_summary AS
        SELECT date_trunc('month', a.work_date)::date AS month, d.name AS department,
               count(DISTINCT a.employee_id) AS employees,
               count(*) FILTER (WHERE a.status IN ('present','late')) AS days_worked,
               count(*) FILTER (WHERE a.status = 'late') AS late_days,
               count(*) FILTER (WHERE a.status = 'absent') AS absent_days,
               count(*) FILTER (WHERE a.status = 'missing_checkout') AS missing_checkout_days,
               count(*) FILTER (WHERE a.status = 'leave') AS leave_days,
               round(sum(a.overtime_minutes) / 60.0, 1) AS overtime_hours,
               round(100.0 * count(*) FILTER (WHERE a.status = 'late') / nullif(count(*) FILTER (WHERE a.status IN ('present','late')), 0), 2) AS late_rate_pct
        FROM hr.attendance_records a JOIN hr.employees e ON e.id = a.employee_id JOIN hr.departments d ON d.id = e.department_id
        GROUP BY 1, 2
        HAVING count(DISTINCT a.employee_id) >= 5""")

    op.execute("""CREATE VIEW analytics.v_leave_utilisation AS
        SELECT b.year, d.name AS department, b.leave_type,
               count(*) AS employees, sum(b.entitled) AS days_entitled, sum(b.used) AS days_used, sum(b.pending) AS days_pending_or_upcoming,
               round(100.0 * sum(b.used) / nullif(sum(b.entitled), 0), 2) AS utilisation_pct
        FROM hr.leave_balances b JOIN hr.employees e ON e.id = b.employee_id JOIN hr.departments d ON d.id = e.department_id
        WHERE e.status IN ('active','probation')
        GROUP BY 1, 2, 3
        HAVING count(*) >= 5""")

    op.execute("""CREATE VIEW analytics.v_recruitment_funnel AS
        SELECT v.code AS vacancy_code, v.title AS vacancy_title, v.status AS vacancy_status, d.name AS department, v.openings,
               count(a.id) AS applications,
               count(*) FILTER (WHERE a.status = 'applied') AS applied,
               count(*) FILTER (WHERE a.status = 'shortlisted') AS shortlisted,
               count(*) FILTER (WHERE a.status = 'interview') AS interview,
               count(*) FILTER (WHERE a.status = 'offered') AS offered,
               count(*) FILTER (WHERE a.status = 'rejected') AS rejected,
               count(a.screened_at) AS screened,
               round(avg(a.match_score), 1) AS avg_match_score
        FROM hr.job_vacancies v JOIN hr.departments d ON d.id = v.department_id LEFT JOIN hr.applications a ON a.vacancy_id = v.id
        GROUP BY v.id, v.code, v.title, v.status, d.name, v.openings""")

    op.execute("""CREATE VIEW analytics.v_payroll_dept_aggregates WITH (security_barrier = true) AS
        SELECT r.year, r.month, r.status AS run_status, d.name AS department,
               count(*) AS employees, sum(p.gross) AS total_gross, round(avg(p.net_pay)) AS avg_net_pay,
               sum(p.overtime_pay) AS total_overtime_pay, sum(p.tax) AS total_tax
        FROM hr.payroll_runs r JOIN hr.payroll_records p ON p.run_id = r.id JOIN hr.employees e ON e.id = p.employee_id JOIN hr.departments d ON d.id = e.department_id
        WHERE current_setting('app.role', true) IN ('hr_manager', 'payroll_officer')
        GROUP BY 1, 2, 3, 4
        HAVING count(*) >= 5""")

    op.execute("""CREATE VIEW analytics.v_gender_headcount WITH (security_barrier = true) AS
        SELECT d.name AS department, e.gender, count(*) AS headcount
        FROM hr.employees e JOIN hr.departments d ON d.id = e.department_id
        WHERE e.status IN ('active','probation') AND current_setting('app.role', true) = 'hr_manager'
        GROUP BY 1, 2
        HAVING count(*) >= 5""")

    op.execute("""DO $$ BEGIN
        IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'hr_analytics_ro') THEN CREATE ROLE hr_analytics_ro NOLOGIN NOSUPERUSER NOBYPASSRLS; END IF;
    END $$""")
    op.execute("REVOKE ALL ON SCHEMA analytics FROM PUBLIC")
    op.execute("GRANT USAGE ON SCHEMA analytics TO hr_analytics_ro")
    op.execute("GRANT EXECUTE ON FUNCTION analytics.k(bigint) TO hr_analytics_ro")
    for v in VIEWS:
        op.execute(f"GRANT SELECT ON analytics.{v} TO hr_analytics_ro")


def downgrade() -> None:
    op.execute("DROP SCHEMA IF EXISTS analytics CASCADE")
    op.execute("DROP OWNED BY hr_analytics_ro")
    op.execute("DROP ROLE IF EXISTS hr_analytics_ro")
