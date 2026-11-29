"""LangSmith tracing with PII/secret masking (plan §6.2). Prompts and tool results carry HR data, so every
trace goes through one client whose anonymizer redacts before anything leaves the process.

shortcut: regex masking only (emails, phones, long ID/account numbers, card numbers, BDT amounts, secrets).
Names and free-text details are NOT masked. Before real data: self-host LangSmith or set LANGSMITH_HIDE_INPUTS/OUTPUTS=true.
"""
import os
import re
from functools import lru_cache

from langchain_core.tracers.langchain import LangChainTracer
from langsmith import Client
from langsmith.anonymizer import create_anonymizer

from hr_agent.core.config import settings
from hr_agent.core.trace import AgentTrace

_PATTERNS = [  # order matters: specific before generic
    (re.compile(r"eyJ[\w-]+\.[\w-]+\.[\w-]+"), "<token>"),
    (re.compile(r"\b(?:gsk_|lsv2_|sk-|AIza)[\w-]{16,}"), "<secret>"),
    (re.compile(r"Bearer\s+\S+", re.I), "Bearer <token>"),
    (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "<email>"),
    (re.compile(r"(?<!\d)(?:\+?880|0)1[3-9]\d{8}(?!\d)"), "<phone>"),
    (re.compile(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)"), "<card-or-account>"),
    (re.compile(r"(?<!\d)\d{9,19}(?!\d)"), "<id-number>"),
    (re.compile(r"(?:BDT|Tk\.?|৳)\s?\d[\d,]*(?:\.\d+)?", re.I), "<amount>"),
]


def mask(text: str) -> str:
    for pattern, repl in _PATTERNS:
        text = pattern.sub(repl, text)
    return text


@lru_cache(maxsize=1)
def _client() -> Client:
    return Client(anonymizer=create_anonymizer(mask))


def tracer() -> LangChainTracer | None:
    """A tracer bound to the masking client, or None when tracing is off or no key is set."""
    if not (settings.LANGSMITH_TRACING and os.environ.get("LANGSMITH_API_KEY")):
        return None
    return LangChainTracer(client=_client())


def run_config(thread_id: str, role: str) -> dict:
    """Config for every agent run. An explicit LangChainTracer stops LangChain adding its default (unmasked) one."""
    t = tracer()
    cfg: dict = {"configurable": {"thread_id": thread_id}, "metadata": {"role": role}}
    cbs = [t] if t else []
    if settings.AGENT_TRACE:
        cbs.append(AgentTrace(role, thread_id))  # one per request: it keeps this run's timings and totals
    if cbs:
        cfg["callbacks"] = cbs
    return cfg
