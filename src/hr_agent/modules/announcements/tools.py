from langchain.tools import ToolRuntime, tool

from hr_agent.agents.context import HRRequestContext
from hr_agent.agents.toolkit import guarded
from hr_agent.modules.announcements import service


@tool
@guarded
async def list_announcements(runtime: ToolRuntime[HRRequestContext]) -> list[dict]:
    """Recent published company announcements that apply to the signed-in user (company-wide and their department's)."""
    return [{"title": a["title"], "text": a["body"], "audience": a["audience"], "published": a["published_at"].date().isoformat()} for a in await service.list_published(runtime.context)]


@tool
@guarded
async def draft_announcement(title: str, body: str, runtime: ToolRuntime[HRRequestContext], audience: str = "all") -> dict:
    """Draft an announcement for the HR manager to approve. audience is 'all' or a department code (ENG, PRD, SAL, SUP, HR, FIN, ITA, OPS). Plain text only, no personal data.
    Nothing is published until the HR manager approves. The user confirms first."""
    return await service.draft(runtime.context, title, body, audience)
