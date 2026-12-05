"""Dependants, claims (with receipts) and staff loans. Thin: schema in, one service call, response out."""
from fastapi import APIRouter, Depends, Request, Response
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx, read_capped
from hr_agent.core import storage
from hr_agent.modules.benefits import plans, service
from hr_agent.modules.benefits.schemas import (
    ClaimIn,
    ClaimOut,
    ClaimSent,
    DependantIn,
    DependantOut,
    DependantPending,
    EnrolIn,
    EnrolmentOut,
    EnrolmentSent,
    LeavePlanIn,
    LoanIn,
    LoanOut,
    LoanSent,
    MyBenefits,
    MyLoans,
    MyPlans,
    PlanIn,
    PlanOut,
    Provision,
    VerifyIn,
    WindowIn,
    WindowOut,
)
from hr_agent.modules.payroll import gratuity, loans

router = APIRouter(prefix="/api/v1", tags=["benefits"])
MEDIA = {"pdf": "application/pdf", "png": "image/png", "jpg": "image/jpeg"}


@router.get("/benefits/me", response_model=MyBenefits)
async def my_benefits(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.mine(ctx)


@router.post("/benefits/dependants", response_model=DependantOut, status_code=201)
async def add_dependant(body: DependantIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.add_dependant(ctx, body.full_name, body.relation, body.birth_date)


@router.delete("/benefits/dependants/{dependant_id}")
async def remove_dependant(dependant_id: int, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await service.remove_dependant(ctx, dependant_id)


@router.get("/benefits/dependants/pending", response_model=list[DependantPending])
async def dependants_to_verify(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.dependants_to_verify(ctx)


@router.post("/benefits/dependants/{dependant_id}/verify")
async def verify_dependant(dependant_id: int, body: VerifyIn, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await service.verify_dependant(ctx, dependant_id, body.verified)


@router.post("/claims", response_model=ClaimSent, status_code=201)
async def submit_claim(request: Request, ctx: HRRequestContext = Depends(current_ctx)):
    """JSON body (`ClaimIn`), the receipt base64 encoded; the size is capped before parsing."""
    raw = await read_capped(request, storage.MAX_BYTES * 4 // 3 + 2048)
    try:
        b = ClaimIn.model_validate_json(raw)
    except ValidationError as e:
        raise RequestValidationError(e.errors(include_url=False, include_input=False)) from None
    return await service.submit(ctx, b.kind, b.category, b.spent_on, b.amount, b.description, b.dependant_id, b.receipt)


@router.post("/claims/{claim_id}/cancel")
async def cancel_claim(claim_id: int, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await service.cancel(ctx, claim_id)


@router.get("/claims", response_model=list[ClaimOut])
async def list_claims(status: str | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.listing(ctx, status)


@router.get("/claims/{claim_id}/receipt")
async def claim_receipt(claim_id: int, ctx: HRRequestContext = Depends(current_ctx)) -> Response:
    data, name = await service.receipt(ctx, claim_id)
    return Response(data, media_type=MEDIA[name.rsplit(".", 1)[1]], headers={"Content-Disposition": f'attachment; filename="{name}"',
                                                                            "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


@router.get("/loans/me", response_model=MyLoans)
async def my_loans(ctx: HRRequestContext = Depends(current_ctx)):
    return await loans.mine(ctx)


@router.post("/loans", response_model=LoanSent, status_code=201)
async def ask_loan(body: LoanIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await loans.request(ctx, body.amount, body.months, body.reason)


@router.post("/loans/{loan_id}/cancel")
async def cancel_loan(loan_id: int, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await loans.cancel(ctx, loan_id)


@router.get("/loans", response_model=list[LoanOut])
async def list_loans(ctx: HRRequestContext = Depends(current_ctx)):
    return await loans.listing(ctx)


@router.get("/benefits/plans/me", response_model=MyPlans)
async def my_plans(ctx: HRRequestContext = Depends(current_ctx)):
    return await plans.mine(ctx)


@router.get("/benefits/plans", response_model=list[PlanOut])
async def all_plans(ctx: HRRequestContext = Depends(current_ctx)):
    return await plans.plans(ctx)


@router.post("/benefits/plans", response_model=PlanOut, status_code=201)
async def add_plan(body: PlanIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await plans.add_plan(ctx, body.name, body.kind, body.employee_share, body.allowance, body.description)


@router.post("/benefits/plans/{plan_id}/close")
async def close_plan(plan_id: int, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await plans.close_plan(ctx, plan_id)


@router.post("/benefits/windows", status_code=201)
async def open_window(body: WindowIn, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await plans.open_window(ctx, body.opens_on, body.closes_on)


@router.get("/benefits/windows", response_model=list[WindowOut])
async def windows(ctx: HRRequestContext = Depends(current_ctx)):
    return await plans.windows(ctx)


@router.post("/benefits/windows/{window_id}/close", response_model=WindowOut)
async def close_window(window_id: int, ctx: HRRequestContext = Depends(current_ctx)):
    return await plans.close_window(ctx, window_id)


@router.post("/benefits/enrolments", response_model=EnrolmentSent, status_code=201)
async def enrol(body: EnrolIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await plans.enrol(ctx, body.plan_id, body.dependant_ids, [n.model_dump() for n in body.nominees], body.life_event)


@router.post("/benefits/enrolments/leave", response_model=EnrolmentSent, status_code=201)
async def leave_plan(body: LeavePlanIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await plans.leave_plan(ctx, body.plan_id, body.life_event)


@router.post("/benefits/enrolments/{enrolment_id}/cancel")
async def cancel_enrolment(enrolment_id: int, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await plans.cancel(ctx, enrolment_id)


@router.get("/benefits/enrolments", response_model=list[EnrolmentOut])
async def enrolments(plan_id: int | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    return await plans.listing(ctx, plan_id)


@router.get("/payroll/gratuity-provision", response_model=Provision)
async def gratuity_provision(year: int, month: int, response: Response, ctx: HRRequestContext = Depends(current_ctx)):
    """Read-only: what everyone employed at the month end would be owed in gratuity, against the month before."""
    response.headers.update({"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})
    return await gratuity.provision(ctx, year, month)
