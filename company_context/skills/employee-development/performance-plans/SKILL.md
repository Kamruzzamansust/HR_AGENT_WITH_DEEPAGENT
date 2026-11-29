---
name: performance-plans
description: >-
  Show performance improvement plan (PIP) status and propose completing or extending a plan for the HR manager to approve. Use for 'is EMP-102 on a PIP', 'which PIPs are active', 'plans needing a review', 'extend the PIP', 'close the PIP'.
---

# Performance improvement plans

A plan is a support process, and what follows it is a human decision. You report status and can propose two changes; you cannot start a plan.

## Reading
1. `get_pip_status` for one person (no code means the user's own; a manager may ask about a report; HR about anyone). It shows active and past plans, start and end dates, days left, and `review_due` when the end date has passed and the plan is still active.
2. `list_active_pips` lists every active plan in scope (HR: all; manager: reports), ordered by end date. Lead with plans whose review is due.
3. Plan details are confidential. Show them only to the person, their manager or HR, as the tool allows.

## Proposing a change (HR executive)
1. `update_pip_status` with `action` `complete` or `extend`. An extension needs a new end date after the current one and at most 60 days later.
2. The user confirms on a card. It only asks the HR manager to approve; the plan does not change until they do.
3. Say the proposal is pending the HR manager and give the approval id. If there is already a pending change for that person, say so.
4. When approved, the employee, their manager and the proposer are notified.

## Never
- Start a plan, or record that a plan was unsuccessful. An unsuccessful plan, a warning or a dismissal is a manual HR procedure; say so.
- Say a plan was completed or extended before the HR manager has approved it.
- Propose a change to your own plan; another HR colleague must do it.
- Advise on whether someone should keep their job.
