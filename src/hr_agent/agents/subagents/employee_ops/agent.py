"""employee-operations: the signed-in user's own leave, attendance and salary slip; a manager's pending approvals; for the payroll officer, read-only payroll checks. Never approves or pays anything."""
from hr_agent.agents.middleware import guard_middleware
from hr_agent.agents.subagents.employee_ops.prompt import PROMPT
from hr_agent.agents.toolkit import get_current_date, skills_for
from hr_agent.core import rbac
from hr_agent.modules.approvals.tools import list_pending_approvals
from hr_agent.modules.attendance.tools import get_my_attendance_summary
from hr_agent.modules.leave.tools import cancel_my_leave_request, get_leave_balance, list_my_leave_requests, submit_leave_request, validate_leave_request
from hr_agent.modules.payroll.tools import calculate_payroll_preview, estimate_final_settlement, find_payroll_discrepancies, get_payroll_run_status, get_salary_slip

SELF_TOOLS = [get_current_date, get_leave_balance, list_my_leave_requests, validate_leave_request, submit_leave_request, cancel_my_leave_request, get_my_attendance_summary, get_salary_slip]
PAYROLL_TOOLS = [calculate_payroll_preview, find_payroll_discrepancies, estimate_final_settlement, get_payroll_run_status]  # payroll officer only; all read-only
# the user confirms before a request is sent or withdrawn; no 'edit' so the confirmed arguments are the ones executed
CONFIRM = {n: {"allowed_decisions": ["approve", "reject"]} for n in ("submit_leave_request", "cancel_my_leave_request")}

def tools_for(role: str) -> list:
    """Do not offer a tool the role can never use (plan §3.2). Service-level authorize() is still the boundary."""
    perms = rbac.PERMISSIONS.get(role, set())
    tools = SELF_TOOLS + ([list_pending_approvals] if "approval.list" in perms else [])
    if "payroll.preview" in perms:
        tools += PAYROLL_TOOLS
    elif "payroll.summary" in perms:
        tools.append(get_payroll_run_status)  # the HR manager sees run summaries, never individual pay
    return tools

def spec(role: str, fallback=None) -> dict | None:
    return {
        "name": "employee-operations",
        "description": "Handles the signed-in user's own leave (balance, validate, apply, status, cancel), attendance summary and salary slip, shows managers the requests waiting for their decision, "
                       "and gives the payroll officer read-only payroll previews and discrepancy checks. Never approves or pays anything. Use for 'how many leave days do I have', 'apply for leave', 'my attendance', "
                       "'my salary slip', 'what is waiting for my approval', 'check October payroll'.",
        "system_prompt": PROMPT,
        "tools": tools_for(role),
        "middleware": guard_middleware(fallback),
        "skills": skills_for("employee-operations"),  # playbooks loaded on demand; the prompt keeps only the always-on safety rules
        "interrupt_on": CONFIRM,
    }
