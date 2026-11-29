"""Lifecycle endpoints for people: workflows and their tasks. Departments complete tasks here; the assistant can read and propose but never completes."""
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx
from hr_agent.modules.lifecycle import service
from hr_agent.modules.lifecycle.schemas import CompleteOut, CompleteTask, OffboardingPreview, OnboardingStarted, StartOnboarding, TaskOut, WorkflowDetail, WorkflowSummary

router = APIRouter(prefix="/api/v1", tags=["lifecycle"])


@router.get("/workflows", response_model=list[WorkflowSummary])
async def workflows(status: Literal["open", "completed", "cancelled"] | None = None, kind: Literal["onboarding", "offboarding", "transfer"] | None = None,
                    ctx: HRRequestContext = Depends(current_ctx)):
    return await service.list_workflows(ctx, status=status, kind=kind)


@router.get("/workflows/{workflow_id}", response_model=WorkflowDetail)
async def workflow(workflow_id: int, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.get_workflow(ctx, workflow_id=workflow_id)


@router.post("/workflows/onboarding", status_code=201, response_model=OnboardingStarted)
async def start_onboarding(body: StartOnboarding, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.start_onboarding(ctx, body.employee_code)


@router.get("/offboarding/preview", response_model=OffboardingPreview)
async def offboarding_preview(employee_code: str, resignation_date: date, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.preview_offboarding(ctx, employee_code, resignation_date)


@router.get("/tasks", response_model=list[TaskOut])
async def tasks(scope: Literal["mine", "all"] = "mine", ctx: HRRequestContext = Depends(current_ctx)):
    return await service.my_tasks(ctx, scope=scope)


@router.post("/tasks/{task_id}/complete", response_model=CompleteOut)
async def complete_task(task_id: int, body: CompleteTask, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.complete_task(ctx, task_id, body.note)
