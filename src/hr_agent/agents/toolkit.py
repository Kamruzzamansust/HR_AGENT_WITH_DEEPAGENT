"""Helpers shared by every module's agent tools."""
from functools import wraps

from langchain.tools import tool

from hr_agent.core import clock
from hr_agent.core.errors import DomainError
from hr_agent.core.rbac import Forbidden


def guarded(fn):
    """Turn expected refusals (permission, validation, not found) into a result the model can read, instead of crashing the run."""
    @wraps(fn)
    async def inner(*a, **k):
        try:
            return await fn(*a, **k)
        except (DomainError, Forbidden) as exc:
            return {"error": str(exc)}
    return inner


@tool
async def get_current_date() -> dict:
    """Today's date and the company work week. Call this first whenever the user gives a relative or year-less date such as 'next Monday' or 'Dec 10'."""
    t = clock.today()
    return {"today": t.isoformat(), "weekday": t.strftime("%A"), "work_week": "Sunday to Thursday (Friday and Saturday are weekly holidays)"}


def skills_for(subagent_name: str) -> list[str]:
    """Skill source for one subagent: `company_context/skills/<name>/` (a folder of skill folders), read through the `/company/` backend route.

    Custom subagents do not inherit skills, so every spec passes its own. Skills are read-only (the `/company/` write-deny rule applies)."""
    return [f"/company/skills/{subagent_name}/"]
