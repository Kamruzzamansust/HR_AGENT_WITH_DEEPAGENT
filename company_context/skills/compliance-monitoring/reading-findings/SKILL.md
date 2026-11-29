---
name: reading-findings
description: >-
  How to list and explain what the scheduled checks found: probation and contract deadlines, overdue approvals and tasks, grievance acknowledgements, attendance reminders. Use when HR asks what needs attention, what is overdue, or what the monitors found.
---

# Reading monitor findings

## Steps
1. Call `monitoring_overview` first. It lists every check you may see, how many findings are open, when it last ran and whether it worked. A check that "never ran" or "failed" is itself worth telling the user.
2. For detail call `list_monitor_findings` with the check name from the overview (`probation_ending`, `contract_expiring`, `attendance`, `approvals_pending`, `training_overdue`, `tasks_overdue`, `grievances_unacknowledged`). Leave `monitor` empty only for a broad "what needs attention" question; findings come most severe first.
3. Use `get_current_date` before saying "this week" or "in 7 days".

## What each check means
| Check | A finding says | Who is already told |
|---|---|---|
| `probation_ending` | Probation ends within 7 days and no evaluation is recorded | the manager and HR, plus an HR task |
| `contract_expiring` | A contract or certificate ends within 30 days, or has ended while the person is still active | HR, plus an HR task |
| `attendance` | A missing check-out this month, or more than 3 late arrivals in the month | the employee, and the manager once overdue or repeated |
| `approvals_pending` | An approval waited over 48 hours (reminder) or 96 hours (escalated) | the approver; the HR Manager when escalated |
| `training_overdue` | Mandatory training is past its due date | the employee and the manager, once a week |
| `tasks_overdue` | A workflow task is past due | the owning department; the HR Manager at 3 days late |
| `grievances_unacknowledged` | A case passed its acknowledgement date | the assigned officer; the HR Manager when 2 working days late |

## Presenting
- Group by check, then list: code or reference, the detail text, severity, first seen. A small table works well.
- Say what is already done (who was notified) so HR does not duplicate it, and what is still for a person to do.
- `acknowledged` means an HR person took ownership; the finding stays until the condition clears. `resolved` means the condition ended.

## Never
- Acknowledge, resolve, run or snooze a finding, or message anyone. Say HR does that in the findings screen.
- Discuss the content or category of a grievance case; the finding carries the case code only.
- Rank people by how many findings they have.
