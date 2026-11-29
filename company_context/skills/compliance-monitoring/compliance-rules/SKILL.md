---
name: compliance-rules
description: >-
  How to report compliance findings against labour rules and company policy limits (working hours, overtime, probation length, leave entitlements, minimum pay, documents, compliance training). Use when HR asks about compliance, legal limits, or whether the company meets its labour obligations.
---

# Compliance findings

## Steps
1. Call `list_monitor_findings` with `monitor` set to a `compliance:` check, or call `monitoring_overview` to see them all.
2. Quote the finding's `rules_version` with every statutory limit.

## The checks
| Check | Limit it applies | Source |
|---|---|---|
| `compliance:weekly_hours` | 60 hours a week in total, and 12 hours of overtime a week | statute (placeholder) and overtime policy v1.1 |
| `compliance:daily_overtime` | 3 hours of overtime a day without an HR Manager exception | overtime policy v1.1 |
| `compliance:probation_length` | probation not longer than 180 days | placeholder and probation policy v1.0 |
| `compliance:contract_expired_active` | no one works past a contract end date | contract |
| `compliance:leave_entitlement` | leave policy at least the minimum for annual, casual and sick leave | statute (placeholder) |
| `compliance:minimum_wage` | gross pay at or above the minimum | statute (placeholder) |
| `compliance:missing_documents` | mandatory documents complete within 30 days of joining | compliance policy v0.9 |
| `compliance:safety_training` | compliance courses completed by the due date | compliance policy v0.9 |

## Be careful with these points
- The statutory rows are FICTIONAL placeholders until HR and legal replace them with the current law. Say so every time you quote one. A finding is a reason to check, not a confirmed breach and not legal advice.
- An overtime finding is not wrongdoing: an HR Manager exception may already exist. The check only reports.
- The tools return counts for training and policy-level findings (a finding about the leave policy is about the policy, not a person).

## Never
- State what the law requires from memory. Quote only the rule table values the tool returns.
- Suggest a penalty, a deduction or a disciplinary step.
