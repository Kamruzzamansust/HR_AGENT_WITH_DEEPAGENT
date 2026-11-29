from langchain.tools import ToolRuntime, tool

from hr_agent.agents.context import HRRequestContext
from hr_agent.agents.toolkit import guarded
from hr_agent.modules.notifications import service


@tool
@guarded
async def list_my_notifications(runtime: ToolRuntime[HRRequestContext], unread_only: bool = True) -> list[dict]:
    """The signed-in user's recent notifications (decisions on their requests, task and announcement notices). Default: unread only."""
    return [{"title": n["title"], "body": n["body"], "kind": n["kind"], "when": n["created_at"].isoformat(timespec="minutes"), "read": n["read"]}
            for n in await service.list_mine(runtime.context, unread_only=unread_only)]
