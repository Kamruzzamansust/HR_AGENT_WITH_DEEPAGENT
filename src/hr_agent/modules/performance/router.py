"""Performance and development endpoints. Reads are scoped by the service (self, reports, or HR); proposals go to the HR manager through the approval engine."""
from typing import Any

from fastapi import APIRouter, Depends

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx
from hr_agent.modules.performance import service
from hr_agent.modules.performance.schemas import AssignTraining, ProposePipUpdate, ProposePromotion, UpdateTraining

router = APIRouter(prefix="/api/v1", tags=["performance"])
Out = dict[str, Any]


@router.get("/performance/reviews", response_model=Out)
async def reviews(employee_code: str | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.appraisal_history(ctx, employee_code)


@router.get("/performance/summary", response_model=Out)
async def summary(employee_code: str | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.appraisal_summary(ctx, employee_code)


@router.get("/performance/team", response_model=Out)
async def team(department_code: str | None = None, cycle: str | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.team_performance(ctx, department_code, cycle)


@router.get("/skills/gaps", response_model=Out)
async def skill_gaps(employee_code: str | None = None, department_code: str | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.skill_gaps(ctx, employee_code, department_code)


@router.get("/training/mandatory", response_model=Out)
async def mandatory(department_code: str | None = None, overdue_only: bool = True, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.incomplete_training(ctx, department_code=department_code, overdue_only=overdue_only)


@router.get("/training/report", response_model=Out)
async def report(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.training_report(ctx)


@router.get("/training/recommendations", response_model=Out)
async def recommendations(employee_code: str | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.recommend_training(ctx, employee_code)


@router.post("/training/assign", status_code=201, response_model=Out)
async def assign(body: AssignTraining, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.assign_training(ctx, body.employee_code, body.programme, body.due_date)


@router.patch("/training/records/{record_id}", response_model=Out)
async def update_record(record_id: int, body: UpdateTraining, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.update_training_record(ctx, record_id, body.status, body.completed_on)


@router.get("/pips", response_model=Out)
async def pip(employee_code: str | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.pips(ctx, employee_code)


@router.get("/pips/active", response_model=list[Out])
async def active_pips(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.list_active_pips(ctx)


@router.post("/pips/propose", status_code=201, response_model=Out)
async def propose_pip(body: ProposePipUpdate, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.propose_pip_update(ctx, body.employee_code, body.action, body.new_end_date)


@router.post("/promotions/propose", status_code=201, response_model=Out)
async def propose_promotion(body: ProposePromotion, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.propose_promotion(ctx, body.employee_code, body.new_designation, body.increment_pct, body.effective_date)
