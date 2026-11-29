import hashlib
import json
import re

from langchain.agents.middleware import AgentMiddleware, ModelCallLimitMiddleware, ModelFallbackMiddleware, ToolCallLimitMiddleware
from langchain_core.messages import ToolMessage

from hr_agent.core import observability
from hr_agent.modules.audit import service as audit

_FAKE_PII = re.compile(r"\[FAKE-(?:NID|TIN|ACCT)-", re.I)


def _contains_sensitive_data(text: str) -> bool:
    return bool(text) and (observability.mask(text) != text or bool(_FAKE_PII.search(text)))


class PIIGuardMiddleware(AgentMiddleware):
    """Block sensitive personal/financial data or secrets from being written to /memories/** (plan §4)."""

    async def awrap_tool_call(self, request, handler):
        name = request.tool_call["name"]
        if name in ("write_file", "edit_file"):
            args = request.tool_call.get("args") or {}
            path = str(args.get("file_path") or args.get("path") or "")
            if path.startswith("/memories/"):
                payload = " ".join(str(args.get(k, "")) for k in ("content", "new_string"))
                if _contains_sensitive_data(payload):
                    await audit.record(request.runtime.context, f"tool:{name}", target=path[:80], status="blocked",
                                       meta={"reason": "pii_in_memory"})
                    return ToolMessage(
                        content="Blocked: do not store NID, TIN, bank account, salary, phone, email, or secrets in /memories/.",
                        tool_call_id=request.tool_call["id"],
                        name=name,
                        status="error",
                    )
        return await handler(request)


class SubagentNameMiddleware(AgentMiddleware):
    """Small models write `workforce_intelligence` for `workforce-intelligence`. The `task` tool would answer "no such subagent" at once and the model gives up,
    so the name is normalised (lower case, `_` -> `-`) before the call. A name that is still unknown is refused by the tool as before."""

    async def awrap_tool_call(self, request, handler):
        call = request.tool_call
        kind = (call.get("args") or {}).get("subagent_type")
        if call["name"] == "task" and isinstance(kind, str):
            request = request.override(tool_call={**call, "args": {**call["args"], "subagent_type": kind.strip().lower().replace("_", "-")}})
        return await handler(request)


class AuditMiddleware(AgentMiddleware):
    """Every tool call is recorded in audit.events. Fails closed: no audit row, no tool result."""

    async def awrap_tool_call(self, request, handler):
        ctx = request.runtime.context
        name = request.tool_call["name"]
        args_hash = hashlib.sha256(json.dumps(request.tool_call.get("args", {}), sort_keys=True, default=str).encode()).hexdigest()[:16]
        try:
            result = await handler(request)
        except Exception as exc:
            await audit.record(ctx, f"tool:{name}", status="error", meta={"args_hash": args_hash, "error": type(exc).__name__})
            raise
        await audit.record(ctx, f"tool:{name}", meta={"args_hash": args_hash})
        return result



MAX_MODEL_CALLS_PER_RUN = 15
MAX_TOOL_CALLS_PER_RUN = 25


def guard_middleware(fallback=None) -> list:
    """Standard stack for the supervisor and every subagent (subagents do NOT inherit the supervisor's middleware)."""
    return [
        SubagentNameMiddleware(),
        PIIGuardMiddleware(),
        AuditMiddleware(),
        ModelCallLimitMiddleware(run_limit=MAX_MODEL_CALLS_PER_RUN, exit_behavior="end"),
        ToolCallLimitMiddleware(run_limit=MAX_TOOL_CALLS_PER_RUN, exit_behavior="end"),
        *([ModelFallbackMiddleware(fallback)] if fallback else []),
    ]
