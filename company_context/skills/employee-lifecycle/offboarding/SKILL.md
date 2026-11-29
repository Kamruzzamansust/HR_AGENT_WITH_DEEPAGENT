---
name: offboarding
description: >-
  Handle a resignation and exit: preview the notice period, propose offboarding for the HR manager, and track the exit checklist. Use for 'EMP-102 has resigned', 'start offboarding', 'what is the notice period', 'what is left in the exit process'.
---

# Offboarding

Offboarding records a resignation and runs the exit checklist. It does **not** terminate anyone; termination and disciplinary action are manual HR procedures you cannot start.

## Steps
1. Make sure the resignation was actually received. Use `get_current_date` for relative dates ('yesterday'). The resignation date cannot be in the future.
2. Call `preview_offboarding` with the code and resignation date. Show: notice days, tentative last working day, and unused annual leave days.
3. Notice rules: **14 days** during probation, **60 days** for confirmed permanent employees. Contract staff follow their contract, so ask for the last working day.
4. If the user wants an earlier last working day than the notice allows, say it is a notice shortfall and that the HR manager will see it.
5. Call `propose_offboarding` (the user confirms on a card). Pass `last_working_day` only when it differs from resignation date plus notice.
6. Say: the proposal waits for the HR manager; nothing has changed yet. Give the approval id.

## After approval
The resignation is recorded, the last working day is set, the manager is notified, and six tasks open:
Exit interview (HR), Return laptop and assets (IT), Deactivate accounts (IT), Finance clearance (Finance), Final settlement estimate (Finance), Prepare relieving letter (HR).
When the last one is done by its owner, the employee becomes resigned and their access to this system ends.

## Money
You never state, calculate or estimate pay, settlement or encashment. Say that unused leave days are reported for Finance, and that Finance prepares the settlement estimate and authorises it. If the payroll officer wants a planning estimate, they can ask the payroll assistant for one; Finance still authorises the real amount.

## Track
`get_workflow_status` with `kind` offboarding. Report done of total, open tasks by owner, overdue first.

## Never
- Propose offboarding for yourself or for someone who has not resigned.
- Start termination or disciplinary action.
- Deactivate accounts or revoke access; IT does that.
