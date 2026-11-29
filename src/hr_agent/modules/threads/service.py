"""Chat threads: ownership, listing and state. A thread belongs to one user and one role."""
import re
import uuid

from sqlalchemy import select, update

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import db
from hr_agent.core.errors import Invalid, NotFound
from hr_agent.modules.audit import service as audit
from hr_agent.modules.threads.models import Thread


async def get_owned(thread_id: str, ctx: HRRequestContext) -> Thread:
    async with db.session() as s:
        t = await s.get(Thread, thread_id)
    if not t or t.owner_user_id != int(ctx.user_id) or t.role != ctx.role:
        raise NotFound("Thread not found")  # 404, not 403: do not reveal other users' or prior-role threads
    return t


async def create(ctx: HRRequestContext) -> str:
    tid = str(uuid.uuid4())
    async with db.session() as s, s.begin():
        s.add(Thread(id=tid, owner_user_id=int(ctx.user_id), role=ctx.role))
    await audit.record(ctx, "thread.create", target=tid)
    return tid


async def list_for(ctx: HRRequestContext) -> list[dict]:
    async with db.session() as s:
        rows = (await s.execute(select(Thread).where(Thread.owner_user_id == int(ctx.user_id), Thread.role == ctx.role)
                                .order_by(Thread.created_at.desc()))).scalars().all()
    return [{"thread_id": t.id, "title": t.title, "created_at": t.created_at} for t in rows]


async def state(agent, thread_id: str) -> dict:
    st = await agent.aget_state({"configurable": {"thread_id": thread_id}})
    msgs = [{"role": m.type, "content": m.content if isinstance(m.content, str) else str(m.content)}
            for m in st.values.get("messages", []) if m.type in ("human", "ai")]
    return {"messages": [m for m in msgs if m["content"]], "pending_confirmation": bool(st.interrupts)}


def make_title(message: str) -> str:
    """Sidebar title from the first message: one line, long digit runs (card, phone, ID numbers) hidden, 50 characters."""
    t = re.sub(r"\d{6,}", "…", " ".join(message.split()))
    return t if len(t) <= 50 else t[:49].rstrip() + "…"


async def record_message(ctx: HRRequestContext, thread_id: str, message: str) -> None:
    async with db.session() as s, s.begin():  # only the first message names the thread
        await s.execute(update(Thread).where(Thread.id == thread_id, Thread.title == "New chat").values(title=make_title(message) or "New chat"))
    await audit.record(ctx, "chat.message", target=thread_id)


async def record_resume(ctx: HRRequestContext, thread_id: str, decisions: list[dict]) -> None:
    if not decisions:
        raise Invalid("At least one decision is required")
    await audit.record(ctx, "chat.resume", target=thread_id, meta={"decisions": [d["type"] for d in decisions]})
