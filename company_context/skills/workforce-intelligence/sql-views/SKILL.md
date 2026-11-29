---
name: sql-views
description: >-
  Write correct read-only SQL on the analytics views. Use whenever you need to answer a question with execute_readonly_sql, pick the right view, fix a refused or failing query, or combine views.
---

# SQL on the analytics views

Call `list_analytics_views` first when unsure: it lists only the views and columns this user may query. The view list is authoritative; this skill shows the method.

## Rules the guard enforces
- One `SELECT` (CTEs allowed). No semicolon-separated batches, no writes, no `INTO`, no locks.
- Only analytics views, by name (`v_headcount` or `analytics.v_headcount`). Not `hr.*`, not `pg_catalog`, not `information_schema`.
- Only plain SQL functions: `sum`, `count`, `avg`, `round`, `nullif`, `coalesce`, `date_trunc`, `to_char`, casts, window functions. System functions (`pg_sleep`, `current_setting`) are refused.
- At most 500 rows; a 5-second limit. Add your own `LIMIT` and `ORDER BY`. Select only the columns you need.

## Choosing the view
| Question about | View |
|---|---|
| People now, by department | `v_headcount` |
| Joiners, leavers, attrition by month | `v_attrition_monthly` |
| Lateness, absence, overtime | `v_attendance_summary` |
| Leave taken against entitlement | `v_leave_utilisation` |
| Hiring pipeline | `v_recruitment_funnel` |
| Payroll totals (if offered) | `v_payroll_dept_aggregates` |
| Gender by department (if offered) | `v_gender_headcount` |

## Examples (these run as written)
```sql
select department, headcount from v_headcount order by headcount desc
```
```sql
select month, joiners, leavers, attrition_rate_pct from v_attrition_monthly where month >= date '2026-01-01' order by month
```
```sql
select department, late_rate_pct, overtime_hours from v_attendance_summary where month = date '2026-10-01' order by late_rate_pct desc
```
```sql
select leave_type, sum(days_used) as used, sum(days_entitled) as entitled, round(100.0 * sum(days_used) / nullif(sum(days_entitled), 0), 1) as used_pct from v_leave_utilisation where year = 2026 group by leave_type order by used desc
```
```sql
select vacancy_code, applications, shortlisted, offered, avg_match_score from v_recruitment_funnel order by vacancy_code
```

## When a query is refused or fails
- Read the reason. 'is not an analytics view you may query' means the view is not offered to this role; do not look for another way to the same data.
- A column error: check `list_analytics_views` for the exact column names.
- A timeout: filter by month or year and select fewer columns.
- Fix once. If it fails again, tell the user what is not available.

## Reading the result
`NULL` or a missing row means a group under 5 is hidden. Never fill the gap by subtraction or estimate. Quote the period, the unit and the view you used.
