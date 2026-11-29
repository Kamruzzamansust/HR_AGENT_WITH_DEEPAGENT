"""Skills: every SKILL.md is valid and consistent with the tools its subagent really has, and the agents actually receive them.

Skills are playbooks loaded on demand; the always-on safety rules stay in each subagent's prompt.
"""
import json
import re
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, ToolMessage
from pydantic import Field

from fakes import ScriptedModel, tool_call
from hr_agent.agents.subagents import (
    MODULES,
    build_for_role,
    compliance_monitoring,
    employee_development,
    employee_lifecycle,
    employee_ops,
    employee_relations,
    knowledge,
    talent,
    workforce_intelligence,
)
from hr_agent.core.config import settings
from hr_agent.main import create_app

SKILLS_ROOT = Path(settings.COMPANY_CONTEXT_DIR) / "skills"
USERS = json.loads(Path("data/seed_truth.json").read_text())["test_users"]
NAME_RX = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")

SUBAGENT_TOOLS = {  # every tool a subagent can have in any role
    "hr-knowledge": {t.name for t in knowledge.agent.TOOLS},
    "employee-operations": {t.name for r in ("manager", "payroll_officer", "hr_manager") for t in employee_ops.tools_for(r)},
    "talent-acquisition": {t.name for t in talent.tools_for("hr_executive")},
    "workforce-intelligence": {t.name for t in workforce_intelligence.tools_for("hr_executive")},
    "employee-lifecycle": {t.name for t in employee_lifecycle.tools_for("hr_executive")},
    "employee-relations": {t.name for t in employee_relations.tools_for("hr_executive")},
    "employee-development": {t.name for r in ("manager", "hr_executive") for t in employee_development.tools_for(r)},
    "compliance-monitoring": {t.name for t in compliance_monitoring.tools_for("hr_executive")},
}
ALL_TOOLS = set().union(*SUBAGENT_TOOLS.values())


def skill_files():
    return sorted(SKILLS_ROOT.glob("*/*/SKILL.md"))


def parse(path: Path) -> tuple[dict, str]:
    raw = path.read_text()
    assert raw.startswith("---\n"), f"{path}: missing frontmatter"
    front, body = raw[4:].split("\n---\n", 1)
    return yaml.safe_load(front), body


def test_every_subagent_has_a_skills_folder_with_skills():
    names = {s["name"] for s in build_for_role("hr_executive")[0]}
    assert names == set(SUBAGENT_TOOLS)
    for n in names:
        assert len(list((SKILLS_ROOT / n).glob("*/SKILL.md"))) >= 3, n
    assert {p.name for p in SKILLS_ROOT.iterdir()} == names  # no orphan folder for a subagent that does not exist


def test_specs_point_at_existing_skill_folders():
    for role in ("employee", "manager", "hr_executive", "hr_manager"):
        for spec in build_for_role(role)[0]:
            assert spec["skills"] == [f"/company/skills/{spec['name']}/"]
            assert (SKILLS_ROOT / spec["name"]).is_dir()


@pytest.mark.parametrize("path", skill_files(), ids=lambda p: f"{p.parent.parent.name}/{p.parent.name}")
def test_skill_follows_the_agent_skills_format(path):
    front, body = parse(path)
    assert front["name"] == path.parent.name and NAME_RX.match(front["name"]) and len(front["name"]) <= 64
    desc = " ".join(front["description"].split())
    assert 60 <= len(desc) <= 1024 and "use " in desc.lower(), "description must say what it does and when to use it"
    assert set(front) <= {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
    lines = body.strip().splitlines()
    assert lines[0].startswith("# ") and len(lines) <= 200  # well under the 500-line guidance
    for rel in re.findall(r"\]\((references/[^)]+)\)", body):  # every linked resource exists, one level deep
        assert (path.parent / rel).is_file(), rel


@pytest.mark.parametrize("path", skill_files(), ids=lambda p: f"{p.parent.parent.name}/{p.parent.name}")
def test_skill_only_mentions_tools_its_subagent_has(path):
    """Drift guard: a skill that names a tool its agent lacks would send the model looking for something that does not exist."""
    agent = path.parent.parent.name
    _, body = parse(path)
    mentioned = {t for t in ALL_TOOLS if f"`{t}`" in body}
    assert mentioned <= SUBAGENT_TOOLS[agent], mentioned - SUBAGENT_TOOLS[agent]
    stale = {t for t in re.findall(r"`([a-z]+(?:_[a-z]+)+)`", body) if t.startswith(("get_", "list_", "start_cv_", "propose_", "schedule_", "draft_", "submit_", "cancel_", "validate_", "create_", "search_", "generate_", "execute_", "register_", "preview_", "start_onboarding", "calculate_", "find_", "estimate_", "analyze_", "assign_", "update_", "recommend_", "forecast_", "check_", "monitoring_"))}
    assert stale <= ALL_TOOLS, f"unknown tool names in {path}: {stale - ALL_TOOLS}"


def test_skills_never_tell_the_agent_to_do_what_it_must_not():
    banned = [r"approve (it|the request) yourself", r"ask (for|the user for) (the )?candidate'?s? name", r"include the salary", r"shortlist (the )?candidate yourself"]
    for p in skill_files():
        text = p.read_text().lower()
        assert not any(re.search(b, text) for b in banned), p


# ---- the agents really receive their skills --------------------------------------------------------------
class Recording(ScriptedModel):
    calls: list = Field(default_factory=list)

    def _stream(self, messages, stop=None, run_manager=None, **kwargs):
        self.calls.append(list(messages))
        yield from super()._stream(messages, stop=stop, run_manager=run_manager, **kwargs)


def system_text(messages) -> str:
    sys_msgs = [m for m in messages if m.type == "system"]
    return "\n".join(m.content if isinstance(m.content, str) else json.dumps(m.content) for m in sys_msgs)


def run_delegation(role_email, subagent, read_path=None):
    """Supervisor delegates to `subagent`; the subagent optionally reads a skill file. Returns every model call that was made."""
    sub = [tool_call("read_file", {"file_path": read_path}, "r1"), AIMessage("done")] if read_path else [AIMessage("done")]
    model = Recording(messages=iter([tool_call("task", {"description": "x", "subagent_type": subagent}, "t1"), *sub, AIMessage("ok")]))
    with TestClient(create_app(model=model)) as c:
        tok = c.post("/api/v1/auth/dev-token", json={"email": role_email}).json()["access_token"]
        h = {"Authorization": f"Bearer {tok}"}
        tid = c.post("/api/v1/threads", headers=h).json()["thread_id"]
        with c.stream("POST", f"/api/v1/threads/{tid}/messages", json={"text": "hello"}, headers=h) as r:
            assert r.status_code == 200
            for _ in r.iter_lines():
                pass
    return model.calls


def test_each_subagent_sees_its_own_skills_and_not_the_others():
    ops = system_text(run_delegation(USERS["employee"], "employee-operations")[1])
    assert all(s in ops for s in ("leave-application", "attendance-help", "manager-approvals", "payroll"))
    assert "policy-answering" not in ops and "cv-screening-review" not in ops  # skill state is isolated per subagent

    kn = system_text(run_delegation(USERS["employee"], "hr-knowledge")[1])
    assert all(s in kn for s in ("policy-answering", "hr-letters", "hr-tickets")) and "leave-application" not in kn

    ta = system_text(run_delegation(USERS["hr_executive"], "talent-acquisition")[1])
    assert all(s in ta for s in ("cv-screening-review", "job-description-writing", "interview-planning", "candidate-decisions"))
    assert "hr-letters" not in ta

    rel = system_text(run_delegation(USERS["employee"], "employee-relations")[1])
    assert all(s in rel for s in ("grievance-intake", "announcements", "helpdesk-and-notices")) and "leave-application" not in rel

    lc = system_text(run_delegation(USERS["hr_executive"], "employee-lifecycle")[1])
    assert all(s in lc for s in ("onboarding", "offboarding", "transfers")) and "grievance-intake" not in lc

    dev = system_text(run_delegation(USERS["hr_executive"], "employee-development")[1])
    assert all(s in dev for s in ("appraisal-summaries", "skill-gaps-and-training", "performance-plans", "promotion-proposals")) and "grievance-intake" not in dev and "onboarding" not in dev.replace("employee-development", "")

    ops2 = system_text(run_delegation(USERS["payroll_officer"], "employee-operations")[1])
    assert "payroll" in ops2

    wi = system_text(run_delegation(USERS["hr_executive"], "workforce-intelligence")[1])
    assert all(s in wi for s in ("sql-views", "kpi-definitions", "report-format")) and "cv-screening-review" not in wi


def test_the_supervisor_itself_carries_no_skills():
    sup = system_text(run_delegation(USERS["employee"], "hr-knowledge")[0])
    assert "leave-application" not in sup and "policy-answering" not in sup


def test_a_skill_file_is_readable_through_the_read_only_company_route():
    path = "/company/skills/employee-operations/leave-application/SKILL.md"
    calls = run_delegation(USERS["employee"], "employee-operations", read_path=path)
    tool_results = [m for call in calls for m in call if isinstance(m, ToolMessage) and m.tool_call_id == "r1"]
    assert tool_results and "# Leave application" in str(tool_results[-1].content), tool_results[-1:]


def test_every_registered_subagent_module_has_skills():
    assert {m.__name__.rsplit(".", 1)[-1] for m in MODULES} == {"knowledge", "employee_ops", "employee_relations", "talent", "employee_lifecycle", "employee_development", "workforce_intelligence", "compliance_monitoring"}
