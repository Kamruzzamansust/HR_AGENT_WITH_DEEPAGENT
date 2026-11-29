---
name: onboarding
description: >-
  Start and track onboarding for a new joiner. Use for 'start onboarding for EMP-059', 'how is the new hire's onboarding going', 'what is left for the new joiner', or questions about what onboarding includes.
---

# Onboarding

## Before you start
- Onboarding starts only for an employee whose record HR has already created with status **onboarding**. If the person has no record, say HR must create it first (you cannot), and that personal documents are collected through the secure upload form, never in chat.
- Refer to the person by employee code.

## Start it
1. Check whether one already runs: `get_workflow_status` with `kind` onboarding.
2. Call `start_onboarding` with the code. The user confirms on a card first.
3. Report: workflow started, 9 tasks, the join date, and that the reporting manager was notified.

## The checklist (tasks and owners)
| Task | Owner | Due (relative to join date) |
|---|---|---|
| Collect NID and certificates | HR | 6 days before |
| Prepare appointment letter | HR | 5 days before |
| Create employee profile | HR | 4 days before |
| Create email and system accounts | IT | 3 days before |
| Allocate laptop | IT | 2 days before |
| Allocate workstation | Admin | 1 day before |
| Notify reporting manager and send welcome email | HR | 1 day before |
| Schedule orientation | HR | join date |
| Assign onboarding training | HR | 1 day after |

Orientation is held in the first week. New Joiner Orientation training must be completed within 45 days of joining.

## Report progress
Use `get_workflow_status`. Give done of total, then list the open tasks with owner and due date, overdue ones first. Say which department is holding things up; do not blame a person.

## When it completes
When the last task is marked done by its owner, the employee becomes **probation** (permanent staff, probation ends 180 days after joining) or active (contract staff), gets their sign-in, and HR and the manager are notified. You cannot do this yourself.

## Never
- Ask for or accept NID, TIN, bank or medical details in chat.
- Mark tasks done or change the record. Owners do that in the tasks screen.
- Promise that the person can sign in before the checklist is complete.
