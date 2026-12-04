"""Payroll endpoints for people. The run steps (prepare, validate, send for approval, hand off) exist only here: the assistant can preview and check, never run payroll.
Slips are personal data: no caching, and an employee can only ever fetch their own."""
from datetime import date

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import PlainTextResponse, Response

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx, read_capped
from hr_agent.modules.payroll import adjustments, compensation, encashment, fund, payments, policy, service, settlement, slip, statutory, tax, wppf
from hr_agent.modules.payroll.policy import Policy
from hr_agent.modules.payroll.schemas import (
    AdjustmentIn,
    AdjustmentProposed,
    AdjustmentRow,
    BonusIn,
    BonusOut,
    DiscrepancyReport,
    EncashmentIn,
    EncashmentOut,
    PaymentDetailsOut,
    PaymentDetailsProposed,
    PaymentFileIn,
    PaymentFileRequested,
    PaymentFileRow,
    Period,
    PfReturnIn,
    PfReturnProposed,
    PfReturnRow,
    PolicyOut,
    PolicySaved,
    PreviewOut,
    ProvidentFundOut,
    ReconcileOut,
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
    WppfIn,
    WppfRow,
    WppfShare,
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


@router.get("/payroll/leave-encashment", response_model=EncashmentOut)
async def leave_encashment(year: int, response: Response, ctx: HRRequestContext = Depends(current_ctx)):
    """Read-only: each person's encashable days and amount for a closed leave year."""
    response.headers.update(_NO_STORE)
    return await encashment.calculate(ctx, year)


@router.post("/payroll/leave-encashment", status_code=201, response_model=AdjustmentProposed)
async def send_leave_encashment(body: EncashmentIn, ctx: HRRequestContext = Depends(current_ctx)):
    """Sends the lines as one adjustment for a draft month; the HR manager approves it."""
    return await encashment.send(ctx, body.year, body.pay_year, body.pay_month)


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


@router.post("/payroll/pf-returns", status_code=201, response_model=PfReturnProposed)
async def propose_pf_return(body: PfReturnIn, ctx: HRRequestContext = Depends(current_ctx)):
    """Sends the year's return to an HR manager; it is credited only once approved."""
    return await fund.propose_return(ctx, body.fund_year, body.rate)


def _file(name: str, data: bytes | str, media: str, inline: bool = False) -> Response:
    return Response(data, media_type=media, headers={**_NO_STORE, "Content-Disposition": f'{"inline" if inline else "attachment"}; filename="{name}"'})


@router.get("/payroll/payment-details/{code}", response_model=PaymentDetailsOut)
async def payment_details(code: str, response: Response, ctx: HRRequestContext = Depends(current_ctx)):
    """How the person is paid; account and wallet numbers to the last four."""
    response.headers.update(_NO_STORE)
    return await payments.view(ctx, code)


@router.post("/payroll/payment-details/{code}", status_code=201, response_model=PaymentDetailsProposed)
async def change_payment_details(code: str, body: payments.DetailsIn, ctx: HRRequestContext = Depends(current_ctx)):
    """A change is a request for the HR manager; nothing changes until it is approved."""
    return await payments.propose_change(ctx, code, body)


@router.get("/payroll/payment-files", response_model=list[PaymentFileRow])
async def payment_files(year: int, month: int, ctx: HRRequestContext = Depends(current_ctx)):
    return await payments.files(ctx, year, month)


@router.post("/payroll/payment-files", status_code=201, response_model=PaymentFileRequested)
async def request_payment_file(body: PaymentFileIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await payments.request_file(ctx, body.year, body.month, body.kind)


@router.get("/payroll/payment-files/{file_id}/download")
async def download_payment_file(file_id: int, ctx: HRRequestContext = Depends(current_ctx)):
    """Once, by the requester, after approval."""
    name, data = await payments.download(ctx, file_id)
    return _file(name, data, "text/csv")


@router.get("/payroll/tax-certificates/{tax_year}/{code}")
async def tax_certificate(tax_year: str, code: str, ctx: HRRequestContext = Depends(current_ctx)):
    name, data = await statutory.certificate(ctx, tax_year, code)
    return _file(name, data, "application/pdf", inline=True)


@router.get("/payroll/tax-statement")
async def tax_statement(tax_year: str, month: int | None = Query(default=None, ge=1, le=12), ctx: HRRequestContext = Depends(current_ctx)):
    name, data = await statutory.statement(ctx, tax_year, month)
    return _file(name, data, "text/csv")


@router.get("/payroll/journal")
async def journal(year: int, month: int, ctx: HRRequestContext = Depends(current_ctx)):
    name, data = await statutory.journal(ctx, year, month)
    return _file(name, data, "text/csv")


@router.post("/payroll/reconcile", response_model=ReconcileOut)
async def reconcile(request: Request, year: int, month: int, tolerance: int = 0, ctx: HRRequestContext = Depends(current_ctx)):
    """Body is the old payroll's CSV (Content-Type: text/csv): employee_code and any of gross, tax, net_pay... Nothing is stored."""
    return await statutory.reconcile(ctx, year, month, await read_capped(request, statutory.MAX_UPLOAD), tolerance)


@router.get("/payroll/wppf", response_model=list[WppfRow])
async def wppf_years(ctx: HRRequestContext = Depends(current_ctx)):
    return await wppf.listing(ctx)


@router.post("/payroll/wppf", status_code=201, response_model=WppfRow)
async def propose_wppf(body: WppfIn, ctx: HRRequestContext = Depends(current_ctx)):
    """Sends the year's fund to an HR manager; shares are recorded only once approved. Nothing is paid here."""
    return await wppf.propose(ctx, body.fund_year, body.net_profit)


@router.get("/payroll/wppf/{wppf_id}/shares", response_model=list[WppfShare])
async def wppf_shares(wppf_id: int, response: Response, ctx: HRRequestContext = Depends(current_ctx)):
    response.headers.update(_NO_STORE)
    return await wppf.shares(ctx, wppf_id)


@router.get("/payslips/me/tax-certificate/{tax_year}")
async def my_tax_certificate(tax_year: str, ctx: HRRequestContext = Depends(current_ctx)):
    name, data = await statutory.certificate(ctx, tax_year)
    return _file(name, data, "application/pdf", inline=True)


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
