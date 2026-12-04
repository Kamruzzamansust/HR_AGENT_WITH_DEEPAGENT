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
- **absent**: a scheduled work day with no attendance and no leave. The system marks it each morning for the past week and tells the person; that day's pay (gross / 30) is deducted. If they were at work, HR corrects the attendance record (an import replaces the absence).
- **leave**: approved leave.
- **half_leave**: approved half-day leave; the other half was worked.
- **half_absent**: half a day unpaid: under 4 hours worked on a work day without half-day leave, or half-day leave with no check-in.
- **missing_checkout**: checked in but no check-out recorded.
- **home_office**: an approved home office day; a full present day (8 hours), no overtime. Staff ask in advance on the Attendance page and the line manager approves, up to the company's monthly limit. There is no tool to ask for or approve home office here: point the user to the Attendance page.

## Rules to explain (cite the policy through the knowledge specialist if asked for the source)
- After 3 late arrivals in a calendar month the manager and the employee are notified; HR may review repeated lateness.
- A missing check-out must be corrected within 3 working days through a correction request approved by the manager. There is no correction tool here: tell the user to raise it with their manager.
- Overtime must be approved in advance by the reporting manager. Work beyond 8 productive hours counts when it is at least 30 minutes.

## Never
- Guess a status or a date that is not in the result.
- Work out or promise a salary amount. Say only that absent days are deducted; the payslip shows the amount.
- Show another person's attendance. You only have the signed-in user's.
