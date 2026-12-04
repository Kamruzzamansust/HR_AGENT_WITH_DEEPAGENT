"""Lifecycle endpoints for people: workflows and their tasks. Departments complete tasks here; the assistant can read and propose but never completes."""
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx
from hr_agent.modules.lifecycle import service, terminations
from hr_agent.modules.lifecycle.schemas import (
    CompleteOut,
    CompleteTask,
    OffboardingPreview,
    OnboardingStarted,
    Proposed,
    ProposeOffboarding,
    ProposeTransfer,
    StartOnboarding,
    TaskOut,
    TerminationIn,
    TerminationReview,
    TerminationRow,
    TerminationStep,
    WorkflowDetail,
    WorkflowSummary,
)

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


@router.post("/workflows/offboarding/propose", status_code=201, response_model=Proposed)
async def propose_offboarding(body: ProposeOffboarding, ctx: HRRequestContext = Depends(current_ctx)):
    """Creates an approval request for the HR manager; nothing changes until it is approved."""
    return await service.propose_offboarding(ctx, body.employee_code, body.resignation_date, body.last_working_day)


@router.post("/workflows/transfer/propose", status_code=201, response_model=Proposed)
async def propose_transfer(body: ProposeTransfer, ctx: HRRequestContext = Depends(current_ctx)):
    """Creates an approval request for the HR manager; nothing changes until it is approved."""
    return await service.propose_transfer(ctx, body.employee_code, body.to_department_code, body.effective_date, body.to_manager_code)


@router.get("/tasks", response_model=list[TaskOut])
async def tasks(scope: Literal["mine", "all"] = "mine", ctx: HRRequestContext = Depends(current_ctx)):
    return await service.my_tasks(ctx, scope=scope)


@router.post("/tasks/{task_id}/complete", response_model=CompleteOut)
async def complete_task(task_id: int, body: CompleteTask, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.complete_task(ctx, task_id, body.note)


@router.get("/terminations", response_model=list[TerminationRow])
async def list_terminations(ctx: HRRequestContext = Depends(current_ctx)):
    """HR sees every request; a manager sees the ones they made."""
    return await terminations.listing(ctx)


@router.post("/terminations", status_code=201, response_model=TerminationStep)
async def request_termination(body: TerminationIn, ctx: HRRequestContext = Depends(current_ctx)):
    """A line manager asks to end a direct report's employment; HR reviews it and the HR manager decides."""
    return await terminations.request(ctx, body.employee_code, body.reason, body.details, body.last_working_day, body.notice)


@router.post("/terminations/{termination_id}/review", response_model=TerminationStep)
async def review_termination(termination_id: int, body: TerminationReview, ctx: HRRequestContext = Depends(current_ctx)):
    return await terminations.review(ctx, termination_id, body.decision, body.hr_note)


@router.post("/terminations/{termination_id}/withdraw", response_model=TerminationStep)
async def withdraw_termination(termination_id: int, ctx: HRRequestContext = Depends(current_ctx)):
    return await terminations.withdraw(ctx, termination_id)
