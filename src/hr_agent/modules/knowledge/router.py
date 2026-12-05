"""The policy library and HR letters for people. The assistant keeps its own search and letter tools (tools.py)."""
from fastapi import APIRouter, Depends, Request, Response
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx, read_capped
from hr_agent.core import storage
from hr_agent.modules.knowledge import letters, library
from hr_agent.modules.knowledge.schemas import AckRequirement, AckStatus, IndexState, Letter, PolicyRow, PolicyUpload

router = APIRouter(prefix="/api/v1", tags=["knowledge"])


@router.get("/library/documents", response_model=list[PolicyRow])
async def documents(ctx: HRRequestContext = Depends(current_ctx)):
    return await library.list_documents(ctx)


@router.post("/library/documents", status_code=201, response_model=IndexState)
async def upload(request: Request, ctx: HRRequestContext = Depends(current_ctx)):
    """JSON body (`PolicyUpload`) with the PDF or .docx base64 encoded, up to 5 MB. Indexed in the background; active once indexed."""
    raw = await read_capped(request, storage.MAX_BYTES * 4 // 3 + 4096)
    try:
        body = PolicyUpload.model_validate_json(raw)
    except ValidationError as e:
        raise RequestValidationError(e.errors(include_url=False, include_input=False)) from None
    return await library.upload(ctx, body.model_dump(exclude={"file"}), body.file)


@router.get("/library/documents/{doc_id}/file")
async def document_file(doc_id: int, ctx: HRRequestContext = Depends(current_ctx)):
    data, mime, name = await library.document_file(ctx, doc_id)
    return Response(data, media_type=mime, headers={"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


@router.post("/library/documents/{doc_id}/reindex", response_model=IndexState)
async def reindex(doc_id: int, ctx: HRRequestContext = Depends(current_ctx)):
    return await library.reindex(ctx, doc_id)


@router.post("/library/documents/{doc_id}/retire")
async def retire(doc_id: int, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await library.retire(ctx, doc_id)


@router.post("/library/documents/{doc_id}/ack")
async def acknowledge(doc_id: int, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    """I have read this version."""
    return await library.acknowledge(ctx, doc_id)


@router.patch("/library/documents/{doc_id}")
async def require_ack(doc_id: int, body: AckRequirement, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await library.set_requires_ack(ctx, doc_id, body.requires_ack, body.due_on, body.signature)


@router.post("/library/documents/{doc_id}/sign")
async def sign_request(doc_id: int, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    """My signature request for a policy that asks for an e-signature (then sign it under /signatures)."""
    return await library.sign_request(ctx, doc_id)


@router.get("/library/documents/{doc_id}/acks", response_model=AckStatus)
async def acks(doc_id: int, ctx: HRRequestContext = Depends(current_ctx)):
    return await library.ack_status(ctx, doc_id)


@router.get("/letters/employment-verification", response_model=Letter)
async def employment_verification(response: Response, employee_code: str | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    """Your own letter, or (HR) anyone's. A draft until HR signs it; it never contains pay."""
    response.headers["Cache-Control"] = "no-store"
    return await letters.verification_letter(ctx, employee_code)
