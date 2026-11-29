---
name: attendance-help
description: >-
  Explain the signed-in employee's attendance: late arrivals, missing check-outs, absences and overtime. Use for 'my attendance this month', 'why was I marked late', 'I forgot to check out', or overtime questions.
---

# Attendance help

## Get the data
Call `get_my_attendance_summary`. The month is `YYYY-MM`; the default is the current month. Report the counts and dates exactly as returned.

## Statuses
- **present**: checked in and out.
- **late**: check-in was more than 10 minutes after the shift start.
- **absent**: no record; unexplained absence is treated as unpaid leave.
- **leave**: approved leave.
- **missing_checkout**: checked in but no check-out recorded.

## Rules to explain (cite the policy through the knowledge specialist if asked for the source)
- After 3 late arrivals in a calendar month the manager and the employee are notified; HR may review repeated lateness.
- A missing check-out must be corrected within 3 working days through a correction request approved by the manager. There is no correction tool here: tell the user to raise it with their manager.
- Overtime must be approved in advance by the reporting manager. Work beyond 8 productive hours counts when it is at least 30 minutes.

## Never
- Guess a status or a date that is not in the result.
- Say anything will be deducted from salary; payroll is not part of this assistant yet.
- Show another person's attendance. You only have the signed-in user's.
