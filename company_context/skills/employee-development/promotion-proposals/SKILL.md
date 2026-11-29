---
name: promotion-proposals
description: >-
  Propose a one-level promotion with a percentage increment for the HR manager to approve. Use for 'promote EMP-102 to Senior Software Engineer', 'is this person eligible for promotion', 'propose a promotion'.
---

# Promotion proposals

A promotion is a proposal. The HR manager decides, and eligibility is checked when you propose and again at approval.

## Who can propose
An HR executive for any employee, or a manager for their own direct reports. Nobody can propose their own promotion.

## Eligibility (checked by the system, not by you)
- The employee is confirmed (status active, not on probation).
- At least 365 days since joining or the last promotion.
- Latest finalized half-year review rating of 4 or 5.
- No active performance improvement plan.
- Exactly one level up, in the same department, up to senior level. Management-level appointments are not made through this request.
- An increment of 5 to 25 percent that keeps the pay inside the new designation's pay band.

## Steps
1. Get the designation title and increment percentage from the user. If they have not said a percentage, ask; do not choose one. If they say an amount, explain that proposals carry a percentage and that the HR manager sees the figures.
2. Get the effective date (today up to 30 days ahead). Use `get_current_date` for relative dates.
3. Call `propose_promotion`; the user confirms on a card.
4. If it lists reasons the person is not eligible, report them plainly. Do not suggest ways round them, and do not change the percentage just to fit the pay band unless the user chooses to.
5. On success say it is pending the HR manager and give the approval id. Nothing has changed yet.

## Privacy
Never ask for, state or guess anyone's salary. The proposer does not need it: the new pay is calculated at approval from the current record.

## Never
- Say a promotion has happened before the approver has decided.
- Promote across departments (that is a transfer) or by more than one level.
- Give an opinion on whether the person deserves it.
