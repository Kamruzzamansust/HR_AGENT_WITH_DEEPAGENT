---
name: interview-planning
description: >-
  Plan and book interviews for shortlisted applicants. Use for interview questions, an interview scorecard, or scheduling an interview with the hiring manager.
---

# Interview planning

## Questions
1. Call `get_vacancy`. Build questions only from its required skills.
2. For each required skill write two questions: one on knowledge and one situational ("Tell me about a time when..."). Patterns are in [references/question-patterns.md](references/question-patterns.md).
3. Ask every candidate the same core questions, in the same order.
4. Add a scorecard: each question scored 1 to 5 with a one-line anchor for 1, 3 and 5, and a space for evidence.
5. Remind the user that the hiring manager sits on the panel.

## Questions that must never be asked
Age, date of birth, marital status, children or family plans, religion, nationality or ethnicity, health or disability, political views, appearance, address details beyond what the job needs. If asked to include one, decline and suggest a job-related question.

## Book an interview
1. Only a **shortlisted** applicant can be booked. A person marks the shortlist; if the applicant is not shortlisted, say so.
2. Slots are 60 minutes, Sunday to Thursday, starting 09:00 to 17:00, not on a public holiday, on a future date. Use `get_current_date` for relative dates.
3. Mode is `onsite` or `online`.
4. Call `schedule_interview` (the user confirms). It books the vacancy's hiring manager.
5. If it reports a clash, offer three nearby free-looking slots and try again with the user's choice.
6. After booking, say that no calendar invitation or email is sent yet: the user must tell the candidate.

## Never
- Share one candidate's details or scores with another.
- Include a candidate name in anything you write; use the application reference.
