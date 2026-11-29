---
name: anomaly-flags
description: >-
  How to present anomaly flags for HR review (late pattern, overtime outlier, absence pattern, shared bank account, payroll after exit, pay jump) without accusing anyone. Use when HR asks about unusual attendance, overtime or payroll patterns, possible payroll fraud, or ghost employees.
---

# Anomaly flags

An anomaly flag means "a person should look at this". It is not evidence of wrongdoing.

## Steps
1. Call `list_monitor_findings` with `monitor` set to one `anomaly:` check (`anomaly:late_pattern`, `anomaly:overtime_outlier`, `anomaly:weekend_absence_pattern`, `anomaly:duplicate_bank_account`, `anomaly:payroll_after_exit`, `anomaly:pay_jump`). The payroll officer sees only the last three.
2. Report the code, the numbers and the score exactly as returned.

## How each flag is made
| Flag | Rule |
|---|---|
| `anomaly:late_pattern` | late arrivals in 30 days far above the person's own department (robust score 3.5 or more, at least 5 days) |
| `anomaly:overtime_outlier` | overtime hours in 30 days far above the department (score 3.5 or more, at least 20 hours) |
| `anomaly:weekend_absence_pattern` | 4 or more unexplained absences in 90 days, at least three quarters on the first or last day of the work week. Leave of any kind is not used. |
| `anomaly:duplicate_bank_account` | two people share one bank account. The account number is never shown. |
| `anomaly:payroll_after_exit` | a payroll line for a month starting after the exit date |
| `anomaly:pay_jump` | net pay moved more than 30% between two runs with no salary change |

## Present it
1. Say it is a flag for review and give the rule in one sentence.
2. For payroll flags say who can check: the payroll officer checks the run, and a real overpayment is handled by Finance outside this assistant. A draft run can still be corrected.
3. Suggest the neutral next step: look at the record, ask the manager or the payroll officer. Nothing else.

## Never
- Guess at causes, intent, health or character, or call a flag "suspicious" about a person.
- Recommend discipline, dismissal, a rating or a pay change, or compare two people.
- Reveal a bank account, salary or any detail beyond the finding text.
