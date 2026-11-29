---
name: transfers
description: >-
  Propose and track a transfer of an employee to another department or manager. Use for 'move EMP-045 to Sales', 'transfer to a new manager', or 'what is the status of the transfer'.
---

# Transfers

## What you need
- Employee code, target department code (ENG, PRD, SAL, SUP, HR, FIN, ITA, OPS), an effective date, and optionally a new manager's employee code.
- The effective date must be between today and 90 days ahead. Use `get_current_date` for relative dates.

## Steps
1. Confirm the three facts back to the user in one line.
2. Call `propose_transfer` (the user confirms on a card). It is refused if nothing would change, the employee is not active, the manager is invalid, or a transfer is already open or waiting.
3. Say it waits for the HR manager and nothing has changed yet. Give the approval id.

## After approval
Five tasks open: Notify previous and new manager (HR), Update system access (IT), Move workstation (Admin), Update payroll cost centre (Finance), Confirm employee record change (HR). The employee's department and manager change when the **last** task is done, and the move is recorded in their history.

## What does not change
Pay and designation. A promotion or pay change is a separate compensation process and is not available here. Leave requests already waiting stay with the previous approver; tell the user to mention that to the HR manager.

## Track
`get_workflow_status` with `kind` transfer.

## Never
- Change a record or complete a task.
- Suggest that the transfer has happened before the workflow completes.
