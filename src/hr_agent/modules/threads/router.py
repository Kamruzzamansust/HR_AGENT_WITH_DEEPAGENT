"""Chat endpoints. Thin: parse the request, call the thread service, stream the agent's events."""
from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from langgraph.types import Command

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import agent_for, chat_ctx, rate_limited
from hr_agent.core.observability import run_config
from hr_agent.modules.threads import service
from hr_agent.modules.threads.schemas import Message, Resume, ThreadCreated, ThreadItem, ThreadState
from hr_agent.modules.threads.sse import stream_events

router = APIRouter(prefix="/api/v1", tags=["threads"])
SSE = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}


def _sse(gen):
    return StreamingResponse(gen, media_type="text/event-stream", headers=SSE)


@router.post("/threads", status_code=201, response_model=ThreadCreated)
async def create_thread(ctx: HRRequestContext = Depends(chat_ctx)):
    return ThreadCreated(thread_id=await service.create(ctx))


@router.get("/threads", response_model=list[ThreadItem])
async def list_threads(ctx: HRRequestContext = Depends(chat_ctx)):
    return await service.list_for(ctx)


@router.get("/threads/{thread_id}", response_model=ThreadState)
async def thread_state(thread_id: str, request: Request, ctx: HRRequestContext = Depends(chat_ctx)):
    await service.get_owned(thread_id, ctx)
    return await service.state(agent_for(request, ctx), thread_id)


@router.post("/threads/{thread_id}/messages")
async def post_message(thread_id: str, body: Message, request: Request, ctx: HRRequestContext = Depends(rate_limited)):
    await service.get_owned(thread_id, ctx)
    await service.record_message(ctx, thread_id, body.text)
    inp = {"messages": [{"role": "user", "content": body.text}]}
    return _sse(stream_events(agent_for(request, ctx), inp, config=run_config(thread_id, ctx.role), context=ctx))


@router.post("/threads/{thread_id}/resume")
async def resume(thread_id: str, body: Resume, request: Request, ctx: HRRequestContext = Depends(rate_limited)):
    await service.get_owned(thread_id, ctx)
    decisions = [d.model_dump(exclude_none=True) for d in body.decisions]
    await service.record_resume(ctx, thread_id, decisions)
    return _sse(stream_events(agent_for(request, ctx), Command(resume={"decisions": decisions}), config=run_config(thread_id, ctx.role), context=ctx))
