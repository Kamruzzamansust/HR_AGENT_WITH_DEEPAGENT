"""Map LangGraph stream chunks to SSE events (plan §7.2)."""
import json
import logging

from langchain_core.messages import AIMessageChunk

from hr_agent.core.trace import AgentTrace

log = logging.getLogger(__name__)


def event(name: str, data) -> str:
    return f"event: {name}\ndata: {json.dumps(data, default=str)}\n\n"


def text_of(chunk) -> str:
    c = chunk.content
    if isinstance(c, str):
        return c
    return "".join(b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text")


async def stream_events(agent, agent_input, *, config, context):
    """Yield SSE strings. Tokens come only from the main agent (namespace == ())."""
    trace = next((c for c in config.get("callbacks", []) if isinstance(c, AgentTrace)), None)
    try:
        async for ns, mode, data in agent.astream(agent_input, config=config, context=context, stream_mode=["messages", "updates"], subgraphs=True):
            if mode == "messages":
                msg, _meta = data
                if not ns and isinstance(msg, AIMessageChunk) and (t := text_of(msg)):
                    yield event("token", {"text": t})
            elif mode == "updates" and isinstance(data, dict):
                if "__interrupt__" in data:
                    if trace:
                        trace.finish("waiting for your confirmation")
                    yield event("confirm_required", {"interrupts": [getattr(i, "value", i) for i in data["__interrupt__"]]})
                elif ns:
                    yield event("status", {"agent": ns[0].split(":")[0], "step": list(data)[:1]})
    except Exception as exc:  # surface a clean error to the user; the stack trace goes to the server log only
        log.exception("chat stream failed")
        if trace:
            trace.finish("error")
        busy = "RateLimit" in type(exc).__name__ or "ResourceExhausted" in type(exc).__name__
        yield event("error", {"message": "The AI model is busy (its rate limit was reached). Wait a few seconds and send the message again." if busy else "The assistant hit an error.",
                              "type": type(exc).__name__})
        return
    if trace and not trace.finished:
        trace.finish("done")
    yield event("done", {})
