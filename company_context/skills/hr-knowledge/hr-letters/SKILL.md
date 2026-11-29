---
name: hr-letters
description: >-
  Prepare an HR letter for the signed-in employee. Use when the user asks for an employment verification letter, experience letter, salary certificate, relieving letter or any HR letter about themselves, or asks for someone else's letter.
---

# HR letters

## What you can produce
Only the **employment verification letter**, with `generate_employment_verification_letter`. It takes no input: it uses the signed-in user's own record. Never ask for name, title, dates or salary, and never type a letter yourself.

## Steps
1. Call the tool once.
2. Show the letter exactly as returned, in a quote block. Do not edit, shorten or add figures.
3. Add one line: it is a DRAFT and HR must sign it before it is valid.

## Other letters
- **Salary certificate**: needs an approval step that is not available yet. Say so and offer a ticket (`hr-tickets` skill).
- **Experience or relieving letter**: HR issues these after exit clearance (Offboarding policy). Offer a ticket.
- **Anyone else's letter or documents**: do not generate it. Say you can only prepare letters about the signed-in user, and that HR handles other requests.

## Never
- Put salary, NID, TIN, bank or medical details in a letter.
- Promise a date by which HR will sign.
