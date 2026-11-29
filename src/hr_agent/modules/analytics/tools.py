"""Agent tools for analytics. Read-only: aggregates from curated views and generated reports; the assistant never sees individual records."""
from langchain.tools import ToolRuntime, tool

from hr_agent.agents.context import HRRequestContext
from hr_agent.agents.toolkit import guarded
from hr_agent.modules.analytics import catalog, jobs, service


@tool
@guarded
async def list_analytics_views(runtime: ToolRuntime[HRRequestContext]) -> list[dict]:
    """The analytics views the signed-in user may query: name, description and columns. Aggregates only; small groups are hidden."""
    return catalog.describe(runtime.context)


@tool
@guarded
async def execute_readonly_sql(sql: str, runtime: ToolRuntime[HRRequestContext]) -> dict:
    """Run ONE read-only SELECT on the analytics views (PostgreSQL syntax, views from list_analytics_views only). At most 500 rows; 5 second limit.
    A query that is not a plain SELECT on an allowed view is refused with the reason."""
    return await service.run_sql(runtime.context, sql)


@tool
@guarded
async def start_monthly_report(runtime: ToolRuntime[HRRequestContext], month: str | None = None) -> dict:
    """Start the monthly HR report (HTML and PDF) for a month 'YYYY-MM' (default: last full month) as a background job. Returns a job_id at once; the report is NOT ready yet.
    Use get_report_status to read the result. Sections depend on the user's role. The report holds aggregates only."""
    return await jobs.start(runtime.context, month)


@tool
@guarded
async def get_report_status(job_id: int, runtime: ToolRuntime[HRRequestContext]) -> dict:
    """Status of a report job started by the signed-in user: queued, running, done or failed. When done it holds the download links, headline numbers and highlights."""
    return await jobs.status(runtime.context, job_id)
