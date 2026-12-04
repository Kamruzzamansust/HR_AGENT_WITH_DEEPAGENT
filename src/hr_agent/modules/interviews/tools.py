from datetime import datetime

from langchain.tools import ToolRuntime, tool

from hr_agent.agents.context import HRRequestContext
from hr_agent.agents.toolkit import guarded
from hr_agent.modules.interviews import service


@tool
@guarded
async def invite_candidate_to_ai_interview(application_ref: str, start: str, runtime: ToolRuntime[HRRequestContext]) -> dict:
    """Email a SHORTLISTED applicant (APP-0008) a personal link to a 10-minute AI voice interview at `start` ('YYYY-MM-DDTHH:MM', Sunday-Thursday, 09:00-17:00).
    The interviewer asks a fixed set of job-related questions and records a transcript for HR to review; it decides nothing. The user confirms first.
    The email address is never shown to you."""
    try:
        when = datetime.fromisoformat(start)
    except ValueError:
        return {"error": "start must look like 2026-12-08T11:00"}
    return await service.invite(runtime.context, application_ref, when)
