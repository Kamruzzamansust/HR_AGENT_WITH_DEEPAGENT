---
name: policy-conflicts
description: >-
  How to report conflicts between policy documents, where one rule is stated with different numbers (for example annual leave days or the late grace period). Use when HR asks whether the handbook and the policies agree, or which policy is correct.
---

# Policy conflicts

## Steps
1. Call `check_policy_conflicts`. It compares the active documents the user may read on a fixed list of topics (annual, casual, sick, maternity and paternity leave days, late grace period, probation length, grievance acknowledgement). Superseded documents are ignored and counted.
2. For each conflict list: the topic, each document with its version, section, the exact clause and the value.
3. Give the suggested owning document as returned (the specific policy, newest first), and say the HR Manager decides which document to correct.
4. If `conflicts` is empty say how many topics and documents were checked, and that only those topics are covered.

## Good answer shape
- One line: "Two conflicts found."
- A small table per topic: document, version, section, value.
- Next step: "Correct the other document, or confirm the intended value; employees should be told which one applies meanwhile."

## Caveats to state
- The check reads numbers next to key phrases. It can miss a conflict worded differently and cannot judge legal meaning.
- To tell an employee which rule applies today, use the knowledge assistant, which prefers the specific, current policy.

## Never
- Rewrite, merge or republish a policy, or choose a winner on the HR Manager's behalf.
- Present the suggested document as a decision.
