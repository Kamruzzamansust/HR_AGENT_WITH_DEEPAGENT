"""Every HTTP router, in one list. To expose a new module, add its router here.

Importing the leave and recruitment services also registers their approval handlers with the approval engine, so both are imported
explicitly even though leave has no router of its own (its tools are used by the assistant).
"""
from hr_agent.modules.analytics.router import router as analytics
from hr_agent.modules.announcements import service as _announcements  # noqa: F401  (registers the 'announcement_publish' approval handler)
from hr_agent.modules.announcements.router import router as announcements
from hr_agent.modules.approvals.router import router as approvals
from hr_agent.modules.attendance.router import router as attendance
from hr_agent.modules.feedback.router import router as feedback
from hr_agent.modules.grievances.router import router as grievances
from hr_agent.modules.identity.router import router as identity
from hr_agent.modules.insights.router import router as insights
from hr_agent.modules.leave import service as _leave  # noqa: F401  (registers the 'leave_request' approval handler)
from hr_agent.modules.lifecycle import service as _lifecycle  # noqa: F401  (registers the 'offboarding_start' and 'transfer' approval handlers)
from hr_agent.modules.lifecycle.router import router as lifecycle
from hr_agent.modules.monitoring.router import router as monitoring
from hr_agent.modules.notifications.router import router as notifications
from hr_agent.modules.payroll import service as _payroll  # noqa: F401  (registers the 'payroll_run' approval handler)
from hr_agent.modules.payroll.router import router as payroll
from hr_agent.modules.performance import service as _performance  # noqa: F401  (registers the 'pip_update' and 'promotion' approval handlers)
from hr_agent.modules.performance.router import router as performance
from hr_agent.modules.recruitment import service as _recruitment  # noqa: F401  (registers the 'application_decision' approval handler)
from hr_agent.modules.recruitment.router import router as recruitment
from hr_agent.modules.system.router import router as system
from hr_agent.modules.threads.router import router as threads
from hr_agent.modules.voice.router import router as voice

ROUTERS = (system, identity, threads, approvals, attendance, recruitment, analytics, lifecycle, grievances, announcements, notifications, payroll, performance, monitoring, insights, feedback, voice)
