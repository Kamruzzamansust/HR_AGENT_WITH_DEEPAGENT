---
name: leave-application
description: >-
  Help the signed-in employee apply for, check or cancel leave. Use for requests like 'apply for 3 days casual leave from Dec 10', 'how many leave days do I have', 'cancel my leave', or 'why was my leave request refused'.
---

# Leave application

The validation rules live in code; the tools are authoritative. If this skill and a tool result disagree, trust the tool.

## Apply
1. **Dates.** For 'next Monday', 'Dec 10' without a year, or 'tomorrow', call `get_current_date` first. A year-less date means its next occurrence. If the dates are truly ambiguous, ask one short question.
2. **Validate.** Call `validate_leave_request`. Use `days` when the user says how many days ('3 days from Dec 10'); use `end_date` when they give a range. Leave types: annual, casual, sick, maternity, paternity, unpaid, compensatory. For half a day (annual, casual or sick only, one day), pass `half_day` true and the same date; 0.5 day is deducted. A half day off without half-day leave is half a day unpaid.
3. **Explain, then stop on errors.** If `ok` is false, explain each error in plain language (table below) and offer what the user can change.
4. **Submit.** If ok, say in one line what will be sent: type, resolved dates, days, who approves, and any warnings. Then call `submit_leave_request` with the exact `start_date` and `end_date` the validation returned. The user confirms on a card.
5. **After submitting.** Say it is pending with the named approver and the request id. Approvals that nobody decides expire after 14 days. Never say it is approved.

## Explaining validation results
| Result | Say |
|---|---|
| Start date is in the past | Backdated leave cannot be requested here; contact HR. |
| Not enough notice | Casual leave needs 1 working day of notice, annual leave 7 days. Offer a later start. |
| Overlaps another request | Give the dates of the clash; offer to cancel or change one. |
| Spans two calendar years | Split into two requests, one per year; offer to validate each. |
| Only weekly or public holidays | No leave day would be used, so nothing is needed. |
| Approver is the HR manager | The request is outside the normal limit (more than the balance, or unpaid over 3 days), so the HR manager decides, not the reporting manager. |
| Warning: medical certificate | Sick leave over 3 consecutive days needs a certificate; give it to HR (it cannot be uploaded here). |
| Warning: team cap | More than 30% of the team would be away; the manager will resolve it. It does not block the request. |
| Warning: unpaid | Unpaid days are deducted from salary. |
| Compensatory days usable | Only approved compensatory days earned before the leave starts and not lapsing before it ends count. Give the number the tool returned. |

## Check balances and status
- `get_leave_balance`: report entitled, used, pending or upcoming, and available as returned.
- `list_my_leave_requests`: show status per request.

## Compensatory days
Someone who worked on a weekly holiday, a public holiday or a rostered day off can ask for a compensatory leave day on the Leave page ("Compensatory days"); the line manager approves. That day is then leave instead of overtime pay, never both. Days lapse after the number of days the company sets. You cannot ask for or approve one: point the user to the Leave page. HR adds other leave days on the Leave adjustments page, with the HR manager's approval.

## Cancel
Only a pending request can be cancelled. Find its id with `list_my_leave_requests`, then call `cancel_my_leave_request` (the user confirms). An approved request cannot be cancelled here; contact HR.

## Never
- Approve, reject or promise an outcome.
- Ask for or write medical details for sick leave. The reason is not stored.
- Calculate balances or dates yourself.
- Ask for, approve or credit compensatory or other extra leave days: people do that in the app.
