"""The home page: a few counts per person, each shown only if the caller's role allows the underlying read. Reuses each module's own service."""
from hr_agent.agents.context import HRRequestContext
from hr_agent.core import rbac
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.knowledge import library
from hr_agent.modules.lifecycle import service as lifecycle
from hr_agent.modules.monitoring import service as monitoring
from hr_agent.modules.notifications import service as notifications


async def cards(ctx: HRRequestContext) -> list[dict]:
    out = [{"key": "my_requests_pending", "label": "My requests waiting for a decision", "value": await approvals.count_mine_pending(ctx)}]
    if rbac.can(ctx, "notification.read_self"):
        out.append({"key": "unread_notices", "label": "Unread notices", "value": await notifications.unread_count(ctx)})
    if rbac.can(ctx, "knowledge.search"):
        out.append({"key": "policies_to_read", "label": "Policies waiting for my confirmation", "value": await library.unread_required_count(ctx)})
    if rbac.can(ctx, "approval.list"):
        out.append({"key": "approvals_waiting", "label": "Requests waiting for my decision", "value": await approvals.count_pending(ctx)})
    if rbac.can(ctx, "lifecycle.complete_task"):
        out.append({"key": "open_tasks", "label": "Open onboarding and exit tasks for my department", "value": len(await lifecycle.my_tasks(ctx))})
    if monitoring.visible_monitors(ctx):
        out.append({"key": "open_findings", "label": "Open compliance and monitoring findings", "value": sum(m["open_findings"] for m in await monitoring.overview(ctx))})
    return out
