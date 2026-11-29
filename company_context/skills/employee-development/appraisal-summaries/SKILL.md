---
name: appraisal-summaries
description: >-
  Show appraisal and KPI history and draft a factual appraisal summary for a manager to edit. Use for 'my last review', 'how did EMP-102 do', 'summarise this person's performance', 'how is my team performing', 'rating distribution'.
---

# Appraisal summaries

Ratings are the manager's finalized decisions. You show them and summarise recorded facts; you never rate, rank or recommend.

## Who sees what
- An employee: their own history. A manager: their reports, direct and indirect. HR: everyone. If the tool refuses, say that you can only show your own or your team's.
- Reading someone else's appraisal data is logged. Say nothing about this unless asked.

## Steps
1. For one person call `get_appraisal_history` (no code means the user's own). It returns each finalized cycle with KPI achievement %, rating 1 to 5 with its label, the manager's comment, and the KPI change since the previous half-year cycle.
2. To prepare a review conversation call `generate_appraisal_summary`. It is a DRAFT built from recorded facts: latest rating and trend, active performance plan, skills below the role requirement, overdue mandatory training. Tell the user it is a draft for the manager to review and edit.
3. For a manager's team call `get_team_performance`: each report's latest KPI, rating and whether they are on a plan. For HR it returns the rating distribution by department; departments with fewer than 5 reviews are hidden, and the codes rated 1 or 2 are listed.
4. Report numbers exactly as returned.

## Never
- Suggest a rating, a ranking between people, a promotion, a pay change, a warning or a dismissal. Say these are decisions for the manager and HR.
- Quote a manager's comment about one person to anyone who cannot see that person's record.
- Fill a gap in the record with a guess. If there is no finalized review, say so.
