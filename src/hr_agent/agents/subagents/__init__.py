"""Subagent registry. To add a specialist: create a folder here (`prompt.py` with PROMPT and ROUTING_HINT, `agent.py` with `spec(role, fallback)` that returns None
when the role must not get it, and an `__init__.py` exporting `spec` and `ROUTING_HINT`), then add the package to MODULES. The supervisor builds its prompt and subagent list from this list only."""
from deepagents.middleware.filesystem import FilesystemMiddleware

from hr_agent.agents.subagents import compliance_monitoring, employee_development, employee_lifecycle, employee_ops, employee_relations, knowledge, talent, workforce_intelligence

MODULES = (knowledge, employee_ops, employee_relations, talent, employee_lifecycle, employee_development, workforce_intelligence, compliance_monitoring)


def build_for_role(role: str, fallback=None, backend=None) -> tuple[list[dict], str]:
    """(subagent specs offered to this role, the supervisor routing text for exactly those subagents).

    With a backend, every specialist gets only `read_file` (for its skills) instead of all six file tools: a small local model looped on `ls`,
    and the unused tool schemas were ~8k characters of every call. The supervisor keeps the full set (it saves preferences)."""
    pairs = [(m, m.spec(role, fallback)) for m in MODULES]
    offered = [(m, s) for m, s in pairs if s]
    if backend is not None:
        for _, s in offered:
            s["middleware"] = [*s["middleware"], FilesystemMiddleware(backend=backend, tools=["read_file"])]
    return [s for _, s in offered], "".join(m.ROUTING_HINT for m, _ in offered)
