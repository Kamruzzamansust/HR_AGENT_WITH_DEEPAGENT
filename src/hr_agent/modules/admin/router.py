"""Administration screens: the audit log and logins. The assistant has no tool for these."""
import asyncio
from datetime import date

from fastapi import APIRouter, Depends, Response

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx
from hr_agent.core import rbac
from hr_agent.core.config import settings
from hr_agent.core.errors import Invalid
from hr_agent.core.pagination import PageParams, page_params
from hr_agent.modules.admin import service
from hr_agent.modules.admin.schemas import AuditPage, RetentionView, UserChange, UserIn, UserPage, UserResult
from hr_agent.modules.retention import service as retention

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


@router.get("/audit", response_model=AuditPage)
async def audit(response: Response, action: str | None = None, actor_code: str | None = None, target: str | None = None, since: date | None = None,
                until: date | None = None, status: str | None = None, page: PageParams = Depends(page_params), ctx: HRRequestContext = Depends(current_ctx)):
    response.headers["Cache-Control"] = "no-store"
    return await service.audit_log(ctx, page, action=action, actor_code=actor_code, target=target, since=since, until=until, status=status)


@router.get("/users", response_model=UserPage)
async def users(q: str | None = None, page: PageParams = Depends(page_params), ctx: HRRequestContext = Depends(current_ctx)):
    return await service.list_users(ctx, page, q)


@router.post("/users", status_code=201, response_model=UserResult)
async def create_user(body: UserIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.create_user(ctx, body.employee_code, body.email, body.role, body.reason)


@router.patch("/users/{user_id}", response_model=UserResult)
async def change_user(user_id: int, body: UserChange, ctx: HRRequestContext = Depends(current_ctx)):
    if body.role is None and body.is_active is None:
        raise Invalid("Nothing to change.")
    return await service.update_user(ctx, user_id, role=body.role, active=body.is_active, reason=body.reason)


@router.get("/retention", response_model=RetentionView)
async def retention_preview(ctx: HRRequestContext = Depends(current_ctx)):
    """How long each kind of record is kept, and how many are past it now. Removal itself runs monthly, and only when switched on."""
    rbac.authorize(ctx, "audit.read")
    return {"enabled": settings.RETENTION_ENABLED, "rules": await asyncio.to_thread(retention.preview)}
