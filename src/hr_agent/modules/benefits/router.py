"""Dependants, claims (with receipts) and staff loans. Thin: schema in, one service call, response out."""
from fastapi import APIRouter, Depends, Request, Response
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx, read_capped
from hr_agent.core import storage
from hr_agent.modules.benefits import service
from hr_agent.modules.benefits.schemas import (
    ClaimIn,
    ClaimOut,
    ClaimSent,
    DependantIn,
    DependantOut,
    DependantPending,
    LoanIn,
    LoanOut,
    LoanSent,
    MyBenefits,
    MyLoans,
    VerifyIn,
)
from hr_agent.modules.payroll import loans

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
