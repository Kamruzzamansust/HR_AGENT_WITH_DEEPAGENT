"""Every approval handler, registered in one place. Importing a module below registers its request types with the approval engine.

Both the API (`api/routers.py`) and the Celery worker (`worker.py`) import this file. The worker needs the handlers too: expiring a
request runs its handler's clean-up. Add a module here when it registers a new request type.
"""
from hr_agent.modules.admin import service as _admin  # noqa: F401  role_grant
from hr_agent.modules.announcements import service as _announcements  # noqa: F401  announcement_publish
from hr_agent.modules.attendance import home_office as _home_office  # noqa: F401  home_office
from hr_agent.modules.benefits import plans as _plans  # noqa: F401  benefit_enrolment
from hr_agent.modules.benefits import service as _benefits  # noqa: F401  claim
from hr_agent.modules.discipline import service as _discipline  # noqa: F401  disciplinary_demotion (and e-signature subject: charge)
from hr_agent.modules.knowledge import library as _library  # noqa: F401  e-signature subject: policy
from hr_agent.modules.leave import credits as _leave_credits  # noqa: F401  leave_credit
from hr_agent.modules.leave import service as _leave  # noqa: F401  leave_request
from hr_agent.modules.letters import service as _letters  # noqa: F401  letter (and e-signature subject: letter)
from hr_agent.modules.lifecycle import service as _lifecycle  # noqa: F401  offboarding_start, transfer
from hr_agent.modules.lifecycle import terminations as _terminations  # noqa: F401  termination
from hr_agent.modules.payroll import adjustments as _adjustments  # noqa: F401  payroll_adjustment
from hr_agent.modules.payroll import compensation as _compensation  # noqa: F401  salary_revision
from hr_agent.modules.payroll import fund as _fund  # noqa: F401  provident_fund_return
from hr_agent.modules.payroll import loans as _loans  # noqa: F401  loan
from hr_agent.modules.payroll import payments as _payments  # noqa: F401  payment_details, payment_file
from hr_agent.modules.payroll import service as _payroll  # noqa: F401  payroll_run
from hr_agent.modules.payroll import settlement as _settlement  # noqa: F401  final_settlement
from hr_agent.modules.payroll import wppf as _wppf  # noqa: F401  profit_participation_fund
from hr_agent.modules.performance import development as _development  # noqa: F401  training_enrolment
from hr_agent.modules.performance import service as _performance  # noqa: F401  pip_update, promotion
from hr_agent.modules.recruitment import service as _recruitment  # noqa: F401  application_decision
