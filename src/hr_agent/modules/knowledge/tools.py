from langchain.tools import ToolRuntime, tool

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import rbac
from hr_agent.modules.knowledge import letters
from hr_agent.modules.knowledge import service as rag


@tool
async def search_hr_documents(query: str, runtime: ToolRuntime[HRRequestContext], include_superseded: bool = False) -> list[dict]:
    """Search HR policy documents the signed-in user is allowed to read. Returns the best passages with title, version,
    section, effective date, whether the document is active, and a similarity score. Always cite title, version and section."""
    ctx = runtime.context
    rbac.authorize(ctx, "knowledge.search")
    if include_superseded:
        rbac.authorize(ctx, "knowledge.search_superseded")  # only HR managers may read replaced policy versions
    rows = await rag.search(ctx, query, k=6, include_superseded=include_superseded)
    return [{"title": r["title"], "version": r["version"], "section": r["section"], "effective_date": r["effective_date"], "active": r["is_active"],
             "similarity": r["similarity"], "text": r["text"]} for r in rows]


@tool
async def generate_employment_verification_letter(runtime: ToolRuntime[HRRequestContext]) -> dict:
    """Draft an employment verification letter (no salary) for the signed-in user from the approved company template. It is a draft until HR signs it."""
    ctx = runtime.context
    rbac.authorize(ctx, "letter.verification_self")
    letter = await letters.employment_verification(ctx.employee_id)
    return {"letter": letter, "status": "DRAFT - requires HR signature"}
