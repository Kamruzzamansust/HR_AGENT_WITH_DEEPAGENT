"""Payroll endpoints for people. The run steps (prepare, validate, send for approval, hand off) exist only here: the assistant can preview and check, never run payroll.
Slips are personal data: no caching, and an employee can only ever fetch their own."""
from datetime import date
from typing import Any

from fastapi import APIRouter, Depends
from fastapi.responses import PlainTextResponse, Response

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx
from hr_agent.modules.payroll import service, slip
from hr_agent.modules.payroll.schemas import DiscrepancyReport, Period, RunStep, RunSummary, Slip, Submitted

router = APIRouter(prefix="/api/v1", tags=["payroll"])
_NO_STORE = {"Cache-Control": "no-store"}


@router.get("/payroll/runs", response_model=list[RunSummary])
async def runs(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.list_runs(ctx)


@router.get("/payroll/preview", response_model=dict[str, Any])
async def preview(year: int, month: int, employee_code: str | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.preview(ctx, year, month, employee_code)


@router.get("/payroll/discrepancies", response_model=DiscrepancyReport)
async def discrepancies(year: int, month: int, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.find_discrepancies(ctx, year, month)


@router.post("/payroll/runs", status_code=201, response_model=RunStep)
async def prepare(body: Period, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.prepare_run(ctx, body.year, body.month)


@router.post("/payroll/runs/validate", response_model=RunStep)
async def validate(body: Period, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.validate_run(ctx, body.year, body.month)


@router.post("/payroll/runs/reopen", response_model=RunStep)
async def reopen(body: Period, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.reopen_run(ctx, body.year, body.month)


@router.post("/payroll/runs/submit", status_code=201, response_model=Submitted)
async def submit(body: Period, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.submit_for_approval(ctx, body.year, body.month)


@router.post("/payroll/runs/hand-off", response_model=RunStep)
async def hand_off(body: Period, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.hand_off(ctx, body.year, body.month)


@router.get("/payroll/runs/export", response_class=PlainTextResponse)
async def export(year: int, month: int, ctx: HRRequestContext = Depends(current_ctx)):
    return PlainTextResponse(await service.export_csv(ctx, year, month), media_type="text/csv", headers=_NO_STORE)


@router.get("/payroll/settlement-estimate", response_model=dict[str, Any])
async def settlement(employee_code: str, last_working_day: date | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.estimate_settlement(ctx, employee_code, last_working_day)


@router.get("/payslips/{year}/{month}", response_model=Slip)
async def payslip(year: int, month: int, employee_code: str | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.get_slip(ctx, year, month, employee_code)


@router.get("/payslips/{year}/{month}/pdf")
async def payslip_pdf(year: int, month: int, employee_code: str | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    data = slip.render(await service.get_slip(ctx, year, month, employee_code))
    return Response(data, media_type="application/pdf", headers={**_NO_STORE, "Content-Disposition": f'inline; filename="payslip-{year}-{month:02d}.pdf"'})
