"""E-signature: my requests, read the file, get a code, sign; evidence for the signer and HR. Thin: one service call each."""
from fastapi import APIRouter, Depends, Request, Response

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx
from hr_agent.modules.signatures import service
from hr_agent.modules.signatures.schemas import CodeSent, Evidence, SignatureOut, SignatureRow, Signed, SignIn

router = APIRouter(prefix="/api/v1", tags=["signatures"])
_NO_STORE = {"Cache-Control": "no-store"}


@router.get("/signatures", response_model=list[SignatureRow])
async def listing(status: str | None = None, kind: str | None = None, employee_code: str | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.listing(ctx, status, kind, employee_code)


@router.get("/signatures/me", response_model=list[SignatureOut])
async def mine(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.mine(ctx)


@router.get("/signatures/{rid}/file")
async def file(rid: int, ctx: HRRequestContext = Depends(current_ctx)) -> Response:
    data, _title = await service.file(ctx, rid)
    pdf = data[:4] == b"%PDF"  # letters are PDFs; a policy may be a Word file
    return Response(data, media_type="application/pdf" if pdf else "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    headers={**_NO_STORE, "Content-Disposition": f'{"inline" if pdf else "attachment"}; filename="sign-{rid}.{"pdf" if pdf else "docx"}"'})


@router.post("/signatures/{rid}/code", response_model=CodeSent)
async def send_code(rid: int, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.send_code(ctx, rid)


@router.post("/signatures/{rid}/sign", response_model=Signed)
async def sign(rid: int, body: SignIn, request: Request, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.sign(ctx, rid, body.full_name, body.code, request.client.host if request.client else None)


@router.get("/signatures/{rid}/evidence", response_model=Evidence)
async def evidence(rid: int, response: Response, ctx: HRRequestContext = Depends(current_ctx)):
    response.headers.update(_NO_STORE)
    return await service.evidence(ctx, rid)
