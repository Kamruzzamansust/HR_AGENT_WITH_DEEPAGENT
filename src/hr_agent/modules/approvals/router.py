"""Approver endpoints: list what waits for me, inspect one, decide. Humans decide here; assistants only propose."""
from fastapi import APIRouter, Depends

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx
from hr_agent.modules.approvals import service
from hr_agent.modules.approvals.schemas import ApprovalView, DecideOut, DecideRequest, MyRequest

router = APIRouter(prefix="/api/v1", tags=["approvals"])


@router.get("/approvals/pending", response_model=list[ApprovalView], response_model_exclude_unset=True)
async def pending(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.list_pending(ctx)


@router.get("/approvals/mine", response_model=list[MyRequest])
async def mine(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.list_mine(ctx)


@router.get("/approvals/{approval_id}", response_model=ApprovalView, response_model_exclude_unset=True)
async def approval_detail(approval_id: int, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.get(ctx, approval_id)


@router.post("/approvals/{approval_id}/decide", response_model=DecideOut)
async def decide(approval_id: int, body: DecideRequest, ctx: HRRequestContext = Depends(current_ctx)):
    return DecideOut(id=approval_id, status=await service.decide(ctx, approval_id, body.decision, body.reason))
