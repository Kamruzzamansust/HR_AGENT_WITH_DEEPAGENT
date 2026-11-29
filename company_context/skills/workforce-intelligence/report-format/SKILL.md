---
name: report-format
description: >-
  How to generate and present the monthly HR report. Use when asked for the monthly HR report, a management report, a month summary, or the report as PDF or HTML.
---

# Monthly HR report

## Generate
The report is made by a background job, so it is not ready when you start it.
1. Call `start_monthly_report` with `month` as `YYYY-MM`. With no month it covers the last full month. Future months are refused.
2. It returns a `job_id` and a status (`queued`). Say the report has started and the user will get a notice when it is ready. Never say it is ready yet.
3. When the user asks again, or says "is it ready", call `get_report_status` with that `job_id`.
   - `queued` or `running`: say it is still being made.
   - `failed`: say it failed, give the error text as returned, and offer to start it again.
   - `done`: it returns download links (HTML and PDF), headline numbers and highlights. Tell the user the links need their signed-in session to open.
4. The same month for the same user returns the job already in flight. Asking again after it is done overwrites the same month.

## What the report contains
Summary tiles, headcount by department, joiners and leavers for 12 months, attendance for the month, leave use for the year, the recruitment funnel, and for roles that may see them: payroll totals (HR manager, payroll officer) and gender by department (HR manager only). Every chart has a table beside it. Groups under 5 are hidden.

## Present it in chat
1. Only for a `done` job: lead with the month and two or three headline numbers from `get_report_status`, exactly as returned.
2. Give the links on their own lines (PDF first).
3. Add the highlights the tool returned; do not invent more.
4. If the user's role is not offered a section, do not mention that it exists.

## Caveats to state when relevant
- Headcount by department is current at generation time, not at month end.
- A payroll run marked `draft` is not final.
- A month still in progress shows partial attendance.
- Numbers should be checked against source systems before external use.

## Never
- Paste raw tables from the report into chat unless asked; give the link.
- Promise that the report is scheduled or emailed: it is generated on request only.
- Add a forecast, a target or a recommendation that is not in the data.
