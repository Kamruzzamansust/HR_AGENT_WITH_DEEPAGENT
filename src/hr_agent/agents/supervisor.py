"""The HR supervisor: delegates to the specialists offered to the caller's role. One compiled graph per chat role."""
from pathlib import Path

from deepagents import FilesystemPermission, create_deep_agent
from deepagents.backends import CompositeBackend, FilesystemBackend, StateBackend, StoreBackend

from hr_agent.agents.context import HRRequestContext
from hr_agent.agents.middleware import guard_middleware
from hr_agent.agents.subagents import build_for_role
from hr_agent.core.config import settings
from hr_agent.core.rbac import CHAT_ROLES
from hr_agent.modules.employees.tools import get_my_profile

INTRO = (
    "You are the HR Supervisor for Meghna Digital Ltd. Understand the user's request, delegate to the right specialist with the `task` tool, "
    "and answer briefly. Use your own `get_my_profile` tool for questions about the signed-in user's own profile. "
)
CLOSING = (
    "For anything else, say it is not available yet. Follow /company/AGENTS.md. Never guess HR facts. "
    "Pass the specialist's answer on faithfully, including its citations."
)

PERMISSIONS = [
    FilesystemPermission(operations=["write"], paths=["/company/**"], mode="deny"),  # org context is read-only
]


def build_backend(company_dir: str):
    return CompositeBackend(
        default=StateBackend(),  # per-thread scratch
        routes={
            # virtual_mode confines access to company_dir; writes are denied above
            "/company/": FilesystemBackend(root_dir=Path(company_dir).resolve(), virtual_mode=True),
            "/memories/": StoreBackend(namespace=lambda rt: (rt.context.tenant_id, "users", rt.context.user_id)),
        },
    )


def tools_for(role: str) -> list:
    return [get_my_profile]  # supervisor's own tools; everything else is a specialist's


def build_agent(role: str, *, model, checkpointer, store, fallback=None, company_dir: str | None = None, read_only: bool = False, style: str = ""):
    backend = build_backend(company_dir or settings.COMPANY_CONTEXT_DIR)
    subagents, routing = build_for_role(role, fallback, backend, read_only)
    return create_deep_agent(
        model=model,
        name="hr-supervisor",
        system_prompt=INTRO + routing + CLOSING + style,
        tools=tools_for(role),
        subagents=subagents,
        context_schema=HRRequestContext,
        backend=backend,
        permissions=PERMISSIONS,
        memory=["/company/AGENTS.md", "/memories/preferences.md"],  # org rules, then this user's own saved preferences (loaded on every new thread)  # org rules, then this user's own saved preferences (loaded on every new thread)
        middleware=guard_middleware(fallback),
        checkpointer=checkpointer,
        store=store,
    )


def build_registry(*, model, checkpointer, store, fallback=None, company_dir: str | None = None) -> dict:
    """One compiled graph per chat role, built once at startup (plan §3.2)."""
    return {r: build_agent(r, model=model, checkpointer=checkpointer, store=store, fallback=fallback, company_dir=company_dir) for r in CHAT_ROLES}
