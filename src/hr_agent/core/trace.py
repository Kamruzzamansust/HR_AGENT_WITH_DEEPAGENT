"""Live trace of one chat run in the server terminal: every model call, tool call and specialist hand-off, with timings and token counts.

Switch on with AGENT_TRACE=true. It prints to stderr and never prints what people said or what the assistant answered: model names, tool names,
argument NAMES (a few non-sensitive values such as the specialist's name, the month, or an analytics SELECT), sizes, timings. Errors show the class only.
"""
import sys
import time
from uuid import UUID

from langchain_core.callbacks import BaseCallbackHandler

from hr_agent.core import clock

SHOW = {"subagent_type", "month", "sql", "limit"}  # argument values that are safe to print (no people, no free text)
_C = {"dim": "2", "red": "31", "green": "32", "yellow": "33", "blue": "34", "magenta": "35", "cyan": "36", "bold": "1"}


def _short(text, n=110) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[: n - 1] + "…"


class AgentTrace(BaseCallbackHandler):
    raise_error = False  # a printing problem must never break a chat

    def __init__(self, role: str, thread_id: str, out=None):
        self.out = out or sys.stderr
        self.color = hasattr(self.out, "isatty") and self.out.isatty()
        self.t0 = time.time()
        self.depth: dict[UUID, int] = {}
        self.tasks: set[UUID] = set()  # runs of the `task` tool (the hand-off to a specialist)
        self.started: dict[UUID, float] = {}
        self.finished = False
        self.models = self.tools = self.tokens_in = self.tokens_out = self.failures = 0
        self._line(f"{self._c('bold', '━━ chat')}  role={role}  thread={thread_id[:8]}  {clock.now():%H:%M:%S}", elapsed=False)

    # ---- printing ---------------------------------------------------------------------------
    def _c(self, name: str, s: str) -> str:
        return f"\x1b[{_C[name]}m{s}\x1b[0m" if self.color else s

    def _line(self, text: str, depth: int = 0, elapsed: bool = True) -> None:
        stamp = self._c("dim", f"{time.time() - self.t0:6.1f}s") if elapsed else " " * 7
        indent = ("   " * (depth - 1) + self._c("dim", "└─ ")) if depth else ""
        print(f"{stamp}  {indent}{text}", file=self.out, flush=True)

    def _enter(self, run_id: UUID, metadata: dict | None) -> int:
        """Indent by how many graphs deep the run is: LangGraph writes the path as "tools:<id>|model:<id>", one `|` per specialist level."""
        d = ((metadata or {}).get("langgraph_checkpoint_ns") or "").count("|")
        self.depth[run_id] = d
        self.started[run_id] = time.time()
        return d

    def _took(self, run_id: UUID) -> str:
        return self._c("dim", f"{time.time() - self.started.pop(run_id, time.time()):.1f}s")

    # ---- models -----------------------------------------------------------------------------
    def on_chat_model_start(self, serialized, messages, *, run_id, parent_run_id=None, tags=None, metadata=None, invocation_params=None, **kw):
        d = self._enter(run_id, metadata)
        meta, params = metadata or {}, invocation_params or {}
        name = meta.get("ls_model_name") or params.get("model") or params.get("model_name") or "model"
        provider = meta.get("ls_provider", "")
        self.models += 1
        self._line(f"{self._c('cyan', '▶ model')}  {provider + '/' if provider else ''}{name}  "
                   + self._c("dim", f"msgs={len(messages[0]) if messages else 0} tools={len(params.get('tools') or [])}"), d)

    def on_llm_end(self, response, *, run_id, **kw):
        d = self.depth.get(run_id, 0)
        msg = response.generations[0][0].message if response.generations and response.generations[0] else None
        usage = getattr(msg, "usage_metadata", None) or {}
        tin, tout = usage.get("input_tokens") or 0, usage.get("output_tokens") or 0
        self.tokens_in += tin
        self.tokens_out += tout
        calls = [c.get("name") for c in (getattr(msg, "tool_calls", None) or [])]
        what = f"→ calls {', '.join(calls)}" if calls else "→ answer"
        self._line(f"{self._c('green', '✓ model')}  in={tin} out={tout}  {what}  {self._took(run_id)}", d)

    def on_llm_error(self, error, *, run_id, **kw):
        self.failures += 1
        kind = type(error).__name__
        hint = " (rate limit)" if "RateLimit" in kind or "ResourceExhausted" in kind else " (timeout)" if "Timeout" in kind else ""
        self._line(f"{self._c('red', '✗ model')}  {kind}{hint}  {self._took(run_id)}", self.depth.get(run_id, 0))

    # ---- tools and specialists --------------------------------------------------------------
    def on_tool_start(self, serialized, input_str, *, run_id, metadata=None, inputs=None, **kw):
        d = self._enter(run_id, metadata)
        name = (serialized or {}).get("name") or kw.get("name") or "tool"
        args = inputs if isinstance(inputs, dict) else {}
        self.tools += 1
        if name == "task":
            self.tasks.add(run_id)
            self._line(f"{self._c('magenta', '⇢ specialist')}  {args.get('subagent_type', '?')}", d)
            return
        shown = ", ".join(f"{k}={_short(v, 90)}" if k in SHOW else k for k, v in args.items() if k != "runtime")
        self._line(f"{self._c('yellow', '▶ tool')}  {name}  " + self._c("dim", f"({shown})"), d)

    def on_tool_end(self, output, *, run_id, **kw):
        d = self.depth.get(run_id, 0)
        if run_id in self.tasks:
            self._line(f"{self._c('magenta', '⇠ specialist done')}  {self._took(run_id)}", d)
            return
        self._line(f"{self._c('green', '✓ tool')}  result {len(str(getattr(output, 'content', output)))} chars  {self._took(run_id)}", d)

    def on_tool_error(self, error, *, run_id, **kw):
        self.failures += 1
        self._line(f"{self._c('red', '✗ tool')}  {type(error).__name__}  {self._took(run_id)}", self.depth.get(run_id, 0))

    # ---- end of the run ---------------------------------------------------------------------
    def finish(self, outcome: str) -> None:
        self.finished = True
        ok = outcome == "done"
        self._line(f"{self._c('green' if ok else 'yellow' if outcome.startswith('waiting') else 'red', '■ ' + outcome)}  total {time.time() - self.t0:.1f}s  model calls={self.models}  tool calls={self.tools}  "
                   f"tokens in={self.tokens_in} out={self.tokens_out}  failed calls={self.failures}")
