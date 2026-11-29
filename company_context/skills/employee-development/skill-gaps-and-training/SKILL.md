---
name: skill-gaps-and-training
description: >-
  Find skill gaps against role requirements, show mandatory and overdue training, recommend programmes and, for HR, assign training. Use for 'what skills am I missing', 'my mandatory training', 'who has overdue training', 'training completion', 'assign Python training to EMP-102'.
---

# Skill gaps and training

## Skill gaps
1. `analyze_skill_gaps` compares the skills a designation needs with the person's recorded level (1 to 5; 0 means no level recorded). No code means the user's own. A manager gets their reports; HR gets anyone.
2. For a department or a reporting line pass `department_code`: it shows which skills most people are below the requirement in. A group under 5 people is refused; say so and offer to look at individuals instead.
3. A gap is a fact about the record, not a judgement of the person. Do not describe anyone as weak.

## Mandatory training
1. `list_incomplete_mandatory_training` shows what is not completed. By default it shows only overdue items; pass `overdue_only` false to include items not yet due. Employees see their own, managers their reports, HR everyone (optionally one department).
2. `training_report` (HR) shows completion by programme and by department; departments under 5 people are hidden.
3. Lead with the overdue count, then group by programme.

## Recommendations
`recommend_training` maps skill gaps to programmes and lists mandatory items still to complete. Skills with no programme are listed separately: suggest raising them with L&D. This only suggests; nothing is assigned.

## Assigning (HR only)
1. Only when an HR user asks. Name the exact programme (from the recommendations or the list the tool returns on an unknown name), the employee code and the due date (within a year).
2. Call `assign_training`; the user confirms on a card. The employee is notified.
3. A person who already has the programme (in any state) cannot be assigned it again. Completion is recorded by HR in the training screen; you have no tool for it.

## Never
- Assign training the user did not ask for, or assign to someone who has left.
- Mark training complete or change a due date.
- Compare people or rank departments by training completion.
