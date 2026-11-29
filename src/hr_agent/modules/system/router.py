from fastapi import APIRouter

from hr_agent.modules.system import service
from hr_agent.modules.system.schemas import StatusOut

router = APIRouter(prefix="/api/v1", tags=["system"])


@router.get("/healthz", response_model=StatusOut)
async def healthz():
    return StatusOut(status="ok")


@router.get("/readyz", response_model=StatusOut)
async def readyz():
    await service.ready()
    return StatusOut(status="ready")
