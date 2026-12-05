# Graph Report - HR_AGENT  (2026-12-05)

## Corpus Check
- 600 files · ~393,633 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 21 file(s) not represented in the graph (top: (none) 9, .j2 5, .ini 1)

## Summary
- 6863 nodes · 22176 edges · 272 communities (199 shown, 73 thin omitted)
- Extraction: 92% EXTRACTED · 8% INFERRED · 0% AMBIGUOUS · INFERRED: 1695 edges (avg confidence: 0.94)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `666e54cf`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- employee_relations/agent.py
- scripted
- test_pay_policy.py
- test_hiring.py
- talent/agent.py
- test_interviews.py
- test_knowledge.py
- test_recruitment.py
- assets/service.py
- get
- test_leave_approvals.py
- recruitment/router.py
- AGENTS.md
- .mcp.json
- hr-agent
- test_report_jobs.py
- Invalid
- test_lifecycle_relations.py
- minio
- HRIS plan: a traditional HRIS next to the HR agent
- test_performance.py
- api.ts
- propose_revision
- fakes.py
- test_proactive.py
- discipline/router.py
- seed/documents.py
- analytics/router.py
- NotFound
- grievances/router.py
- payroll/router.py
- current
- Making the HR assistant voice-capable: full plan
- guarded
- post
- Chat.tsx
- charts.py
- slip.py
- performance/router.py
- Runner.tsx
- relations/router.py
- q
- test_payroll.py
- typing
- safe_say
- BaseModel
- SurveysPage.tsx
- sqlalchemy
- test_interview_flow.py
- session
- employee_ops/agent.py
- monthly
- test_discipline.py
- AsyncSession
- test_skills.py
- test_analytics.py
- alembic
- Job description writing
- InterviewJoin.tsx
- attendance/router.py
- compilerOptions
- masterdata.py
- hr_agent/worker.py
- lifecycle/router.py
- leave/router.py
- employee_lifecycle/agent.py
- HRRequestContext
- hr_agent/models.py
- identity/router.py
- reports/service.py
- anomalies.py
- payroll/schemas.py
- package.json
- MasterDataPage.tsx
- pydantic
- interviews/service.py
- surveys/router.py
- run
- test_benefits.py
- toolkit.py
- services
- beat
- worker
- detectors.py
- test_development.py
- KPI definitions
- AI interview agent: production plan
- x-hr-agent
- Settings
- config.py
- redis
- healthcheck
- Finding
- can
- letters/service.py
- test_statutory.py
- grievances/service.py
- 0002_knowledge_base.py
- grievances/tools.py
- PayrollPage.tsx
- parse.py
- reports/router.py
- test_voice.py
- monitoring/router.py
- errorText
- Charts.tsx
- letters/router.py
- LettersPage.tsx
- livekit
- approvals/router.py
- routers.py
- Headcount forecast
- call
- employees/router.py
- search_hr_documents
- test_absences.py
- supervisor.py
- test_leave_credits.py
- submit
- Flow
- knowledge/library.py
- CLAUDE.md
- Conflict
- AppShell.tsx
- validate
- insights/router.py
- signatures/router.py
- build
- threads/router.py
- liability
- 3.2 Complete New & Expanded REST API Surface (`/api/v1`)
- AgentTrace
- feedback/router.py
- Development.tsx
- test_hris_recruitment.py
- audit
- observability.py
- DisciplinePage.tsx
- json
- propose_change
- HR Agent: System Design & Build Plan
- test_history.py
- get_my_attendance_summary
- admin/router.py
- compliance_monitoring/agent.py
- test_benefit_plans.py
- claim
- list_my_notifications
- import_csv
- update_user
- get_engine
- re
- sql
- Reading monitor findings
- feedback.py
- week
- benefits/router.py
- list_pending_approvals
- main.py
- SignPage.tsx
- sentiment.py
- test_documents.py
- edit
- test_hris_oidc.py
- pytest
- test_observability.py
- announcements/router.py
- deps.py
- get_current_date
- Skill gaps and training
- test_hris_admin.py
- _on_approved
- Appraisal summaries
- collect
- assets/router.py
- test_hris_lifecycle_assets.py
- upload_document
- RostersPage.tsx
- Enterprise HR Agent — System Architecture & Implementation Plan
- PersonPage
- test_seed.py
- .clock
- annual_prorata
- templates.py
- conflicts.py
- draft_announcement
- svc.sh
- login
- Entry
- expire_approvals
- 3. Scope: modules and capabilities
- _registry
- PageParams
- _service_months
- check
- Complete HRIS + Agentic HR Platform — Extension Plan
- test_reports.py
- today
- test_surveys.py
- org.ts
- dbsetup.py
- _row_values
- trace.py
- test_letters_signatures.py
- build_for_role
- save_policy
- reports/library.py
- 0023_timestamps_with_time_zone.py
- publish_direct
- CV screening review
- LeaveAdjustmentsPage
- conn
- 0031_s1_assignments.py
- 0034_half_days_absences.py
- 0001_baseline_schema.py
- 0006_payroll_lifecycle_and_performance.py
- 0007_monitor_findings_and_runs_anonymous_.py
- 0010_ticket_details.py
- 0018_appraisal_comment_length.py
- 0019_policy_acknowledgements.py
- 0025_interview_language.py
- 0026_offers_careers_reminders.py
- 0036_s3_dependants_claims_loans.py
- 0039_s4_discipline.py
- 0041_appeals_holds_receipts.py
- cv_path
- test_a_failed_celery_monitor_is_swallowed_and_recorded
- _describe

## God Nodes (most connected - your core abstractions)
1. `HRRequestContext` - 882 edges
2. `session()` - 352 edges
3. `authorize()` - 290 edges
4. `Invalid` - 281 edges
5. `errorText()` - 248 edges
6. `Conflict` - 245 edges
7. `NotFound` - 208 edges
8. `json()` - 173 edges
9. `humanize()` - 159 edges
10. `AuditEvent` - 153 edges

## Surprising Connections (you probably didn't know these)
- `Add a new domain (example: payroll)` --references--> `Handler`  [INFERRED]
  docs/ARCHITECTURE.md → src/hr_agent/modules/approvals/service.py
- `3.1 Follow Existing `docs/ARCHITECTURE.md` Rules Strictly` --references--> `DomainError`  [INFERRED]
  docs/HRIS_EXTENSION_PLAN.md → src/hr_agent/core/errors.py
- `11. Recommended Immediate Next Steps` --references--> `HRRequestContext`  [INFERRED]
  _antigravity_plan.md → src/hr_agent/agents/context.py
- `5.1 Tool-to-Service Pattern (Zero Business Logic in Prompts)` --references--> `HRRequestContext`  [INFERRED]
  _antigravity_plan.md → src/hr_agent/agents/context.py
- `Non-Negotiable Architectural Principles` --references--> `HRRequestContext`  [INFERRED]
  _antigravity_plan.md → src/hr_agent/agents/context.py

## Import Cycles
- None detected.

## Communities (272 total, 73 thin omitted)

### Community 0 - "employee_relations/agent.py"
Cohesion: 0.06
Nodes (17): 4. Memory & context engineering, After, Do not open a ticket for, HR tickets, Open a ticket when, Writing it, AuditMiddleware, _contains_sensitive_data() (+9 more)

### Community 1 - "scripted"
Cohesion: 0.07
Nodes (44): build_registry(), create_app(), lifespan(), scripted(), test_requires_token(), chat(), me(), oidc() (+36 more)

### Community 2 - "test_pay_policy.py"
Cohesion: 0.18
Nodes (29): approve(), c(), call(), closed_leaver(), ctx_of(), hdr(), q(), record() (+21 more)

### Community 3 - "test_hiring.py"
Cohesion: 0.18
Nodes (25): an_interview_application(), apply_body(), approved_offer(), booked_interview(), c(), call(), code_of(), ctx_of() (+17 more)

### Community 4 - "talent/agent.py"
Cohesion: 0.10
Nodes (17): Candidate decisions, Draft an email, Never, Propose a decision, Role limits, Run a screening batch, spec(), tools_for() (+9 more)

### Community 5 - "test_interviews.py"
Cohesion: 0.17
Nodes (26): at(), bangla_on(), call(), code_of(), ctx_of(), invite(), q(), queued() (+18 more)

### Community 6 - "test_knowledge.py"
Cohesion: 0.22
Nodes (15): allowed_files(), clause_of(), ctx(), identities(), run(), test_conflicting_active_policies_both_surface(), test_golden_questions_cite_the_right_clause(), test_holiday_question_finds_the_calendar() (+7 more)

### Community 7 - "test_recruitment.py"
Cohesion: 0.10
Nodes (43): Controls and evidence, Known limits (reviewers must read), Recruitment screening: bias and fairness checklist (rubric v1), Sign-off, What the screening does, _app(), call(), ctx_of() (+35 more)

### Community 8 - "assets/service.py"
Cohesion: 0.24
Nodes (11): mine(), assign(), _audit(), count_held(), list_assets(), _locked(), mine(), register() (+3 more)

### Community 9 - "get"
Cohesion: 0.12
Nodes (20): download_payment_file(), _file(), journal(), leave_encashment(), list_adjustments(), my_payslips(), my_provident_fund(), my_tax() (+12 more)

### Community 10 - "test_leave_approvals.py"
Cohesion: 0.12
Nodes (41): att_restore(), balance(), call(), check(), ctx_of(), hdr(), imp(), q() (+33 more)

### Community 11 - "recruitment/router.py"
Cohesion: 0.06
Nodes (47): read_capped(), apply(), confirm(), offer_info(), offer_respond(), vacancies(), add_candidate(), ai_interview() (+39 more)

### Community 15 - "test_report_jobs.py"
Cohesion: 0.11
Nodes (34): call(), ctx_of(), hdr(), job_row(), q(), queued(), sandbox(), test_a_job_that_lost_its_worker_reads_as_failed() (+26 more)

### Community 17 - "Invalid"
Cohesion: 0.04
Nodes (66): Invalid, budget_report(), check_parent(), _audit(), calibrate(), _check_dates(), close_cycle(), create_cycle() (+58 more)

### Community 18 - "test_lifecycle_relations.py"
Cohesion: 0.16
Nodes (47): call(), ctx_in(), ctx_of(), decide(), _default_type(), finish_all_tasks(), hdr(), make_employee() (+39 more)

### Community 19 - "minio"
Cohesion: 0.22
Nodes (9): MINIO_ROOT_PASSWORD, MINIO_ROOT_USER, command, environment, image, ports, restart, volumes (+1 more)

### Community 20 - "HRIS plan: a traditional HRIS next to the HR agent"
Cohesion: 0.11
Nodes (17): 10. Delivery roadmap, 11. Decisions needed from you, 12. Risks, 13. Definition of done for a module, 14. First steps, 1. Goal, 5. Data model additions (outline), 6. Roles and permissions (+9 more)

### Community 21 - "test_performance.py"
Cohesion: 0.12
Nodes (46): Forbidden, ask(), c(), call(), code_of(), ctx_of(), decide(), hdr() (+38 more)

### Community 22 - "api.ts"
Cohesion: 0.01
Nodes (268): activePips(), analyticsViews(), announcementDrafts(), announcements(), appraisals(), auditLog(), benefitPlans(), benefitWindows() (+260 more)

### Community 23 - "propose_revision"
Cohesion: 0.19
Nodes (6): withheld_until(), _check(), _describe(), _locked_until(), _on_closed(), propose_revision()

### Community 24 - "fakes.py"
Cohesion: 0.09
Nodes (29): tool_call(), delegate(), login(), stream(), test_policy_search_runs_as_the_callers_role_through_the_agent(), test_rejected_ticket_is_never_created(), test_ticket_creation_is_audited_with_the_callers_identity(), test_ticket_is_only_created_after_the_user_approves() (+21 more)

### Community 25 - "test_proactive.py"
Cohesion: 0.08
Nodes (13): c(), _expire(), hdr(), sandbox(), test_celery_task_runs_a_monitor_end_to_end(), test_feedback_endpoints(), test_feedback_tables_have_no_way_to_name_the_sender(), test_findings_endpoints() (+5 more)

### Community 26 - "discipline/router.py"
Cohesion: 0.11
Nodes (37): appeal(), assign(), case(), cases(), charge(), close(), decide(), decide_appeal() (+29 more)

### Community 27 - "seed/documents.py"
Cohesion: 0.11
Nodes (12): get_admin_engine(), cv_sections(), cvs(), employee_docs(), main(), pdf(), policies(), render_cv_docx() (+4 more)

### Community 28 - "analytics/router.py"
Cohesion: 0.06
Nodes (29): allowed_views(), describe(), View, make_monthly_report(), query(), start_monthly_report_job(), ColumnOut, MonthlyRequest (+21 more)

### Community 29 - "NotFound"
Cohesion: 0.05
Nodes (48): local(), fernet(), NotFound, delete(), get(), _path(), put(), _charge_bytes() (+40 more)

### Community 30 - "grievances/router.py"
Cohesion: 0.22
Nodes (15): acknowledge(), add_note(), reassign(), register(), status(), CaseFile, CaseOut, CaseStep (+7 more)

### Community 31 - "payroll/router.py"
Cohesion: 0.09
Nodes (25): DetailsIn, calculate_bonus(), change_payment_details(), hand_off(), prepare(), propose_adjustment(), propose_pf_return(), propose_revision() (+17 more)

### Community 32 - "current"
Cohesion: 0.04
Nodes (63): Payroll and performance (Phase 6), list_loans(), my_loans(), ensure(), bonus_lines(), _pay(), salary(), calculate() (+55 more)

### Community 33 - "Making the HR assistant voice-capable: full plan"
Cohesion: 0.10
Nodes (18): 3. How it fits what already exists, 0.1 Scope change (2026-11-29, after the first browser test), 0. Spike results (2026-11-29, fake data only), 10. Tests and evaluation, 11. Phases, 12. Risks, 13. Decisions needed from you, 14. Not verified (+10 more)

### Community 34 - "guarded"
Cohesion: 0.11
Nodes (22): Steps, Never, Performance improvement plans, Proposing a change (HR executive), Reading, spec(), tools_for(), guarded() (+14 more)

### Community 35 - "post"
Cohesion: 0.03
Nodes (85): acknowledgeGrievance(), acknowledgePolicy(), addCandidate(), addDependant(), addPlan(), analyticsQuery(), application(), askLoan() (+77 more)

### Community 36 - "Chat.tsx"
Cohesion: 0.06
Nodes (44): 7. Phased Implementation Roadmap, authConfig, createThread(), devLogin(), getToken(), listThreads(), markAllRead(), me() (+36 more)

### Community 37 - "charts.py"
Cohesion: 0.13
Nodes (18): _c(), _clip(), columns(), _css(), _finish(), fmt_int(), fmt_money(), fmt_pct() (+10 more)

### Community 38 - "slip.py"
Cohesion: 0.24
Nodes (6): _html_to_pdf(), payslip_pdf(), _money(), pdf(), render(), _rows()

### Community 39 - "performance/router.py"
Cohesion: 0.06
Nodes (63): add_goal(), answer_360(), assign(), calibrate(), change_goal(), close_cycle(), create_cycle(), give_feedback() (+55 more)

### Community 40 - "Runner.tsx"
Cohesion: 0.07
Nodes (71): runReport(), Column, DataTable(), Drawer(), EmptyState(), PageHeader(), StatusBadge(), Tone (+63 more)

### Community 41 - "relations/router.py"
Cohesion: 0.23
Nodes (14): comment(), create(), update(), Comment, Commented, CommentIn, QueueRow, TeamMember (+6 more)

### Community 42 - "q"
Cohesion: 0.22
Nodes (25): codes(), keys(), q(), run(), test_a_case_one_working_day_late_is_only_a_reminder(), test_a_failing_monitor_is_logged_without_data_and_raises_nothing_new(), test_a_second_run_tells_nobody_again(), test_acknowledging_a_case_clears_its_finding() (+17 more)

### Community 43 - "test_payroll.py"
Cohesion: 0.18
Nodes (32): ask(), call(), ctx_of(), employee_in_run(), hdr(), prepared(), q(), Recording (+24 more)

### Community 44 - "typing"
Cohesion: 0.08
Nodes (10): downgrade(), upgrade(), downgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade() (+2 more)

### Community 46 - "safe_say"
Cohesion: 0.16
Nodes (9): 1. What runs where, 2. Findings that shaped the design, 3. API contract (worker → GPU), 4. Configuration, 5. Operating it, 6. Verification, Bilingual AI interview (English / বাংলা), Decision (+1 more)

### Community 47 - "BaseModel"
Cohesion: 0.05
Nodes (23): Analytics and reports (`modules/analytics`), counted(), pay(), Claims, FestivalBonus, FileColumn, Gratuity, GratuityTier (+15 more)

### Community 49 - "SurveysPage.tsx"
Cohesion: 0.13
Nodes (23): createSurvey(), respondSurvey(), setSurveyState(), surveyResults(), AllSurveys(), AnswerForm(), Answers, answersProblem() (+15 more)

### Community 50 - "sqlalchemy"
Cohesion: 0.06
Nodes (26): downgrade(), upgrade(), DomainError, Expired, permissions_for(), _describe(), _enqueue(), variant_of() (+18 more)

### Community 51 - "test_interview_flow.py"
Cohesion: 0.09
Nodes (21): flow(), _Model, says(), test_a_dead_model_asks_for_a_repeat_a_few_times_and_then_stops_asking(), test_a_safe_lead_in_is_spoken_before_the_next_question(), test_an_unsafe_reply_is_not_spoken(), test_decide_returns_none_when_the_model_is_too_slow(), test_decide_sends_the_history_and_returns_the_decision() (+13 more)

### Community 52 - "session"
Cohesion: 0.03
Nodes (103): Rules, session(), authorize(), list_users(), draft(), ApprovalRequest, close(), count_mine_pending() (+95 more)

### Community 53 - "employee_ops/agent.py"
Cohesion: 0.07
Nodes (33): 3.3 Multi-Agent Workflow Examples, Workflow A: Cross-Department Onboarding (Parallel Delegation), Workflow B: Leave Request with Asynchronous Manager Approval, 3.5 Tools per subagent (thin adapters → services), Apply, Cancel, Check balances and status, Compensatory days (+25 more)

### Community 54 - "monthly"
Cohesion: 0.15
Nodes (8): completed_years(), service_years(), annual(), category_of(), employed_months(), monthly(), rules_for(), TaxRules

### Community 55 - "test_discipline.py"
Cohesion: 0.25
Nodes (22): c(), call(), charged_case(), code_of(), ctx_of(), hdr(), heard_case(), q() (+14 more)

### Community 56 - "AsyncSession"
Cohesion: 0.25
Nodes (5): _by_item(), default_separation(), _describe(), _on_closed(), _row()

### Community 57 - "test_skills.py"
Cohesion: 0.10
Nodes (14): ScriptedModel, Recording, tool_output(), parse(), Recording, run_delegation(), skill_files(), system_text() (+6 more)

### Community 58 - "test_analytics.py"
Cohesion: 0.10
Nodes (28): c(), call(), _clock(), ctx_of(), hdr(), q(), stream(), test_a_slow_query_is_cancelled_by_the_timeout() (+20 more)

### Community 59 - "alembic"
Cohesion: 0.08
Nodes (7): upgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade()

### Community 60 - "Job description writing"
Cohesion: 0.29
Nodes (5): Job description layout, Content rules, Job description writing, Never, Steps

### Community 61 - "InterviewJoin.tsx"
Cohesion: 0.07
Nodes (43): ApiError, careersApply(), careersConfirm(), careersVacancies(), interviewInfo(), interviewJoin(), offerInfo(), offerRespond() (+35 more)

### Community 62 - "attendance/router.py"
Cohesion: 0.16
Nodes (23): HomeOfficeIn, HomeOfficePolicyIn, OvertimeApproveIn, RosterIn, save_roster(), set_home_office_policy(), HomeOfficeCancelled, HomeOfficeMine (+15 more)

### Community 63 - "compilerOptions"
Cohesion: 0.12
Nodes (15): compilerOptions, isolatedModules, jsx, lib, module, moduleResolution, noEmit, noFallthroughCasesInSwitch (+7 more)

### Community 64 - "masterdata.py"
Cohesion: 0.11
Nodes (14): add_holiday(), add_skill(), add_working_days(), _audit(), remove_holiday(), save_department(), save_designation(), save_shift() (+6 more)

### Community 65 - "hr_agent/worker.py"
Cohesion: 0.05
Nodes (19): run(), generate_report_task(), mark_absences_task(), apply_job_changes_task(), run(), no_shows_task(), reminders_task(), policy_ack_reminders_task() (+11 more)

### Community 66 - "lifecycle/router.py"
Cohesion: 0.15
Nodes (22): complete_task(), propose_offboarding(), propose_transfer(), request_termination(), review_termination(), start_onboarding(), withdraw_termination(), CompleteOut (+14 more)

### Community 67 - "leave/router.py"
Cohesion: 0.16
Nodes (19): cancel(), check(), claim_comp_day(), credit_leave(), set_comp_rules(), submit(), Away, Balance (+11 more)

### Community 68 - "employee_lifecycle/agent.py"
Cohesion: 0.11
Nodes (17): Before you start, Never, Onboarding, Report progress, Start it, The checklist (tasks and owners), When it completes, spec() (+9 more)

### Community 69 - "HRRequestContext"
Cohesion: 0.02
Nodes (122): 16. Build log: deviations from this plan (as built), HRRequestContext, recent(), run(), start(), status(), generate(), open_file() (+114 more)

### Community 70 - "hr_agent/models.py"
Cohesion: 0.03
Nodes (97): 2. Current-State Gap Audit (Module by Module), Base, fk(), HrTable, ReportJob, Announcement, Asset, AssetAssignment (+89 more)

### Community 71 - "identity/router.py"
Cohesion: 0.10
Nodes (19): discovery(), exchange_code(), issue_token(), _issuer(), _jwks_client(), _signing_key(), TokenError, verify() (+11 more)

### Community 72 - "reports/service.py"
Cohesion: 0.11
Nodes (26): Report, _audit(), check(), delete_saved(), download(), export(), _export(), _json() (+18 more)

### Community 73 - "anomalies.py"
Cohesion: 0.19
Nodes (10): baseline(), duplicate_bank_account(), late_pattern(), _outliers(), overtime_outlier(), pay_jump(), payroll_after_exit(), _people() (+2 more)

### Community 74 - "payroll/schemas.py"
Cohesion: 0.08
Nodes (45): AdjustmentLine, AdjustmentProposed, AdjustmentRow, BonusLine, BonusOut, Deductions, Discrepancy, DiscrepancyReport (+37 more)

### Community 75 - "package.json"
Cohesion: 0.06
Nodes (31): dependencies, livekit-client, react, react-dom, react-markdown, react-router-dom, remark-gfm, @tanstack/react-query (+23 more)

### Community 76 - "MasterDataPage.tsx"
Cohesion: 0.21
Nodes (17): addHoliday(), addSkill(), save(), saveDepartment(), saveDesignation(), saveShift(), Departments(), Dept (+9 more)

### Community 77 - "pydantic"
Cohesion: 0.21
Nodes (9): require_ack(), upload(), AckRequirement, AckStatus, IndexState, Letter, Pending, PolicyRow (+1 more)

### Community 78 - "interviews/service.py"
Cohesion: 0.05
Nodes (40): Unavailable, configured(), send(), add_turn(), build_questions(), _by_code(), _enqueue(), info() (+32 more)

### Community 79 - "surveys/router.py"
Cohesion: 0.23
Nodes (10): close_survey(), create(), open_survey(), respond(), AnswersIn, Question, QuestionIn, SurveyIn (+2 more)

### Community 80 - "run"
Cohesion: 0.25
Nodes (5): _cutoff(), preview(), _report_files_due(), run(), retention_task()

### Community 81 - "test_benefits.py"
Cohesion: 0.26
Nodes (23): boss(), c(), call(), ctx_of(), hdr(), pdf(), q(), run_line() (+15 more)

### Community 82 - "toolkit.py"
Cohesion: 0.04
Nodes (31): Anonymous employee feedback, Never, Steps, Caveats to state when relevant, Generate, Monthly HR report, Never, Present it in chat (+23 more)

### Community 83 - "services"
Cohesion: 0.22
Nodes (8): image, ports, restart, services, redis, volumes, fastembed, miniodata

### Community 84 - "beat"
Cohesion: 0.22
Nodes (9): build, command, env_file, image, network_mode, restart, user, volumes (+1 more)

### Community 85 - "worker"
Cohesion: 0.22
Nodes (9): worker, build, command, env_file, image, network_mode, restart, user (+1 more)

### Community 86 - "detectors.py"
Cohesion: 0.21
Nodes (12): Steps, What each check means, approvals_pending(), attendance(), contracts_and_documents(), grievances_unacknowledged(), _holidays(), hr_ids() (+4 more)

### Community 87 - "test_development.py"
Cohesion: 0.22
Nodes (14): as_employee(), as_role(), c(), cycle(), drop_cycle(), emp(), sandbox(), test_360_answers_reach_the_person_without_names_and_only_from_three() (+6 more)

### Community 88 - "KPI definitions"
Cohesion: 0.50
Nodes (3): Comparing numbers, KPI definitions, Never

### Community 89 - "AI interview agent: production plan"
Cohesion: 0.12
Nodes (17): 0. What is built (2026-11-30), 10. Data model (new tables, schema `hr`, one Alembic migration), 11. Security and privacy, 12. Capacity and performance, 13. Testing, 14. Observability and operations, 15. Phased plan, 16. Decisions needed (+9 more)

### Community 90 - "x-hr-agent"
Cohesion: 0.25
Nodes (8): x-hr-agent, build, env_file, image, network_mode, restart, user, volumes

### Community 92 - "config.py"
Cohesion: 0.02
Nodes (48): check_key(), health(), lifespan(), load(), ready(), transcribe(), transcriptions(), main() (+40 more)

### Community 93 - "redis"
Cohesion: 0.29
Nodes (7): depends_on, redis, worker, condition, condition, depends_on, depends_on

### Community 94 - "healthcheck"
Cohesion: 0.43
Nodes (7): interval, retries, start_period, test, timeout, healthcheck, healthcheck

### Community 95 - "Finding"
Cohesion: 0.29
Nodes (11): contract_expired_active(), daily_overtime(), _f(), leave_entitlement(), minimum_wage(), missing_documents(), probation_length(), safety_training() (+3 more)

### Community 96 - "can"
Cohesion: 0.09
Nodes (20): can(), _card(), directory(), insert(), _next_code(), profile(), _ref_id(), _row() (+12 more)

### Community 97 - "letters/service.py"
Cohesion: 0.24
Nodes (8): _describe(), _fill(), _lock(), _on_closed(), _render(), _signed(), _tpl(), _values()

### Community 98 - "test_statutory.py"
Cohesion: 0.21
Nodes (19): approve(), c(), call(), code_of(), ctx_of(), hdr(), paid_staff(), q() (+11 more)

### Community 99 - "grievances/service.py"
Cohesion: 0.12
Nodes (14): case_file(), cases(), mine(), officers(), _audit(), case_file(), list_cases(), my_cases() (+6 more)

### Community 100 - "0002_knowledge_base.py"
Cohesion: 0.10
Nodes (7): upgrade(), upgrade(), upgrade(), downgrade(), upgrade(), upgrade(), upgrade()

### Community 101 - "grievances/tools.py"
Cohesion: 0.15
Nodes (12): For HR officers, Grievance intake, If someone is in danger or being harmed now, If they start telling you what happened, Never, Opening, Status, Steps (+4 more)

### Community 102 - "PayrollPage.tsx"
Cohesion: 0.04
Nodes (78): adjustments(), calculateBonus(), changePaymentDetails(), downloadExport(), downloadProtected(), gratuityProvision(), journalPath(), leaveEncashment() (+70 more)

### Community 103 - "parse.py"
Cohesion: 0.28
Nodes (9): _is_white(), _ocr(), parse_cv(), _parse_docx(), _parse_pdf(), ParsedCV, ParseError, _pdf_visible_and_hidden() (+1 more)

### Community 104 - "reports/router.py"
Cohesion: 0.15
Nodes (22): change_schedule(), delete(), download(), export(), library(), my_exports(), run(), save() (+14 more)

### Community 105 - "test_voice.py"
Cohesion: 0.11
Nodes (11): row(), test_a_person_who_left_cannot_start_a_voice_session(), test_identity_comes_from_the_database_not_from_the_caller(), test_session_never_guesses_ahead_and_cuts_turns_with_the_vad(), test_the_voice_graph_is_the_real_supervisor_and_answers(), test_the_voice_style_carries_today_and_the_rules(), test_tool_results_are_not_spoken(), test_voice_keeps_the_lookups_the_text_chat_has() (+3 more)

### Community 106 - "monitoring/router.py"
Cohesion: 0.33
Nodes (7): acknowledge(), run(), Acknowledge, Acknowledged, Finding, MonitorRow, RunResult

### Community 107 - "errorText"
Cohesion: 0.03
Nodes (167): HRIS web app (phase H1 of `docs/HRIS_PLAN.md`), acknowledgeFinding(), ackStatus(), answer360(), appealCase(), askHomeOffice(), attendanceMonth(), changeLogin() (+159 more)

### Community 108 - "Charts.tsx"
Cohesion: 0.27
Nodes (18): barPath(), chartValue(), clip(), labelIndices(), lineSegments(), nearestIndex(), niceTicks(), scaleLinear() (+10 more)

### Community 109 - "letters/router.py"
Cohesion: 0.21
Nodes (14): cancel(), draft(), file(), preview(), retire(), save_template(), starters(), LetterIn (+6 more)

### Community 110 - "LettersPage.tsx"
Cohesion: 0.15
Nodes (19): draftLetter(), letterPath(), letters(), previewLetter(), saveTemplate(), verificationLetter(), AllLetters(), blank (+11 more)

### Community 111 - "livekit"
Cohesion: 0.33
Nodes (6): command, image, ports, profiles, restart, livekit

### Community 112 - "approvals/router.py"
Cohesion: 0.35
Nodes (5): decide(), ApprovalView, DecideOut, DecideRequest, MyRequest

### Community 113 - "routers.py"
Cohesion: 0.09
Nodes (14): 8. Data model (schema `hr` unless noted), Layout, Lifecycle, relations and notifications, surveys(), dashboard(), widgets(), Card, Widget (+6 more)

### Community 114 - "Headcount forecast"
Cohesion: 0.50
Nodes (3): Headcount forecast, Rules, Steps

### Community 115 - "call"
Cohesion: 0.18
Nodes (19): call(), ctx_of(), seed_feedback(), test_a_group_under_five_responses_is_not_shown(), test_a_small_department_is_not_recorded(), test_acknowledging_keeps_the_finding_open_until_the_condition_clears(), test_comments_naming_a_colleague_are_refused(), test_comments_with_contact_details_or_codes_are_refused() (+11 more)

### Community 116 - "employees/router.py"
Cohesion: 0.13
Nodes (28): add_department(), add_designation(), add_holiday(), add_shift(), add_skill(), create(), edit_department(), edit_designation() (+20 more)

### Community 117 - "search_hr_documents"
Cohesion: 0.12
Nodes (12): HR letters, Never, Other letters, Steps, What you can produce, Do not, Example, Method (+4 more)

### Community 118 - "test_absences.py"
Cohesion: 0.32
Nodes (11): c(), call(), code(), ctx_of(), q(), sandbox(), status(), test_a_work_day_with_nothing_recorded_is_absent_and_unpaid() (+3 more)

### Community 119 - "supervisor.py"
Cohesion: 0.11
Nodes (7): build_agent(), build_backend(), tools_for(), get_my_profile(), list_holidays(), build_voice_graph(), voice_style()

### Community 120 - "test_leave_credits.py"
Cohesion: 0.27
Nodes (14): approval_for(), boss(), c(), call(), comp_line(), ctx_of(), hdr(), q() (+6 more)

### Community 121 - "submit"
Cohesion: 0.05
Nodes (44): _activate(), _describe(), _enrolment(), _from_ym(), leave_plan(), listing(), _lock(), mine() (+36 more)

### Community 122 - "Flow"
Cohesion: 0.19
Nodes (5): 8. The interviewer agent, End, Flow, intro(), Say

### Community 123 - "knowledge/library.py"
Cohesion: 0.10
Nodes (16): aembed_query(), embed_passages(), embed_query(), _model(), chunk(), ingest(), read_lines(), fail_stuck() (+8 more)

### Community 124 - "CLAUDE.md"
Cohesion: 0.33
Nodes (5): architecture, frontend, graphify, langchain docs, obsidian

### Community 125 - "Conflict"
Cohesion: 0.03
Nodes (109): now(), encrypt(), Conflict, NotAllowed, _on_approved(), _finish(), _on_approved(), _lock() (+101 more)

### Community 126 - "AppShell.tsx"
Cohesion: 0.04
Nodes (94): saveVacancy(), csvCell(), isReceipt(), RECEIPT_TYPES, saveCsv(), AnalyticsPage, AnnouncementsPage, ApplicationPage (+86 more)

### Community 127 - "validate"
Cohesion: 0.19
Nodes (13): is_work_day(), check(), counted_days(), _describe(), end_for_days(), fmt(), _holidays(), _lock_request() (+5 more)

### Community 128 - "insights/router.py"
Cohesion: 0.26
Nodes (8): headcount(), policy_conflicts(), Backtest, Conflict, Conflicts, Forecast, MonthForecast, Statement

### Community 129 - "signatures/router.py"
Cohesion: 0.29
Nodes (8): send_code(), sign(), CodeSent, Evidence, SignatureOut, SignatureRow, Signed, SignIn

### Community 130 - "build"
Cohesion: 0.14
Nodes (12): backfill(), build(), add_req(), end_for_days(), is_work(), new_emp(), pend(), work_days() (+4 more)

### Community 131 - "threads/router.py"
Cohesion: 0.15
Nodes (19): agent_for(), create_thread(), list_threads(), post_message(), resume(), _sse(), thread_state(), ApproveDecision (+11 more)

### Community 132 - "liability"
Cohesion: 0.14
Nodes (9): liability(), _policy_for(), posted(), at_version(), Policy, preset(), read_preset(), policy_preset() (+1 more)

### Community 133 - "3.2 Complete New & Expanded REST API Surface (`/api/v1`)"
Cohesion: 0.14
Nodes (14): 3.1 Follow Existing `docs/ARCHITECTURE.md` Rules Strictly, 3.2 Complete New & Expanded REST API Surface (`/api/v1`), 3. Backend Extension Architecture, A. Identity, Admin & Governance, B. Core HR, Directory & Org Structure (`modules/employees/router.py`), C. Leave Management (`modules/leave/router.py`), D. Attendance & Shifts (`modules/attendance/router.py`), E. Approvals (`modules/approvals/router.py` — extensions) (+6 more)

### Community 135 - "feedback/router.py"
Cohesion: 0.33
Nodes (6): submit(), MonthSummary, Received, SubmitFeedback, Summary, TopicSummary

### Community 136 - "Development.tsx"
Cohesion: 0.11
Nodes (26): appraisalSummary(), assignTraining(), certificatePath(), completeTraining(), mandatoryTraining(), pips(), proposePip(), proposePromotion() (+18 more)

### Community 137 - "test_hris_recruitment.py"
Cohesion: 0.23
Nodes (12): a_cv(), add(), c(), code_of(), test_a_candidate_is_added_with_an_encrypted_cv_and_screened_from_it(), test_a_second_application_does_not_replace_the_first_ones_cv(), test_candidate_details_stay_out_of_the_url(), test_interview_feedback_only_after_it_happened_and_decisions_wait_for_approval() (+4 more)

### Community 138 - "audit"
Cohesion: 0.13
Nodes (11): 2. System architecture, 15. Reconciliation with `HRIS_EXTENSION_PLAN.md`, 2. Where we are today, Adopted as written, Changed, with the reason, Open items in both plans, What the extension plan adds that this plan lacked, What this plan adds that the extension plan does not cover (+3 more)

### Community 139 - "observability.py"
Cohesion: 0.14
Nodes (9): 9. After the interview, 2. Where we start (how text chat works today), 5. Identity and access (the security core), chat_ctx(), _client(), mask(), run_config(), tracer() (+1 more)

### Community 140 - "DisciplinePage.tsx"
Cohesion: 0.11
Nodes (22): caseFile(), caseStep(), noticePath(), openCase(), APPEAL_RESULTS, BY_STATUS, caseSteps(), CaseView() (+14 more)

### Community 141 - "json"
Cohesion: 0.06
Nodes (16): downgrade(), upgrade(), upgrade(), create_schema(), book(), cleanup(), main(), payload_hash() (+8 more)

### Community 142 - "propose_change"
Cohesion: 0.06
Nodes (31): blind_index(), check_key(), decrypt(), encrypt_existing(), _keys(), mask(), _audit(), _content() (+23 more)

### Community 143 - "HR Agent: System Design & Build Plan"
Cohesion: 0.07
Nodes (28): 10. Reliability & cost, 11. Testing & evaluation, 12. Delivery roadmap, 13. Decisions needed before Phase 1, 14. Phase 0 checklist, 15. Changes vs `_antigravity_plan.md`, 1. Core principles, 3.1 Department → agent mapping (spec §4) (+20 more)

### Community 144 - "test_history.py"
Cohesion: 0.19
Nodes (17): c(), call(), ctx_of(), eid(), hdr(), in_tx(), q(), sandbox() (+9 more)

### Community 145 - "get_my_attendance_summary"
Cohesion: 0.20
Nodes (6): Attendance help, Get the data, Never, Rules to explain (cite the policy through the knowledge specialist if asked for the source), Statuses, get_my_attendance_summary()

### Community 146 - "admin/router.py"
Cohesion: 0.22
Nodes (11): change_user(), create_user(), AuditPage, AuditRow, RetentionRule, RetentionView, UserChange, UserIn (+3 more)

### Community 147 - "compliance_monitoring/agent.py"
Cohesion: 0.08
Nodes (20): Anomaly flags, How each flag is made, Never, Present it, Steps, Be careful with these points, Compliance findings, Never (+12 more)

### Community 148 - "test_benefit_plans.py"
Cohesion: 0.25
Nodes (22): c(), call(), ctx_of(), _gratuity_rows(), hdr(), _posting_cases(), q(), run_line() (+14 more)

### Community 149 - "claim"
Cohesion: 0.11
Nodes (18): allocate(), available_for(), claim(), _comp_state(), _day_off(), _describe(), _lock(), mine() (+10 more)

### Community 150 - "list_my_notifications"
Cohesion: 0.20
Nodes (6): Helpdesk and notices, Holidays, Never, Notifications, Tickets, list_my_notifications()

### Community 151 - "import_csv"
Cohesion: 0.12
Nodes (11): holidays(), mark(), _mark(), recheck(), scheduled(), _work_days(), shifts_on(), import_attendance() (+3 more)

### Community 152 - "update_user"
Cohesion: 0.21
Nodes (8): _audit(), audit_log(), _check_role(), create_user(), _guard_last(), _on_closed(), _propose_role(), update_user()

### Community 153 - "get_engine"
Cohesion: 0.10
Nodes (20): Rules the guard enforces, get_engine(), call(), ctx_of(), hdr(), q(), sandbox(), status() (+12 more)

### Community 154 - "re"
Cohesion: 0.06
Nodes (21): _clean_name(), Rule, stored_cv_key(), cv_on_disk(), engine(), _j(), record_result(), screen_application() (+13 more)

### Community 155 - "sql"
Cohesion: 0.07
Nodes (42): sql(), c(), code_of(), next_open_month_start(), target(), test_a_revision_cannot_reach_into_a_validated_payroll_month(), test_a_revision_changes_pay_only_after_the_hr_manager_approves(), test_an_employee_lists_only_their_own_released_payslips() (+34 more)

### Community 156 - "Reading monitor findings"
Cohesion: 0.50
Nodes (3): Never, Presenting, Reading monitor findings

### Community 157 - "feedback.py"
Cohesion: 0.12
Nodes (14): answer_360(), _audit(), _current(), _form(), give(), given(), my_360_requests(), received() (+6 more)

### Community 158 - "week"
Cohesion: 0.19
Nodes (7): _fmt(), mine(), week(), my_roster(), roster_week(), closed_months(), is_closed()

### Community 159 - "benefits/router.py"
Cohesion: 0.10
Nodes (38): enrol(), add_dependant(), add_plan(), ask_loan(), cancel_claim(), cancel_enrolment(), cancel_loan(), close_plan() (+30 more)

### Community 160 - "list_pending_approvals"
Cohesion: 0.22
Nodes (6): Explaining and advising, Manager approvals, Never, Show the list, You cannot decide, list_pending_approvals()

### Community 161 - "main.py"
Cohesion: 0.09
Nodes (9): register_handlers(), c(), old_records(), test_the_retention_page_is_for_the_audit_roles_and_shows_what_is_due(), test_with_removal_off_the_job_only_counts(), test_with_removal_on_expired_records_go_and_candidates_are_anonymised(), write(), test_every_application_timestamp_column_has_a_time_zone() (+1 more)

### Community 162 - "SignPage.tsx"
Cohesion: 0.19
Nodes (12): sendSignCode(), sign(), signatureEvidence(), signaturePath(), signatureRecords(), kindLabel(), Evidence(), SignatureRecordsPage() (+4 more)

### Community 163 - "sentiment.py"
Cohesion: 0.36
Nodes (4): common_words(), score(), words(), _block()

### Community 164 - "test_documents.py"
Cohesion: 0.33
Nodes (4): pdf_text(), test_hidden_injection_is_extractable_only_for_planted_cvs(), test_policy_conflict_is_real(), test_scanned_cvs_have_no_text_layer()

### Community 165 - "edit"
Cohesion: 0.33
Nodes (5): 8.1 Role-Based Access Control (RBAC Matrix), 8.2 Defense-in-Depth Controls, 8. Security, RBAC, Compliance & Governance, edit(), update_phone()

### Community 166 - "test_hris_oidc.py"
Cohesion: 0.16
Nodes (4): c(), id_token(), idp(), token_endpoint()

### Community 167 - "pytest"
Cohesion: 0.07
Nodes (15): _no_real_email(), _no_real_tracing(), test_the_api_refuses_to_start_with_a_bad_key(), client(), create_app_once(), first_ok_day(), test_a_policy_failure_is_reported_not_submitted(), test_attendance_month_summary_validates_the_month() (+7 more)

### Community 168 - "test_observability.py"
Cohesion: 0.22
Nodes (3): _enable(), test_run_config_uses_masking_client_and_no_duplicate_tracer(), trace_off()

### Community 169 - "announcements/router.py"
Cohesion: 0.28
Nodes (6): draft(), publish(), AnnouncementIn, AnnouncementOut, Drafted, DraftRow

### Community 170 - "deps.py"
Cohesion: 0.11
Nodes (15): current_ctx(), rate_limited(), info(), join(), CodeIn, InfoOut, JoinIn, JoinOut (+7 more)

### Community 171 - "get_current_date"
Cohesion: 0.06
Nodes (26): Eligibility (checked by the system, not by you), Never, Privacy, Promotion proposals, Steps, Who can propose, After approval, Money (+18 more)

### Community 172 - "Skill gaps and training"
Cohesion: 0.29
Nodes (6): Assigning (HR only), Mandatory training, Never, Recommendations, Skill gaps, Skill gaps and training

### Community 173 - "test_hris_admin.py"
Cohesion: 0.22
Nodes (11): c(), restore(), test_a_new_login_with_a_privileged_role_starts_as_employee(), test_a_switched_off_login_is_refused_and_nobody_changes_their_own(), test_an_upload_stuck_while_indexing_is_marked_failed(), test_lowering_a_role_is_immediate_and_raising_one_waits_for_the_hr_manager(), test_my_recent_report_jobs(), test_the_audit_log_is_for_the_hr_manager_and_the_sysadmin_and_reading_it_is_logged() (+3 more)

### Community 174 - "_on_approved"
Cohesion: 0.40
Nodes (4): _budget(), _describe(), _on_approved(), _on_closed()

### Community 175 - "Appraisal summaries"
Cohesion: 0.50
Nodes (3): Appraisal summaries, Never, Who sees what

### Community 176 - "collect"
Cohesion: 0.50
Nodes (3): _add_months(), collect(), _q()

### Community 177 - "assets/router.py"
Cohesion: 0.25
Nodes (10): assets(), assign(), register(), retire(), take_back(), AssetIn, AssetOut, AssignIn (+2 more)

### Community 178 - "test_hris_lifecycle_assets.py"
Cohesion: 0.26
Nodes (11): c(), code_of(), files(), test_an_exit_cannot_complete_while_the_person_still_holds_assets(), test_asset_moves_from_stock_to_a_person_and_back(), test_bad_upload_headers_and_bad_phone_corrections_are_refused_cleanly(), test_document_is_encrypted_on_disk_and_only_the_person_and_hr_can_download_it(), test_only_pdf_jpeg_png_by_content_and_only_hr_uploads() (+3 more)

### Community 179 - "upload_document"
Cohesion: 0.20
Nodes (4): job_on(), org_on(), remove_holiday(), upload_document()

### Community 180 - "RostersPage.tsx"
Cohesion: 0.22
Nodes (12): approveOvertime(), overtimeMonth(), rosterWeek(), saveRoster(), cellValue(), hours(), Overtime(), RostersPage() (+4 more)

### Community 181 - "Enterprise HR Agent — System Architecture & Implementation Plan"
Cohesion: 0.07
Nodes (25): 10. Phased Implementation Roadmap (MVP → Full Enterprise), 11. Recommended Immediate Next Steps, 1. Executive Summary & Core Engineering Principles, 2. High-Level System Architecture, 3.1 Department-to-Subagent Mapping, 3.2 Exact LangChain Deep Agents Implementation Blueprint, 3. Multi-Agent Architecture (LangChain Deep Agents), 4. Memory, Context Engineering & Virtual Filesystem (+17 more)

### Community 182 - "PersonPage"
Cohesion: 0.14
Nodes (14): documentPath(), editEmployee(), jobAsOf(), jobHistory(), person(), proposeRevision(), salary(), JobHistorySection() (+6 more)

### Community 183 - "test_seed.py"
Cohesion: 0.26
Nodes (11): one(), q(), test_all_roles_have_a_user(), test_headcount(), test_leave_balances_sane(), test_no_attendance_after_exit_or_before_join(), test_org_tree_is_valid(), test_payroll_arithmetic_and_planted_errors() (+3 more)

### Community 187 - "conflicts.py"
Cohesion: 0.15
Nodes (8): clauses(), find_conflicts(), Topic, value_in(), _add_months(), backtest(), forecast_headcount(), project()

### Community 188 - "draft_announcement"
Cohesion: 0.20
Nodes (7): Announcements, Drafting (HR executives), Never, Reading, The HR manager, draft_announcement(), list_announcements()

### Community 191 - "login"
Cohesion: 0.07
Nodes (46): BrokenModel, chat(), login(), RateLimitedModel, RateLimitError, _system_text(), test_a_rate_limited_model_gives_a_clear_message_and_a_clean_end_of_stream(), test_company_context_is_read_only_for_the_agent() (+38 more)

### Community 194 - "3. Scope: modules and capabilities"
Cohesion: 0.18
Nodes (11): 3.10 Portals (how people see it), 3.1 Core HR (employee master and organisation), 3.2 Recruitment and onboarding (applicant tracking), 3.3 Time, attendance and leave, 3.4 Payroll and compensation, 3.5 Performance, goals and development, 3.6 Benefits, claims, loans and assets, 3.7 Employee relations and compliance (+3 more)

### Community 196 - "PageParams"
Cohesion: 0.22
Nodes (7): 4.1 Backend, 4.2 Frontend, 4.3 How the agent and the HRIS fit together, 4. Architecture decisions, Page, page_params(), PageParams

### Community 199 - "check"
Cohesion: 0.31
Nodes (6): 4. How the worker reaches the agent (two designs), check(), _limit(), _apply_limit(), _ip(), _limit()

### Community 202 - "Complete HRIS + Agentic HR Platform — Extension Plan"
Cohesion: 0.12
Nodes (12): 1. Strategic Architecture: One Core, Two Experiences, 4. Database Schema Extensions (Migrations `0010`–`0013`), 5.1 Technology Choices (Minimal & Battle-Tested), 5.2 Unified App Shell Layout, 5.3 Frontend Folder Structure, 5.4 Role-Based Navigation Matrix (Driven by `GET /me -> permissions`), 5. Traditional HRIS Frontend Architecture (`frontend/`), 6. How the HR Agent Integrates as an "Agentic Service" (+4 more)

### Community 204 - "test_reports.py"
Cohesion: 0.14
Nodes (16): call(), ctx_of(), keys(), _now(), q(), sandbox(), test_a_schedule_exports_as_its_owner_and_pauses_when_they_may_not(), test_each_role_gets_its_own_dashboard_and_one_audit_row() (+8 more)

### Community 207 - "today"
Cohesion: 0.04
Nodes (37): today(), _describe(), mine(), policy(), _month(), team(), my_home_office(), my_month() (+29 more)

### Community 208 - "test_surveys.py"
Cohesion: 0.28
Nodes (16): answer(), c(), call(), ctx_of(), ctx_row(), opened(), q(), sandbox() (+8 more)

### Community 209 - "org.ts"
Cohesion: 0.28
Nodes (6): orgAsOf(), buildTree(), OrgTree, Branch(), OrgChartPage(), OrgNode

### Community 210 - "dbsetup.py"
Cohesion: 0.33
Nodes (3): _admin_dsn(), _langgraph_tables(), main()

### Community 212 - "trace.py"
Cohesion: 0.24
Nodes (4): _short(), event(), stream_events(), text_of()

### Community 213 - "test_letters_signatures.py"
Cohesion: 0.27
Nodes (22): c(), call(), code_of(), ctx_of(), hdr(), issue_warning(), latest_code(), name_of() (+14 more)

### Community 216 - "build_for_role"
Cohesion: 0.22
Nodes (8): build_for_role(), test_the_assistant_tool_is_a_confirm_action_and_hidden_from_voice(), test_payroll_tools_by_role_and_nothing_that_runs_or_pays_payroll(), test_development_tools_by_role_and_nothing_that_decides(), test_compliance_monitoring_is_offered_to_hr_and_the_payroll_officer_only(), test_the_assistant_cannot_submit_feedback_or_change_a_finding(), test_every_subagent_has_a_skills_folder_with_skills(), test_specs_point_at_existing_skill_folders()

### Community 225 - "save_policy"
Cohesion: 0.25
Nodes (7): save_policy(), save_tax_profile(), save_tax_year(), ProfileIn, Rebate, Slab, TaxYearIn

### Community 231 - "reports/library.py"
Cohesion: 0.32
Nodes (3): _leave_balances(), _mandatory_training(), _payroll_register()

### Community 232 - "0023_timestamps_with_time_zone.py"
Cohesion: 0.39
Nodes (5): _columns(), _convert(), _dependent_views(), downgrade(), upgrade()

### Community 239 - "publish_direct"
Cohesion: 0.32
Nodes (6): _audience(), _check_audience(), _clean(), _describe(), _on_closed(), publish_direct()

### Community 240 - "CV screening review"
Cohesion: 0.29
Nodes (6): CV screening review, Flags, Limits to mention when it matters, Never, Presenting results, What the score means (rubric v1, advisory)

### Community 241 - "LeaveAdjustmentsPage"
Cohesion: 0.33
Nodes (6): creditLeave(), setCompRules(), setHomeOfficePolicy(), CompRules(), HomeOfficeRules(), LeaveAdjustmentsPage()

### Community 242 - "conn"
Cohesion: 0.40
Nodes (4): include_name(), run_migrations_online(), conn(), kb()

### Community 244 - "0034_half_days_absences.py"
Cohesion: 0.83
Nodes (3): downgrade(), _retype(), upgrade()

## Knowledge Gaps
- **381 isolated node(s):** `graphify`, `obsidian`, `langchain docs`, `frontend`, `Add a new specialist agent` (+376 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 1799 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **73 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `HRRequestContext` connect `HRRequestContext` to `employee_relations/agent.py`, `test_pay_policy.py`, `test_hiring.py`, `talent/agent.py`, `test_interviews.py`, `test_knowledge.py`, `test_recruitment.py`, `assets/service.py`, `get`, `test_leave_approvals.py`, `recruitment/router.py`, `test_report_jobs.py`, `Invalid`, `test_lifecycle_relations.py`, `test_performance.py`, `propose_revision`, `discipline/router.py`, `analytics/router.py`, `NotFound`, `grievances/router.py`, `payroll/router.py`, `current`, `guarded`, `slip.py`, `performance/router.py`, `relations/router.py`, `test_payroll.py`, `sqlalchemy`, `session`, `employee_ops/agent.py`, `test_discipline.py`, `test_analytics.py`, `attendance/router.py`, `masterdata.py`, `lifecycle/router.py`, `leave/router.py`, `employee_lifecycle/agent.py`, `identity/router.py`, `reports/service.py`, `pydantic`, `interviews/service.py`, `surveys/router.py`, `test_benefits.py`, `toolkit.py`, `config.py`, `can`, `letters/service.py`, `test_statutory.py`, `grievances/service.py`, `grievances/tools.py`, `reports/router.py`, `monitoring/router.py`, `letters/router.py`, `approvals/router.py`, `routers.py`, `call`, `employees/router.py`, `search_hr_documents`, `test_absences.py`, `supervisor.py`, `test_leave_credits.py`, `submit`, `knowledge/library.py`, `Conflict`, `insights/router.py`, `signatures/router.py`, `threads/router.py`, `liability`, `feedback/router.py`, `audit`, `observability.py`, `json`, `propose_change`, `HR Agent: System Design & Build Plan`, `test_history.py`, `get_my_attendance_summary`, `admin/router.py`, `compliance_monitoring/agent.py`, `test_benefit_plans.py`, `claim`, `list_my_notifications`, `import_csv`, `update_user`, `get_engine`, `re`, `feedback.py`, `week`, `benefits/router.py`, `list_pending_approvals`, `edit`, `announcements/router.py`, `deps.py`, `collect`, `assets/router.py`, `upload_document`, `Enterprise HR Agent — System Architecture & Implementation Plan`, `conflicts.py`, `draft_announcement`, `Complete HRIS + Agentic HR Platform — Extension Plan`, `today`, `test_surveys.py`, `test_letters_signatures.py`, `save_policy`, `reports/library.py`, `publish_direct`?**
  _High betweenness centrality (0.303) - this node is a cross-community bridge._
- **Are the 749 inferred relationships involving `HRRequestContext` (e.g. with `11. Recommended Immediate Next Steps` and `5.1 Tool-to-Service Pattern (Zero Business Logic in Prompts)`) actually correct?**
  _`HRRequestContext` has 749 INFERRED edges - model-reasoned connections that need verification._
- **What connects `graphify`, `obsidian`, `langchain docs` to the rest of the system?**
  _381 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `employee_relations/agent.py` be split into smaller, more focused modules?**
  _Cohesion score 0.06475485661424607 - nodes in this community are weakly interconnected._
- **Why does `HRIS web app (phase H1 of `docs/HRIS_PLAN.md`)` connect `errorText` to `Development.tsx`, `get`, `recruitment/router.py`, `Invalid`, `claim`, `api.ts`, `get_engine`, `re`, `seed/documents.py`, `analytics/router.py`, `NotFound`, `feedback.py`, `payroll/router.py`, `current`, `post`, `performance/router.py`, `session`, `employee_ops/agent.py`, `PersonPage`, `masterdata.py`, `lifecycle/router.py`, `PageParams`, `HRRequestContext`, `MasterDataPage.tsx`, `interviews/service.py`, `today`, `org.ts`, `toolkit.py`, `config.py`, `can`, `PayrollPage.tsx`, `LettersPage.tsx`, `submit`, `Conflict`, `AppShell.tsx`?**
  _High betweenness centrality (0.246) - this node is a cross-community bridge._
- **Are the 5 inferred relationships involving `authorize()` (e.g. with `architecture` and `Rules`) actually correct?**
  _`authorize()` has 5 INFERRED edges - model-reasoned connections that need verification._
- **Should `scripted` be split into smaller, more focused modules?**
  _Cohesion score 0.0671602326811211 - nodes in this community are weakly interconnected._