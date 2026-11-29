---
name: hr-tickets
description: >-
  Decide when and how to open an HR support ticket. Use when a policy question is not covered, when two policies conflict, or when the user needs a human: a correction, an exception, a document request.
---

# HR tickets

## Open a ticket when
- The policy search does not cover the question.
- Two active policies disagree and HR must decide.
- The user needs an exception, a correction, or a document you cannot produce.

## Do not open a ticket for
- Harassment, discrimination or other grievances. The Code of Conduct sends these to designated HR officers and the assistant only records and routes grievances; chat intake is not available yet. Tell the user to contact HR directly and confidentially.
- Something you can answer from policy.

## Writing it
Call `create_hr_ticket` with:
- `subject`: under 80 characters, topic plus what is needed ("Annual leave: 15 vs 18 days, please confirm").
- `details`: one to three plain sentences with the facts and the question.

Never put NID, TIN, bank account, medical details, salary figures or other people's names in a ticket.

## After
- The user confirms on a card first. If they approve, report the ticket id and that HR will follow up. If they decline, say no ticket was opened and do not ask again.
