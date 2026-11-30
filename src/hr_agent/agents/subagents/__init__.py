"""Subagent registry. To add a specialist: create a folder here (`prompt.py` with PROMPT and ROUTING_HINT, `agent.py` with `spec(role, fallback)` that returns None
when the role must not get it, and an `__init__.py` exporting `spec` and `ROUTING_HINT`), then add the package to MODULES. The supervisor builds its prompt and subagent list from this list only."""
from deepagents.middleware.filesystem import FilesystemMiddleware

from hr_agent.agents.subagents import compliance_monitoring, employee_development, employee_lifecycle, employee_ops, employee_relations, knowledge, talent, workforce_intelligence

MODULES = (knowledge, employee_ops, employee_relations, talent, employee_lifecycle, employee_development, workforce_intelligence, compliance_monitoring)


def build_for_role(role: str, fallback=None, backend=None, read_only: bool = False) -> tuple[list[dict], str]:
    """(subagent specs offered to this role, the supervisor routing text for exactly those subagents).

    With a backend, every specialist gets only `read_file` (for its skills) instead of all six file tools: a small local model looped on `ls`,
    and the unused tool schemas were ~8k characters of every call. The supervisor keeps the full set (it saves preferences).

    read_only (the voice door): every tool that needs a person's confirmation (the `interrupt_on` tools: anything that submits, changes, creates or proposes) is removed,
    because a spoken "yes" is not a confirmation and voice has no confirm card. The `interrupt_on` rules stay, so nothing could run unconfirmed anyway."""
    pairs = [(m, m.spec(role, fallback)) for m in MODULES]
    offered = [(m, s) for m, s in pairs if s]
    if read_only:
        confirm = {name for _, s in offered for name in s.get("interrupt_on", {})}
        for _, s in offered:
            s["tools"] = [t for t in s["tools"] if getattr(t, "name", None) not in confirm]
    if backend is not None:
        for _, s in offered:
            s["middleware"] = [*s["middleware"], FilesystemMiddleware(backend=backend, tools=["read_file"])]
    return [s for _, s in offered], "".join(m.ROUTING_HINT for m, _ in offered)
