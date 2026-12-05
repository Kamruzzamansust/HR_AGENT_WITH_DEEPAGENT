"""Every HTTP router, in one list. To expose a new module, add its router here.

Approval handlers are registered by `modules/approvals/handlers.py`, which the Celery worker imports as well.
"""
from hr_agent.modules.admin.router import router as admin
from hr_agent.modules.analytics.router import router as analytics
from hr_agent.modules.announcements.router import router as announcements
from hr_agent.modules.approvals import handlers as _handlers  # noqa: F401  (registers every approval handler)
from hr_agent.modules.approvals.router import router as approvals
from hr_agent.modules.assets.router import router as assets
from hr_agent.modules.attendance.router import router as attendance
from hr_agent.modules.benefits.router import router as benefits
from hr_agent.modules.dashboard.router import router as dashboard
from hr_agent.modules.discipline.router import router as discipline
from hr_agent.modules.employees.router import router as employees
from hr_agent.modules.feedback.router import router as feedback
from hr_agent.modules.grievances.router import router as grievances
from hr_agent.modules.identity.router import router as identity
from hr_agent.modules.insights.router import router as insights
from hr_agent.modules.interviews.router import router as interviews
from hr_agent.modules.knowledge.router import router as knowledge
from hr_agent.modules.leave.router import router as leave
from hr_agent.modules.letters.router import router as letters
from hr_agent.modules.lifecycle.router import router as lifecycle
from hr_agent.modules.monitoring.router import router as monitoring
from hr_agent.modules.notifications.router import router as notifications
from hr_agent.modules.payroll.router import router as payroll
from hr_agent.modules.performance.router import router as performance
from hr_agent.modules.recruitment.public import router as recruitment_public
from hr_agent.modules.recruitment.router import router as recruitment
from hr_agent.modules.relations.router import router as relations
from hr_agent.modules.reports.router import router as reports
from hr_agent.modules.signatures.router import router as signatures
from hr_agent.modules.surveys.router import router as surveys
from hr_agent.modules.system.router import router as system
from hr_agent.modules.threads.router import router as threads
from hr_agent.modules.voice.router import router as voice

ROUTERS = (system, identity, dashboard, employees, leave, relations, assets, benefits, threads, approvals, attendance, recruitment, analytics, lifecycle, grievances, announcements, notifications, payroll, performance, monitoring, insights, feedback, voice, interviews, recruitment_public, knowledge, letters, signatures, discipline, surveys, reports, admin)
