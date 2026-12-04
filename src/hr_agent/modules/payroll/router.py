"""Payroll endpoints for people. The run steps (prepare, validate, send for approval, hand off) exist only here: the assistant can preview and check, never run payroll.
Slips are personal data: no caching, and an employee can only ever fetch their own."""
from datetime import date

from fastapi import APIRouter, Depends
from fastapi.responses import PlainTextResponse, Response

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx
from hr_agent.modules.payroll import adjustments, compensation, fund, policy, service, settlement, slip, tax
from hr_agent.modules.payroll.policy import Policy
from hr_agent.modules.payroll.schemas import (
    AdjustmentIn,
    AdjustmentProposed,
    AdjustmentRow,
    BonusIn,
    BonusOut,
    DiscrepancyReport,
    Period,
    PfReturnIn,
    PfReturnRow,
    PolicyOut,
    PolicySaved,
    PreviewOut,
    ProvidentFundOut,
    RevisionIn,
    RevisionOut,
    RunStep,
    RunSummary,
    SalaryView,
    SettlementIn,
    SettlementOut,
    SettlementProposed,
    SettlementRow,
    Slip,
    SlipRow,
    Submitted,
    TaxProfileRow,
    TaxProjection,
    TaxYearRow,
    TaxYearSaved,
)

router = APIRouter(prefix="/api/v1", tags=["payroll"])
_NO_STORE = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}


@router.get("/payroll/runs", response_model=list[RunSummary])
async def runs(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.list_runs(ctx)


@router.get("/payroll/preview", response_model=PreviewOut)
async def preview(year: int, month: int, response: Response, employee_code: str | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    response.headers.update(_NO_STORE)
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
    return PlainTextResponse(await service.export_csv(ctx, year, month), media_type="text/csv",
                             headers={**_NO_STORE, "Content-Disposition": f'attachment; filename="payroll-{year}-{month:02d}.csv"'})


@router.get("/payroll/settlement-estimate", response_model=SettlementOut)
async def settlement_estimate(employee_code: str, response: Response, separation_type: str | None = None, last_working_day: date | None = None,
                              ctx: HRRequestContext = Depends(current_ctx)):
    response.headers.update(_NO_STORE)
    return await service.estimate_settlement(ctx, employee_code, last_working_day, separation_type)


@router.get("/payroll/settlements", response_model=list[SettlementRow])
async def settlements(response: Response, ctx: HRRequestContext = Depends(current_ctx)):
    response.headers.update(_NO_STORE)
    return await settlement.listing(ctx)


@router.post("/payroll/settlements", status_code=201, response_model=SettlementProposed)
async def propose_settlement(body: SettlementIn, ctx: HRRequestContext = Depends(current_ctx)):
    """Sends the statement to the HR manager. Approval fixes it for Finance; nothing is paid here."""
    return await settlement.propose(ctx, body.employee_code, body.separation_type, body.last_working_day)


@router.get("/payroll/policy", response_model=PolicyOut)
async def get_policy(ctx: HRRequestContext = Depends(current_ctx)):
    return await policy.read(ctx)


@router.put("/payroll/policy", response_model=PolicySaved)
async def save_policy(body: Policy, ctx: HRRequestContext = Depends(current_ctx)):
    return await policy.save(ctx, body)


@router.get("/payroll/adjustments", response_model=list[AdjustmentRow])
async def list_adjustments(year: int, month: int, response: Response, ctx: HRRequestContext = Depends(current_ctx)):
    response.headers.update(_NO_STORE)
    return await adjustments.listing(ctx, year, month)


@router.post("/payroll/adjustments", status_code=201, response_model=AdjustmentProposed)
async def propose_adjustment(body: AdjustmentIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await adjustments.propose(ctx, body.year, body.month, body.kind, body.note, [(x.employee_code, x.amount) for x in body.lines])


@router.get("/payroll/policy/presets/{name}")
async def policy_preset(name: str, ctx: HRRequestContext = Depends(current_ctx)):
    return policy.read_preset(ctx, name)


@router.post("/payroll/bonuses/calculate", response_model=BonusOut)
async def calculate_bonus(body: BonusIn, response: Response, ctx: HRRequestContext = Depends(current_ctx)):
    """Read-only: works out each person's bonus under the pay policy. Sending it is a separate adjustment request."""
    response.headers.update(_NO_STORE)
    return await adjustments.bonus_lines(ctx, body.year, body.month, body.kind, body.pool)


@router.get("/payroll/tax-years", response_model=list[TaxYearRow])
async def tax_years(ctx: HRRequestContext = Depends(current_ctx)):
    return await tax.list_years(ctx)


@router.put("/payroll/tax-years/{code}", response_model=TaxYearSaved)
async def save_tax_year(code: str, body: tax.TaxYearIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await tax.save_year(ctx, code, body)


@router.get("/payroll/tax-profiles", response_model=list[TaxProfileRow])
async def tax_profiles(tax_year: str, response: Response, ctx: HRRequestContext = Depends(current_ctx)):
    response.headers.update(_NO_STORE)
    return await tax.list_profiles(ctx, tax_year)


@router.put("/payroll/tax-profiles/{code}/{tax_year}", response_model=TaxProfileRow)
async def save_tax_profile(code: str, tax_year: str, body: tax.ProfileIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await tax.save_profile(ctx, code, tax_year, body)


@router.get("/payroll/pf-returns", response_model=list[PfReturnRow])
async def pf_returns(ctx: HRRequestContext = Depends(current_ctx)):
    return await fund.returns(ctx)


@router.post("/payroll/pf-returns", status_code=201, response_model=PfReturnRow)
async def credit_pf_return(body: PfReturnIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await fund.credit_year(ctx, body.fund_year, body.rate)


@router.get("/payslips/me/tax", response_model=TaxProjection)
async def my_tax(response: Response, ctx: HRRequestContext = Depends(current_ctx)):
    response.headers.update(_NO_STORE)
    return await tax.my_projection(ctx)


@router.get("/payslips/me/provident-fund", response_model=ProvidentFundOut)
async def my_provident_fund(response: Response, ctx: HRRequestContext = Depends(current_ctx)):
    response.headers.update(_NO_STORE)
    return await service.my_provident_fund(ctx)


@router.get("/payslips/me", response_model=list[SlipRow])
async def my_payslips(response: Response, ctx: HRRequestContext = Depends(current_ctx)):
    response.headers.update(_NO_STORE)
    return await service.my_payslips(ctx)


@router.get("/compensation/{code}", response_model=SalaryView)
async def salary(code: str, response: Response, ctx: HRRequestContext = Depends(current_ctx)):
    """Pay for the payroll officer and the HR manager. Every view is audited."""
    response.headers.update(_NO_STORE)
    return await compensation.salary(ctx, code)


@router.post("/compensation/{code}/revisions", status_code=201, response_model=RevisionOut)
async def propose_revision(code: str, body: RevisionIn, ctx: HRRequestContext = Depends(current_ctx)):
    """Creates an approval request for the HR manager (for an HR manager: their reporting manager); pay changes only when it is approved."""
    return await compensation.propose_revision(ctx, code, body.new_gross, body.effective_date, body.reason)


@router.get("/payslips/{year}/{month}", response_model=Slip)
async def payslip(year: int, month: int, response: Response, employee_code: str | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    response.headers.update(_NO_STORE)
    return await service.get_slip(ctx, year, month, employee_code)


@router.get("/payslips/{year}/{month}/pdf")
async def payslip_pdf(year: int, month: int, employee_code: str | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    data = slip.render(await service.get_slip(ctx, year, month, employee_code))
    return Response(data, media_type="application/pdf", headers={**_NO_STORE, "Content-Disposition": f'inline; filename="payslip-{year}-{month:02d}.pdf"'})
