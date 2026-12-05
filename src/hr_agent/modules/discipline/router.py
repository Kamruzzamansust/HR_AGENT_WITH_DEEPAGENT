"""Disciplinary cases: HR managers and the assigned enquiry officer work the file; the person sees and answers their own charge; a line
manager reports a direct report. Thin: one service call each. Case reads are `no-store`."""
from fastapi import APIRouter, Depends, Response

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx
from hr_agent.modules.discipline import service
from hr_agent.modules.discipline.schemas import (
    AppealDecisionIn,
    AppealIn,
    AssignIn,
    CaseFile,
    CaseRow,
    ChargeIn,
    CloseIn,
    DecideIn,
    HearingIn,
    MyCase,
    MyReport,
    PolicyIn,
    ReplyIn,
    ReportIn,
    ReportText,
    SuspendIn,
)

router = APIRouter(prefix="/api/v1", tags=["discipline"])
_NO_STORE = {"Cache-Control": "no-store"}


@router.get("/discipline/policy", response_model=PolicyIn)
async def get_policy(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.get_policy(ctx)


@router.put("/discipline/policy", response_model=PolicyIn)
async def set_policy(body: PolicyIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.set_policy(ctx, **body.model_dump())


@router.post("/discipline/reports", status_code=201)
async def report(body: ReportIn, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await service.report(ctx, body.employee_code, body.allegation)


@router.get("/discipline/reports/mine", response_model=list[MyReport])
async def my_reports(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.my_reports(ctx)


@router.post("/discipline/cases", status_code=201)
async def open_case(body: ReportIn, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await service.open_case(ctx, body.employee_code, body.allegation)


@router.get("/discipline/cases", response_model=list[CaseRow])
async def cases(response: Response, ctx: HRRequestContext = Depends(current_ctx)):
    response.headers.update(_NO_STORE)
    return await service.cases(ctx)


@router.get("/discipline/cases/{cid}", response_model=CaseFile)
async def case(cid: int, response: Response, ctx: HRRequestContext = Depends(current_ctx)):
    response.headers.update(_NO_STORE)
    return await service.case(ctx, cid)


@router.post("/discipline/cases/{cid}/assign")
async def assign(cid: int, body: AssignIn, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await service.assign(ctx, cid, body.officer_code)


@router.post("/discipline/cases/{cid}/charge")
async def charge(cid: int, body: ChargeIn, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await service.charge(ctx, cid, body.charge_text, body.reply_days)


@router.post("/discipline/cases/{cid}/suspend")
async def suspend(cid: int, body: SuspendIn, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await service.suspend(ctx, cid, body.start, body.days)


@router.post("/discipline/cases/{cid}/lift-suspension")
async def lift_suspension(cid: int, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await service.lift_suspension(ctx, cid)


@router.post("/discipline/cases/{cid}/hearing")
async def hearing(cid: int, body: HearingIn, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await service.schedule_hearing(ctx, cid, body.at, body.place)


@router.post("/discipline/cases/{cid}/report")
async def file_report(cid: int, body: ReportText, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await service.file_report(ctx, cid, body.report_text)


@router.post("/discipline/cases/{cid}/decide")
async def decide(cid: int, body: DecideIn, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await service.decide(ctx, cid, body.outcome, body.note, body.last_working_day, body.penalty_days, body.new_designation, body.new_gross,
                                body.effective_date, body.hold_months)


@router.post("/discipline/cases/{cid}/appeal-decision")
async def decide_appeal(cid: int, body: AppealDecisionIn, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await service.decide_appeal(ctx, cid, body.result, body.note, body.new_outcome)


@router.post("/discipline/cases/{cid}/close")
async def close(cid: int, body: CloseIn, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await service.close(ctx, cid, body.reason)


@router.get("/discipline/cases/{cid}/notice")
async def notice(cid: int, ctx: HRRequestContext = Depends(current_ctx)) -> Response:
    data, _ = await service.charge_file(ctx, cid)
    return Response(data, media_type="application/pdf", headers={**_NO_STORE, "Content-Disposition": f'inline; filename="notice-{cid}.pdf"'})


@router.get("/discipline/me", response_model=list[MyCase])
async def mine(response: Response, ctx: HRRequestContext = Depends(current_ctx)):
    response.headers.update(_NO_STORE)
    return await service.mine(ctx)


@router.post("/discipline/me/{cid}/reply")
async def reply(cid: int, body: ReplyIn, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await service.reply(ctx, cid, body.reply_text)


@router.post("/discipline/me/{cid}/appeal")
async def appeal(cid: int, body: AppealIn, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await service.appeal(ctx, cid, body.grounds)
