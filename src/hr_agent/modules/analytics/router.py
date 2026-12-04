"""Analytics and report endpoints for HR analysts. Read-only: every query goes through the SQL guard and the no-login analytics role."""
from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx
from hr_agent.modules.analytics import catalog, jobs, report, service
from hr_agent.modules.analytics.schemas import MonthlyRequest, QueryOut, QueryRequest, ReportJobOut, ReportOut, ViewOut

router = APIRouter(prefix="/api/v1", tags=["analytics"])


@router.get("/analytics/views", response_model=list[ViewOut])
async def views(ctx: HRRequestContext = Depends(current_ctx)):
    return catalog.describe(ctx)


@router.post("/analytics/query", response_model=QueryOut)
async def query(body: QueryRequest, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.run_sql(ctx, body.sql)


@router.post("/reports/monthly", response_model=ReportOut)
async def make_monthly_report(body: MonthlyRequest, ctx: HRRequestContext = Depends(current_ctx)):
    return await report.generate(ctx, body.month)


@router.post("/reports/monthly/jobs", response_model=ReportJobOut, status_code=202)
async def start_monthly_report_job(body: MonthlyRequest, ctx: HRRequestContext = Depends(current_ctx)):
    """Queue the report for the Celery worker and return at once; poll the job, or wait for the in-app notice."""
    return await jobs.start(ctx, body.month)


@router.get("/reports/jobs", response_model=list[ReportJobOut])
async def my_report_jobs(ctx: HRRequestContext = Depends(current_ctx)):
    """The caller's latest report jobs (to find a report again after leaving the page)."""
    return await jobs.recent(ctx)


@router.get("/reports/jobs/{job_id}", response_model=ReportJobOut)
async def report_job_status(job_id: int, ctx: HRRequestContext = Depends(current_ctx)):
    return await jobs.status(ctx, job_id)


@router.get("/reports/monthly/{name}")
async def download_monthly_report(name: str, ctx: HRRequestContext = Depends(current_ctx)):
    path, media_type = await report.open_file(ctx, name)
    return FileResponse(path, media_type=media_type, filename=name, headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})
