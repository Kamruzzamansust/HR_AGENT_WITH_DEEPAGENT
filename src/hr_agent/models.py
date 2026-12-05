"""Registry: importing this module registers every table on `Base.metadata` (Alembic, seed, create_schema).

Application code should import models from their own module, e.g. `hr_agent.modules.leave.models`."""
from hr_agent.core.db import SCHEMAS, Base  # noqa: F401
from hr_agent.modules.analytics.models import ReportJob  # noqa: F401
from hr_agent.modules.announcements.models import Announcement  # noqa: F401
from hr_agent.modules.approvals.models import ApprovalRequest  # noqa: F401
from hr_agent.modules.assets.models import Asset, AssetAssignment  # noqa: F401
from hr_agent.modules.attendance.models import AttendanceRecord, HomeOfficePolicy, HomeOfficeRequest, Roster  # noqa: F401
from hr_agent.modules.audit.models import AuditEvent  # noqa: F401
from hr_agent.modules.benefits.models import BenefitEnrolment, BenefitPlan, BenefitWindow, Claim, Dependant  # noqa: F401
from hr_agent.modules.discipline.models import DisciplinaryCase, DisciplinaryEvent, DisciplinePolicy, IncrementHold  # noqa: F401
from hr_agent.modules.employees.models import AppUser, Assignment, Department, Designation, Employee, EmployeeDocument, EmploymentHistory, Holiday, Shift  # noqa: F401
from hr_agent.modules.feedback.models import Feedback, FeedbackReceipt  # noqa: F401
from hr_agent.modules.grievances.models import Grievance, GrievanceNote  # noqa: F401
from hr_agent.modules.interviews.models import AiInterview, AiInterviewTurn  # noqa: F401
from hr_agent.modules.knowledge.models import EMBED_DIM, PolicyAck, RagChunk, RagDocument  # noqa: F401
from hr_agent.modules.leave.models import LeaveBalance, LeaveCredit, LeavePolicy, LeaveRequest  # noqa: F401
from hr_agent.modules.letters.models import Letter, LetterTemplate  # noqa: F401
from hr_agent.modules.lifecycle.models import HrTask, Termination, Workflow  # noqa: F401
from hr_agent.modules.monitoring.models import MonitorFinding, MonitorRun  # noqa: F401
from hr_agent.modules.notifications.models import Notification  # noqa: F401
from hr_agent.modules.payroll.models import (  # noqa: F401
    FinalSettlement,
    GratuityPosting,
    Loan,
    PaymentDetail,
    PaymentFile,
    PayPolicy,
    PayrollAdjustment,
    PayrollRecord,
    PayrollRun,
    PfCredit,
    PfReturn,
    SalaryHistory,
    SalaryStructure,
    TaxProfile,
    TaxYear,
    WppfShare,
    WppfYear,
)
from hr_agent.modules.performance.models import (  # noqa: F401
    DesignationSkill,
    EmployeeSkill,
    Goal,
    PerformanceReview,
    Pip,
    ReviewCycle,
    ReviewForm,
    Skill,
    TrainingProgram,
    TrainingRecord,
)
from hr_agent.modules.recruitment.models import Application, Candidate, CandidateMessage, Interview, JobVacancy, ScreeningBatch  # noqa: F401
from hr_agent.modules.relations.models import HrTicket, TicketComment  # noqa: F401
from hr_agent.modules.reports.models import ReportExport, ReportSchedule, SavedReport  # noqa: F401
from hr_agent.modules.signatures.models import SignatureRequest  # noqa: F401
from hr_agent.modules.surveys.models import Survey, SurveyReceipt, SurveyResponse  # noqa: F401
from hr_agent.modules.threads.models import Thread  # noqa: F401
