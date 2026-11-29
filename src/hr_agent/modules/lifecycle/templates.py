"""Lifecycle workflow templates as data: each task has a title, an owning department and a due date relative to the anchor date.

Onboarding anchors on the join date, offboarding on the last working day, transfer on the effective date. The owning department decides who may
complete the task (HR, IT, ADMIN and FIN map to department codes below). Edit a template here and new runs pick it up; running workflows keep theirs.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class TaskSpec:
    title: str
    owner: str  # HR | IT | ADMIN | FIN
    offset_days: int  # due date = anchor + offset


OWNER_DEPARTMENTS = {"HR": {"HR"}, "IT": {"ITA"}, "ADMIN": {"ITA"}, "FIN": {"FIN"}}  # owner -> codes of the departments whose staff may complete it

TEMPLATES: dict[str, tuple[str, list[TaskSpec]]] = {
    "onboarding": ("join_date", [
        TaskSpec("Collect NID and certificates", "HR", -6), TaskSpec("Prepare appointment letter", "HR", -5), TaskSpec("Create employee profile", "HR", -4),
        TaskSpec("Create email and system accounts", "IT", -3), TaskSpec("Allocate laptop", "IT", -2), TaskSpec("Allocate workstation", "ADMIN", -1),
        TaskSpec("Notify reporting manager and send welcome email", "HR", -1), TaskSpec("Schedule orientation", "HR", 0), TaskSpec("Assign onboarding training", "HR", 1)]),
    "offboarding": ("last_working_day", [
        TaskSpec("Exit interview", "HR", -2), TaskSpec("Return laptop and assets", "IT", 0), TaskSpec("Deactivate accounts", "IT", 1),
        TaskSpec("Finance clearance", "FIN", 3), TaskSpec("Final settlement estimate", "FIN", 5), TaskSpec("Prepare relieving letter", "HR", 7)]),
    "transfer": ("effective_date", [
        TaskSpec("Notify previous and new manager", "HR", -2), TaskSpec("Update system access", "IT", 0), TaskSpec("Move workstation", "ADMIN", 0),
        TaskSpec("Update payroll cost centre", "FIN", 1), TaskSpec("Confirm employee record change", "HR", 1)]),
}

NOTICE_DAYS = {"probation": 14, "permanent": 60}  # Resignation policy and Probation policy; contract staff follow their contract
PROBATION_DAYS = 180
