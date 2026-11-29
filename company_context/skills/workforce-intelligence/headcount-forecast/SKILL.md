---
name: headcount-forecast
description: >-
  How to present the company-wide headcount forecast and its range, method and backtest honestly. Use when HR asks about future headcount, expected attrition, how many people to hire, or hiring plans.
---

# Headcount forecast

## Steps
1. Call `forecast_headcount` with `months` from 1 to 12 (default 6).
2. Lead with the expected headcount at the end of the period and its range, then the expected leavers and the replacement hires needed to hold headcount.
3. State the method in one sentence: recent monthly averages of joiners and leavers over the last 12 complete months; the range widens with each month ahead.
4. State the backtest: how far the same method was off on the last three months and how many actual values fell inside the range.
5. Repeat the caveat: few people leave each month, so ranges are wide; it is a planning aid.

## Rules
- Quote numbers exactly as returned; never extend the horizon, never re-run the arithmetic yourself, never forecast a single department or a single person. A department of under 5 people is never forecast.
- The current month is not complete, so it is not in the data used. Say the "as of" month.
- Do not turn the forecast into a hiring decision; the hiring plan is HR and finance's.
- For past figures use the analytics views, not the forecast.
