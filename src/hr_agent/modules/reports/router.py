"""Reports (S5): library, run, export, files, saved reports, schedules. Thin: one service call each."""
from fastapi import APIRouter, Depends, Response

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx
from hr_agent.modules.reports import service
from hr_agent.modules.reports.schemas import (
    ExportIn,
    ExportOut,
    LibraryItem,
    ReportIn,
    RunOut,
    SavedOut,
    SaveIn,
    ScheduleChange,
    ScheduleIn,
    ScheduleOut,
)

router = APIRouter(prefix="/api/v1", tags=["reports"])


@router.get("/reports/library", response_model=list[LibraryItem])
async def library(ctx: HRRequestContext = Depends(current_ctx)):
    return service.library(ctx)


@router.post("/reports/run", response_model=RunOut)
async def run(body: ReportIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.run(ctx, body.report_key, body.spec)


@router.post("/reports/exports", response_model=ExportOut, status_code=201)
async def export(body: ExportIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.export(ctx, body.report_key, body.spec, body.format)


@router.get("/reports/exports", response_model=list[ExportOut])
async def my_exports(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.my_exports(ctx)


@router.get("/reports/exports/{export_id}/file")
async def download(export_id: int, ctx: HRRequestContext = Depends(current_ctx)) -> Response:
    data, media, name = await service.download(ctx, export_id)
    return Response(data, media_type=media, headers={"Cache-Control": "no-store", "Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/reports/saved", response_model=list[SavedOut])
async def saved(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.saved(ctx)


@router.post("/reports/saved", status_code=201)
async def save(body: SaveIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.save(ctx, body.name, body.report_key, body.spec, body.shared_role)


@router.put("/reports/saved/{saved_id}")
async def update(saved_id: int, body: SaveIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.save(ctx, body.name, body.report_key, body.spec, body.shared_role, saved_id=saved_id)


@router.delete("/reports/saved/{saved_id}")
async def delete(saved_id: int, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.delete_saved(ctx, saved_id)


@router.get("/reports/schedules", response_model=list[ScheduleOut])
async def schedules(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.schedules(ctx)


@router.post("/reports/schedules", status_code=201)
async def schedule(body: ScheduleIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.schedule(ctx, body.saved_report_id, body.frequency, body.day, body.format)


@router.patch("/reports/schedules/{schedule_id}")
async def change_schedule(schedule_id: int, body: ScheduleChange, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.set_schedule(ctx, schedule_id, body.active, body.remove)
