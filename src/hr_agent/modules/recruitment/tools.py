"""Agent tools for recruitment. The assistant only ever sees references (APP-0008) and closed-vocabulary screening facts,
never candidate names, emails or phones. It cannot shortlist, reject, offer or hire: `propose_candidate_decision` only asks the HR manager."""
from datetime import datetime

from langchain.tools import ToolRuntime, tool

from hr_agent.agents.context import HRRequestContext
from hr_agent.agents.toolkit import guarded
from hr_agent.modules.recruitment import service as recruitment


@tool
@guarded
async def list_vacancies(runtime: ToolRuntime[HRRequestContext]) -> list[dict]:
    """Job vacancies the signed-in user may see (all for HR, own vacancies for a hiring manager): code, title, status, required skills, minimum experience, number of applications and how many are screened."""
    return await recruitment.list_vacancies(runtime.context)


@tool
@guarded
async def get_vacancy(vacancy_code: str, runtime: ToolRuntime[HRRequestContext]) -> dict:
    """One vacancy's requirements (title, department, openings, required skills, minimum years). Use this facts-only record to write a job description or interview questions."""
    return await recruitment.get_vacancy(runtime.context, vacancy_code)


@tool
@guarded
async def search_candidates(runtime: ToolRuntime[HRRequestContext], vacancy_code: str | None = None, min_score: int | None = None,
                            skill: str | None = None, status: str | None = None, limit: int = 10) -> list[dict]:
    """Rank or filter screened applicants (best score first). Filters: vacancy_code, min_score (0-100), a single skill name, status (applied, shortlisted, interview, rejected, offered).
    Returns references, scores, matched and missing skills, years, degree level and review flags. No personal details."""
    return await recruitment.search(runtime.context, vacancy=vacancy_code, min_score=min_score, skill=skill, status=status, limit=limit)


@tool
@guarded
async def get_application_screening(application_ref: str, runtime: ToolRuntime[HRRequestContext]) -> dict:
    """The screening result for one application (APP-0008): score breakdown, missing skills, flags. The score is advisory."""
    return await recruitment.get_application(runtime.context, application_ref)


@tool
@guarded
async def start_cv_screening(vacancy_code: str, runtime: ToolRuntime[HRRequestContext]) -> dict:
    """Queue background CV screening for every application of a vacancy. The user confirms first. Returns a batch_id; check it with get_screening_status."""
    return await recruitment.start_screening(runtime.context, vacancy_code)


@tool
@guarded
async def get_screening_status(batch_id: int, runtime: ToolRuntime[HRRequestContext]) -> dict:
    """Progress of a screening batch: status, total, done, failed."""
    return await recruitment.batch_status(runtime.context, batch_id)


@tool
@guarded
async def schedule_interview(application_ref: str, start: str, mode: str, runtime: ToolRuntime[HRRequestContext]) -> dict:
    """Book a 60-minute HUMAN interview with the vacancy's hiring manager for a SHORTLISTED applicant (it sends no email; for the AI voice interview use invite_candidate_to_ai_interview). start is 'YYYY-MM-DDTHH:MM' (Sunday-Thursday, 09:00-17:00); mode is 'onsite' or 'online'. The user confirms first."""
    try:
        when = datetime.fromisoformat(start)
    except ValueError:
        return {"error": "start must look like 2026-12-08T11:00"}
    return await recruitment.schedule_interview(runtime.context, application_ref, when, mode)


@tool
@guarded
async def draft_candidate_email(application_ref: str, decision: str, runtime: ToolRuntime[HRRequestContext]) -> dict:
    """Show the approved-template email for a 'reject' or 'offer' decision, with a [CANDIDATE NAME] placeholder. Nothing is sent."""
    return await recruitment.draft_email(runtime.context, application_ref, decision)


@tool
@guarded
async def propose_candidate_decision(application_ref: str, decision: str, reason: str, runtime: ToolRuntime[HRRequestContext]) -> dict:
    """Propose 'reject' for an application, with a job-related reason. This only creates an approval request for the HR manager; nothing changes until they approve.
    The user confirms first. An offer carries pay and a start date, so HR proposes it on the application page, not here."""
    return await recruitment.propose_decision(runtime.context, application_ref, decision, reason)
