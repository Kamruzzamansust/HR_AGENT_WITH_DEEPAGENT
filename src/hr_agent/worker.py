"""Celery entry point: `celery -A hr_agent.worker worker -l info -c 2` (run from the project root; needs Redis).

To add background jobs for a module, create `modules/<name>/tasks.py` with `@celery_app.task` functions and import it here.
"""
import hr_agent.models  # noqa: F401  (registers every table)
from hr_agent.core.celery_app import celery_app as app  # noqa: F401
from hr_agent.modules.analytics import tasks as analytics_tasks  # noqa: F401
from hr_agent.modules.approvals import handlers  # noqa: F401  (expiring a request runs its handler's clean-up)
from hr_agent.modules.attendance import tasks as attendance_tasks  # noqa: F401
from hr_agent.modules.employees import tasks as employee_tasks  # noqa: F401
from hr_agent.modules.interviews import tasks as interview_tasks  # noqa: F401
from hr_agent.modules.knowledge import tasks as knowledge_tasks  # noqa: F401
from hr_agent.modules.leave import tasks as leave_tasks  # noqa: F401
from hr_agent.modules.monitoring import tasks as monitoring_tasks  # noqa: F401
from hr_agent.modules.monitoring.schedule import BEAT_SCHEDULE
from hr_agent.modules.recruitment import tasks  # noqa: F401
from hr_agent.modules.reports import tasks as report_tasks  # noqa: F401
from hr_agent.modules.retention import tasks as retention_tasks  # noqa: F401

app.conf.beat_schedule = BEAT_SCHEDULE  # run with: celery -A hr_agent.worker beat -l info
