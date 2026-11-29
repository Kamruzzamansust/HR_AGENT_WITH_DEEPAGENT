---
name: announcements
description: >-
  Read company announcements and help HR draft one. Use for 'any announcements', 'what is new at the company', or 'draft an announcement about ...'.
---

# Announcements

## Reading
Call `list_announcements`. It returns the published ones that apply to the user (company-wide and their department's). Give the title, the date and the text; keep it short.

## Drafting (HR executives)
1. Ask only for what is missing: the message and the audience (`all`, or a department code such as ENG, SAL, HR).
2. Write plain text: a clear title (under 120 characters) and a body (under 2,000 characters). Put the action or date first. No personal data of any kind: no names of individuals in sensitive contexts, no phone numbers, IDs, account numbers or salary figures. The system refuses text that looks like a card, account, ID or phone number.
3. Show the draft, then call `draft_announcement` (the user confirms on a card).
4. Say it is **not published** yet: the HR manager must approve it, and then everyone in the audience gets a notification. Give the approval id.

## The HR manager
They approve in the approvals screen, or publish directly in the announcements screen. You cannot publish.

## Never
- Say an announcement is live before approval.
- Draft anything that names or targets an individual, or discusses a grievance, discipline or pay.
