---
name: kpi-definitions
description: >-
  Definitions of the HR metrics in the analytics views and how to describe them correctly. Use when explaining or comparing headcount, attrition, late rate, overtime, leave utilisation, recruitment funnel or payroll figures.
---

# KPI definitions

State the definition when you quote a number. The views compute these; do not recompute them differently.

| Metric | Definition | Notes |
|---|---|---|
| Headcount | Active plus probation employees, now | `v_headcount` is current, not historical. Onboarding and resigned staff are excluded. |
| Headcount at start of month | Employees who joined before the month and had not left before it | From `v_attrition_monthly`. |
| Monthly attrition | Leavers in the month divided by headcount at the start, as a percent | Company-wide only; a department split would be a small group. Do not annualise. A forecast comes only from `forecast_headcount`. |
| Late rate | Late days divided by days worked (present plus late), percent | Late is check-in more than 10 minutes after shift start. A month in progress covers only the days recorded so far. |
| Overtime hours | Overtime minutes over 60 | Overtime beyond 8 productive hours counts only from 30 minutes. |
| Leave utilisation | Days used divided by days entitled, percent | `days_pending_or_upcoming` is approved-for-later or awaiting approval, not yet used. Maternity and paternity entitlements are large and rarely used, so compare types separately. |
| Funnel stage counts | Current stage of each application | They are not cumulative: an offered candidate is counted once, under offered. |
| Average match score | Mean advisory CV screening score, 0 to 100 | A screening aid, not a hiring outcome. |
| Payroll gross, net, tax | BDT totals and averages per department and month | A `draft` run is not final. Disbursement is handled by Finance, outside this assistant. |

## Comparing numbers
- Compare like with like: same period length, same definition. A month in progress is not comparable with a full month.
- Percent changes on small bases mislead (one leaver is 0.6% attrition). Say the underlying counts.
- Percent points versus percent: late rate going from 9.2% to 8.8% is down 0.4 percentage points.

## Never
- Explain a change by guessing at causes; say what changed and suggest which data to look at next.
- Present diversity figures as anything but counts.
- Combine views to isolate a small group (for example by subtracting one total from another).
