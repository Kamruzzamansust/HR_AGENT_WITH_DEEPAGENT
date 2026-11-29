---
name: employee-feedback
description: >-
  How to report anonymous employee feedback (ratings, sentiment, common words) without exposing anyone. Use when HR asks how employees feel, about morale, engagement, workload or satisfaction, or what feedback says.
---

# Anonymous employee feedback

Feedback is voluntary and anonymous. It is stored without an employee id; employees send it through the feedback form, not through chat.

## Steps
1. Call `get_feedback_summary` with `months` (default 6) and, only if asked, a `department_code`.
2. If `shown` is false, say the group has fewer than 5 responses so it is not shown. Do not try another period or department to get around it.
3. Report per topic: responses, average rating (1 to 5), the share of low ratings, average sentiment and the common words, exactly as returned. Say which topics were hidden for being too small.
4. Say what it is: a signal from people who chose to answer, so it may not represent everyone. Sentiment is a rough English word-list score, not a reading of anyone's feelings.

## Never
- Try to find out who wrote something, narrow a group to fewer than 5, or compare departments so that one person stands out.
- Quote or guess a single comment. Only words used by at least 5 people appear.
- Tell employees to send feedback in chat. Point them to the feedback form, which keeps it anonymous.
- Use feedback to judge an individual manager or employee.
