from fastapi import APIRouter, Depends

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx
from hr_agent.modules.assets import service
from hr_agent.modules.assets.schemas import AssetIn, AssetOut, AssignIn, Moved, ReturnIn

router = APIRouter(prefix="/api/v1/assets", tags=["assets"])


@router.get("", response_model=list[AssetOut])
async def assets(status: str | None = None, employee_code: str | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.list_assets(ctx, status=status, employee_code=employee_code)


@router.get("/mine", response_model=list[AssetOut])
async def mine(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.mine(ctx)


@router.post("", status_code=201, response_model=Moved)
async def register(body: AssetIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.register(ctx, body.asset_tag, body.category, body.description, body.serial_no)


@router.post("/{asset_id}/assign", response_model=Moved)
async def assign(asset_id: int, body: AssignIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.assign(ctx, asset_id, body.employee_code, body.note)


@router.post("/{asset_id}/return", response_model=Moved)
async def take_back(asset_id: int, body: ReturnIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.take_back(ctx, asset_id, body.note, body.condition)


@router.post("/{asset_id}/retire", response_model=Moved)
async def retire(asset_id: int, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.retire(ctx, asset_id)
