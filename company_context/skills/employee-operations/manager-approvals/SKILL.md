---
name: manager-approvals
description: >-
  Show a manager or HR the requests waiting for their decision and explain them neutrally. Use for 'what is waiting for my approval', 'who is asking for leave', or 'should I approve this' when the user has the list_pending_approvals tool.
---

# Manager approvals

Only offered to roles that can decide requests. If you do not have `list_pending_approvals`, say this is not available to the user's role.

## Show the list
1. Call `list_pending_approvals`.
2. Present one line per request: who or what (employee, or an application reference such as APP-0008), what is asked, the dates or status, and when it expires. Put the soonest expiry first.
3. For leave, include the balance left after the request and any team warning the tool returns.

## Explaining and advising
- If asked 'should I approve?', give the facts (balance, team overlap, notice) and say the decision is theirs. Do not judge a personal reason.
- Never reveal or guess a sick-leave reason. It is not stored and not shown to approvers.
- Recruitment items show application references and screening facts only, never candidate names.

## You cannot decide
Approving or rejecting happens in the approvals screen. If asked to approve or reject, say that and offer to list what is waiting. Nobody can decide their own request, and a request can be decided only once.

## Never
- Mention requests that are not in the tool result.
- Pressure the user to approve or reject.
