"""Letter templates and letters. Thin: schema in, one service call, response out."""
from fastapi import APIRouter, Depends, Response

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx
from hr_agent.modules.letters import service
from hr_agent.modules.letters.schemas import LetterIn, LetterOut, LetterSent, Preview, TemplateIn, TemplateOut

router = APIRouter(prefix="/api/v1", tags=["letters"])


@router.get("/letters/templates", response_model=list[TemplateOut])
async def templates(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.templates(ctx)


@router.post("/letters/templates", response_model=TemplateOut, status_code=201)
async def save_template(body: TemplateIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.save_template(ctx, body.key, body.name, body.body, [f.model_dump() for f in body.fields], body.requires_signature)


@router.post("/letters/templates/starters")
async def starters(ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await service.load_starters(ctx)


@router.post("/letters/templates/{key}/retire")
async def retire(key: str, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await service.retire_template(ctx, key)


@router.post("/letters/preview", response_model=Preview)
async def preview(body: LetterIn, response: Response, ctx: HRRequestContext = Depends(current_ctx)):
    response.headers["Cache-Control"] = "no-store"
    return await service.preview(ctx, body.template_id, body.employee_code, body.fields)


@router.post("/letters", response_model=LetterSent, status_code=201)
async def draft(body: LetterIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.draft(ctx, body.template_id, body.employee_code, body.fields)


@router.get("/letters", response_model=list[LetterOut])
async def listing(status: str | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.listing(ctx, status)


@router.get("/letters/me", response_model=list[LetterOut])
async def mine(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.mine(ctx)


@router.post("/letters/{letter_id}/cancel")
async def cancel(letter_id: int, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await service.cancel(ctx, letter_id)


@router.get("/letters/{letter_id}/file")
async def file(letter_id: int, ctx: HRRequestContext = Depends(current_ctx)) -> Response:
    data, name = await service.file(ctx, letter_id)
    return Response(data, media_type="application/pdf", headers={"Cache-Control": "no-store", "Content-Disposition": f'inline; filename="{name}"'})
