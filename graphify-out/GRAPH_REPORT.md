# Graph Report - HR_AGENT  (2026-12-06)

## Corpus Check
- 604 files · ~405,035 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 21 file(s) not represented in the graph (top: (none) 9, .j2 5, .ini 1)

## Summary
- 6884 nodes · 23361 edges · 268 communities (195 shown, 73 thin omitted)
- Extraction: 92% EXTRACTED · 8% INFERRED · 0% AMBIGUOUS · INFERRED: 1790 edges (avg confidence: 0.94)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `f9b64f9c`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- employee_relations/agent.py
- scripted
- test_pay_policy.py
- test_hiring.py
- talent/agent.py
- test_interviews.py
- sign_request
- test_recruitment.py
- _describe
- HRRequestContext
- test_leave_approvals.py
- recruitment/router.py
- AGENTS.md
- .mcp.json
- hr-agent
- test_report_jobs.py
- Conflict
- test_lifecycle_relations.py
- minio
- HRIS plan: a traditional HRIS next to the HR agent
- test_performance.py
- api.ts
- _service_months
- tool_call
- test_proactive.py
- discipline/router.py
- seed/documents.py
- _request
- request
- grievances/router.py
- monitoring/tasks.py
- calculate
- Making the HR assistant voice-capable: full plan
- guarded
- post
- SurveysPage.tsx
- analytics/router.py
- leave/tools.py
- performance/router.py
- errorText
- relations/router.py
- HrTable
- get_engine
- alembic
- middleware.py
- policy.py
- AsyncSession
- typing
- sqlalchemy
- test_interview_flow.py
- authorize
- employee_ops/agent.py
- tax.py
- test_discipline.py
- charts.py
- offers.py
- test_analytics.py
- today
- Job description writing
- InterviewJoin.tsx
- attendance/router.py
- compilerOptions
- set_requires_ack
- hr_agent/worker.py
- lifecycle/router.py
- leave/router.py
- employee_lifecycle/agent.py
- get
- Base
- deps.py
- reports/service.py
- test_letters_signatures.py
- payroll/router.py
- package.json
- MasterDataPage.tsx
- pydantic
- knowledge/library.py
- surveys/router.py
- retention/service.py
- test_benefits.py
- workforce_intelligence/agent.py
- services
- beat
- worker
- detectors.py
- Finding
- KPI definitions
- AI interview agent: production plan
- x-hr-agent
- Settings
- interview/worker.py
- redis
- healthcheck
- DisciplinePage.tsx
- can
- 0002_knowledge_base.py
- test_statutory.py
- reassign
- server.py
- employees/router.py
- PayrollPage.tsx
- parse.py
- reports/router.py
- .clock
- monitoring/router.py
- EmptyState
- Charts.tsx
- letters/router.py
- anomalies.py
- livekit
- approvals/router.py
- Architecture
- Headcount forecast
- employees/models.py
- LettersPage.tsx
- supervisor.py
- test_surveys.py
- voice/router.py
- test_leave_credits.py
- get
- Flow
- search_hr_documents
- CLAUDE.md
- now
- AppShell.tsx
- benefits/service.py
- insights/router.py
- isoDay
- build.py
- threads/router.py
- assets/router.py
- 3.2 Complete New & Expanded REST API Surface (`/api/v1`)
- AgentTrace
- run_monitor
- App.tsx
- signatures/router.py
- reports/models.py
- json
- test_absences.py
- system/router.py
- hr_agent/models.py
- HR Agent: System Design & Build Plan
- benefits/models.py
- configure
- admin/router.py
- skills_for
- test_benefit_plans.py
- 3. Scope: modules and capabilities
- list_my_notifications
- claim
- Invalid
- attendance/service.py
- routers.py
- safe_say
- current
- assets/service.py
- 0023_timestamps_with_time_zone.py
- benefits/router.py
- list_pending_approvals
- test_voice.py
- context.py
- sentiment.py
- status.ts
- time
- get_current_date
- login
- observability.py
- announcements/router.py
- propose_revision
- converse
- test_observability.py
- discipline/models.py
- test_leave_year.py
- main.tsx
- session
- attendance/models.py
- trace.py
- upload_document
- Enterprise HR Agent — System Architecture & Implementation Plan
- payments.py
- test_seed.py
- PageParams
- score.py
- dependencies
- forecast.py
- _on_approved
- svc.sh
- ProfilePage.tsx
- config.py
- Skill gaps and training
- devDependencies
- 0031_s1_assignments.py
- lifecycle/models.py
- grievances/models.py
- Attendance help
- fastapi
- Complete HRIS + Agentic HR Platform — Extension Plan
- relations/models.py
- test_reports.py
- Reading monitor findings
- 0034_half_days_absences.py
- scripts
- dbsetup.py
- try_link.py
- entrypoint
- conftest.py
- Appraisal summaries
- 0001_baseline_schema.py
- interviewCode.ts
- 0003_recruitment_screening.py
- 0012_documents_and_assets.py
- CV screening review
- 0017_policy_uploads_ticket_sla_and_comments.py
- 0020_grievance_case_notes.py
- 0022_login_switch_and_indexing_start.py
- 0019_policy_acknowledgements.py
- 0025_interview_language.py
- 0027_goals_feedback_training.py
- 0036_s3_dependants_claims_loans.py
- 0030_s2_payments_wppf.py
- 0041_appeals_holds_receipts.py
- 0033_leave_credits.py
- annual_prorata
- templates.py
- 0035_home_office_payment_checks.py
- sandbox
- _describe
- compute
- ingest.py

## God Nodes (most connected - your core abstractions)
1. `HRRequestContext` - 962 edges
2. `session()` - 352 edges
3. `authorize()` - 290 edges
4. `Invalid` - 286 edges
5. `errorText()` - 255 edges
6. `Conflict` - 246 edges
7. `NotFound` - 211 edges
8. `json()` - 173 edges
9. `EmptyState()` - 156 edges
10. `AuditEvent` - 153 edges

## Surprising Connections (you probably didn't know these)
- `11. Recommended Immediate Next Steps` --references--> `HRRequestContext`  [INFERRED]
  _antigravity_plan.md → src/hr_agent/agents/context.py
- `5.1 Tool-to-Service Pattern (Zero Business Logic in Prompts)` --references--> `HRRequestContext`  [INFERRED]
  _antigravity_plan.md → src/hr_agent/agents/context.py
- `Non-Negotiable Architectural Principles` --references--> `HRRequestContext`  [INFERRED]
  _antigravity_plan.md → src/hr_agent/agents/context.py
- `12. Delivery roadmap` --references--> `HRRequestContext`  [INFERRED]
  claude_plan.md → src/hr_agent/agents/context.py
- `14. Phase 0 checklist` --references--> `HRRequestContext`  [INFERRED]
  claude_plan.md → src/hr_agent/agents/context.py

## Import Cycles
- None detected.

## Communities (268 total, 73 thin omitted)

### Community 0 - "employee_relations/agent.py"
Cohesion: 0.06
Nodes (23): Announcements, Drafting (HR executives), Never, Reading, The HR manager, For HR officers, Grievance intake, If someone is in danger or being harmed now (+15 more)

### Community 1 - "scripted"
Cohesion: 0.03
Nodes (63): register_handlers(), create_app(), BrokenModel, scripted(), c(), chat(), RateLimitedModel, RateLimitError (+55 more)

### Community 2 - "test_pay_policy.py"
Cohesion: 0.18
Nodes (29): approve(), c(), call(), closed_leaver(), ctx_of(), hdr(), q(), record() (+21 more)

### Community 3 - "test_hiring.py"
Cohesion: 0.07
Nodes (58): After, Do not open a ticket for, HR tickets, Open a ticket when, Writing it, an_interview_application(), apply_body(), approved_offer() (+50 more)

### Community 4 - "talent/agent.py"
Cohesion: 0.09
Nodes (18): Candidate decisions, Draft an email, Never, Propose a decision, Role limits, Run a screening batch, spec(), tools_for() (+10 more)

### Community 5 - "test_interviews.py"
Cohesion: 0.19
Nodes (24): at(), bangla_on(), call(), code_of(), ctx_of(), invite(), q(), shortlisted() (+16 more)

### Community 6 - "sign_request"
Cohesion: 0.06
Nodes (20): employment_verification(), verification_letter(), ack_status(), acknowledge(), _bytes(), document_file(), list_documents(), _policy_file() (+12 more)

### Community 7 - "test_recruitment.py"
Cohesion: 0.10
Nodes (48): Controls and evidence, Known limits (reviewers must read), Recruitment screening: bias and fairness checklist (rubric v1), Sign-off, What the screening does, _app(), c(), call() (+40 more)

### Community 9 - "HRRequestContext"
Cohesion: 0.02
Nodes (110): 5. Data model additions (outline), HRRequestContext, describe(), download_monthly_report(), my_report_jobs(), report_job_status(), views(), set_policy() (+102 more)

### Community 10 - "test_leave_approvals.py"
Cohesion: 0.11
Nodes (48): att_restore(), balance(), c(), call(), check(), ctx_of(), delegate_ops(), hdr() (+40 more)

### Community 11 - "recruitment/router.py"
Cohesion: 0.06
Nodes (47): read_capped(), apply(), confirm(), offer_info(), offer_respond(), vacancies(), add_candidate(), ai_interview() (+39 more)

### Community 15 - "test_report_jobs.py"
Cohesion: 0.18
Nodes (21): call(), ctx_of(), hdr(), job_row(), q(), queued(), sandbox(), test_a_job_that_lost_its_worker_reads_as_failed() (+13 more)

### Community 17 - "Conflict"
Cohesion: 0.08
Nodes (32): Conflict, _audit(), calibrate(), _check_dates(), close_cycle(), create_cycle(), _cycle(), cycle_detail() (+24 more)

### Community 18 - "test_lifecycle_relations.py"
Cohesion: 0.09
Nodes (66): allowed_files(), clause_of(), conn(), ctx(), identities(), kb(), run(), test_conflicting_active_policies_both_surface() (+58 more)

### Community 19 - "minio"
Cohesion: 0.22
Nodes (9): MINIO_ROOT_PASSWORD, MINIO_ROOT_USER, command, environment, image, ports, restart, volumes (+1 more)

### Community 20 - "HRIS plan: a traditional HRIS next to the HR agent"
Cohesion: 0.08
Nodes (24): 2. System architecture, 10. Delivery roadmap, 11. Decisions needed from you, 12. Risks, 13. Definition of done for a module, 14. First steps, 15. Reconciliation with `HRIS_EXTENSION_PLAN.md`, 1. Goal (+16 more)

### Community 21 - "test_performance.py"
Cohesion: 0.12
Nodes (46): Forbidden, ask(), c(), call(), code_of(), ctx_of(), decide(), hdr() (+38 more)

### Community 22 - "api.ts"
Cohesion: 0.01
Nodes (340): ackStatus(), activePips(), adjustments(), analyticsViews(), announcementDrafts(), announcements(), ApiError, application() (+332 more)

### Community 24 - "tool_call"
Cohesion: 0.08
Nodes (33): tool_call(), clean_test_tickets(), wipe(), delegate(), login(), stream(), test_policy_search_runs_as_the_callers_role_through_the_agent(), test_rejected_ticket_is_never_created() (+25 more)

### Community 25 - "test_proactive.py"
Cohesion: 0.07
Nodes (59): c(), call(), codes(), ctx_of(), _expire(), hdr(), keys(), q() (+51 more)

### Community 26 - "discipline/router.py"
Cohesion: 0.14
Nodes (31): appeal(), assign(), charge(), close(), decide(), decide_appeal(), file_report(), hearing() (+23 more)

### Community 27 - "seed/documents.py"
Cohesion: 0.13
Nodes (12): get_admin_engine(), cv_sections(), cvs(), employee_docs(), main(), pdf(), policies(), render_cv_docx() (+4 more)

### Community 28 - "_request"
Cohesion: 0.11
Nodes (19): _activate(), add_plan(), _audit(), close_plan(), enrol(), _from_ym(), leave_plan(), _lock() (+11 more)

### Community 29 - "request"
Cohesion: 0.07
Nodes (29): count_held(), list_terminations(), offboarding_preview(), tasks(), _audit(), complete_task(), _complete_workflow(), _create() (+21 more)

### Community 30 - "grievances/router.py"
Cohesion: 0.22
Nodes (15): acknowledge(), add_note(), reassign(), register(), status(), CaseFile, CaseOut, CaseStep (+7 more)

### Community 31 - "monitoring/tasks.py"
Cohesion: 0.11
Nodes (13): run(), generate_report_task(), mark_absences_task(), no_shows_task(), reminders_task(), remind_comp_leave_task(), expire_approvals(), monthly_digest() (+5 more)

### Community 32 - "calculate"
Cohesion: 0.09
Nodes (28): Payroll and performance (Phase 6), export(), net_pay(), _audit(), _bounds(), calculate(), compare(), _describe_run() (+20 more)

### Community 33 - "Making the HR assistant voice-capable: full plan"
Cohesion: 0.10
Nodes (18): 3. How it fits what already exists, 0.1 Scope change (2026-11-29, after the first browser test), 0. Spike results (2026-11-29, fake data only), 10. Tests and evaluation, 11. Phases, 12. Risks, 13. Decisions needed from you, 14. Not verified (+10 more)

### Community 34 - "guarded"
Cohesion: 0.11
Nodes (23): 3.5 Tools per subagent (thin adapters → services), Steps, Never, Performance improvement plans, Proposing a change (HR executive), Reading, spec(), tools_for() (+15 more)

### Community 35 - "post"
Cohesion: 0.02
Nodes (94): acknowledgeFinding(), acknowledgeGrievance(), acknowledgePolicy(), addCandidate(), addDependant(), addPlan(), analyticsQuery(), answer360() (+86 more)

### Community 36 - "SurveysPage.tsx"
Cohesion: 0.07
Nodes (37): createSurvey(), respondSurvey(), sendSignCode(), setSurveyState(), sign(), signaturePath(), kindLabel(), buildTree() (+29 more)

### Community 37 - "analytics/router.py"
Cohesion: 0.24
Nodes (10): make_monthly_report(), query(), start_monthly_report_job(), ColumnOut, MonthlyRequest, QueryOut, QueryRequest, ReportJobOut (+2 more)

### Community 38 - "leave/tools.py"
Cohesion: 0.15
Nodes (14): Workflow B: Leave Request with Asynchronous Manager Approval, Apply, Cancel, Check balances and status, Compensatory days, Explaining validation results, Leave application, Never (+6 more)

### Community 39 - "performance/router.py"
Cohesion: 0.06
Nodes (63): add_goal(), answer_360(), assign(), calibrate(), change_goal(), close_cycle(), create_cycle(), give_feedback() (+55 more)

### Community 40 - "errorText"
Cohesion: 0.04
Nodes (138): noticePath(), policyPath(), reindexPolicy(), retirePolicy(), runReport(), Column, DataTable(), StatusBadge() (+130 more)

### Community 41 - "relations/router.py"
Cohesion: 0.23
Nodes (14): comment(), create(), update(), Comment, Commented, CommentIn, QueueRow, TeamMember (+6 more)

### Community 42 - "HrTable"
Cohesion: 0.08
Nodes (23): HrTable, ContinuousFeedback, DesignationSkill, EmployeeSkill, FeedbackRequest, Goal, GoalCheckin, PerformanceReview (+15 more)

### Community 43 - "get_engine"
Cohesion: 0.11
Nodes (40): get_engine(), test_the_app_login_can_still_append_to_the_audit_log_and_use_the_reader_roles(), test_the_app_login_is_not_a_superuser_and_cannot_bypass_row_level_security(), test_the_app_login_is_refused(), ask(), c(), call(), ctx_of() (+32 more)

### Community 44 - "alembic"
Cohesion: 0.08
Nodes (6): upgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade()

### Community 46 - "middleware.py"
Cohesion: 0.13
Nodes (7): 4. Memory & context engineering, AuditMiddleware, _contains_sensitive_data(), guard_middleware(), PIIGuardMiddleware, SubagentNameMiddleware, spec()

### Community 47 - "policy.py"
Cohesion: 0.06
Nodes (26): counted(), at_version(), Claims, FestivalBonus, FileColumn, Gratuity, GratuityTier, JournalAccounts (+18 more)

### Community 48 - "AsyncSession"
Cohesion: 0.24
Nodes (9): _describe(), _fill(), _letter_file(), _lock(), _on_closed(), _render(), _signed(), _tpl() (+1 more)

### Community 49 - "typing"
Cohesion: 0.08
Nodes (10): downgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade(), downgrade(), upgrade() (+2 more)

### Community 50 - "sqlalchemy"
Cohesion: 0.07
Nodes (19): Rules, downgrade(), upgrade(), DomainError, Expired, NotAllowed, permissions_for(), decide() (+11 more)

### Community 51 - "test_interview_flow.py"
Cohesion: 0.09
Nodes (21): flow(), _Model, says(), test_a_dead_model_asks_for_a_repeat_a_few_times_and_then_stops_asking(), test_a_safe_lead_in_is_spoken_before_the_next_question(), test_an_unsafe_reply_is_not_spoken(), test_decide_returns_none_when_the_model_is_too_slow(), test_decide_sends_the_history_and_returns_the_decision() (+13 more)

### Community 52 - "authorize"
Cohesion: 0.03
Nodes (65): 16. Build log: deviations from this plan (as built), authorize(), get(), retention_preview(), audit_log(), draft(), ApprovalRequest, approval_detail() (+57 more)

### Community 53 - "employee_ops/agent.py"
Cohesion: 0.10
Nodes (17): Claims and loans, HR manager, Never, Payroll, Payroll officer: checking a month, Salary slips (everyone), Settlement estimates (payroll officer), 6. What the voice assistant may do (tool policy) (+9 more)

### Community 54 - "tax.py"
Cohesion: 0.06
Nodes (29): _pay(), liability(), month_end(), _policy_for(), posted(), provision(), save_tax_profile(), absence_deduction() (+21 more)

### Community 55 - "test_discipline.py"
Cohesion: 0.25
Nodes (22): c(), call(), charged_case(), code_of(), ctx_of(), hdr(), heard_case(), q() (+14 more)

### Community 56 - "charts.py"
Cohesion: 0.13
Nodes (18): _c(), _clip(), columns(), _css(), _finish(), fmt_int(), fmt_money(), fmt_pct() (+10 more)

### Community 57 - "offers.py"
Cohesion: 0.05
Nodes (35): add_months(), _by_code(), check_terms(), describe_terms(), for_application(), info(), link_for(), _mac() (+27 more)

### Community 58 - "test_analytics.py"
Cohesion: 0.07
Nodes (32): _html_to_pdf(), _money(), pdf(), render(), _rows(), call(), _clock(), ctx_of() (+24 more)

### Community 59 - "today"
Cohesion: 0.04
Nodes (34): today(), mine(), team(), my_home_office(), my_month(), my_roster(), overtime_month(), roster_week() (+26 more)

### Community 60 - "Job description writing"
Cohesion: 0.29
Nodes (5): Job description layout, Content rules, Job description writing, Never, Steps

### Community 61 - "InterviewJoin.tsx"
Cohesion: 0.19
Nodes (16): voiceToken(), clock(), friendly(), InterviewJoin(), LANGUAGE_NAME, Phase, when(), Who (+8 more)

### Community 62 - "attendance/router.py"
Cohesion: 0.14
Nodes (23): HomeOfficeIn, HomeOfficePolicyIn, import_attendance(), OvertimeApproveIn, RosterIn, save_roster(), HomeOfficeCancelled, HomeOfficeMine (+15 more)

### Community 63 - "compilerOptions"
Cohesion: 0.12
Nodes (15): compilerOptions, isolatedModules, jsx, lib, module, moduleResolution, noEmit, noFallthroughCasesInSwitch (+7 more)

### Community 64 - "set_requires_ack"
Cohesion: 0.10
Nodes (14): set_requires_ack(), evidence(), file(), listing(), mine(), send_code(), cancel(), evidence() (+6 more)

### Community 65 - "hr_agent/worker.py"
Cohesion: 0.08
Nodes (5): fail_stuck(), mark_failed(), fail_stuck_indexing_task(), index_document_task(), policy_ack_reminders_task()

### Community 66 - "lifecycle/router.py"
Cohesion: 0.15
Nodes (22): complete_task(), propose_offboarding(), propose_transfer(), request_termination(), review_termination(), start_onboarding(), withdraw_termination(), CompleteOut (+14 more)

### Community 67 - "leave/router.py"
Cohesion: 0.08
Nodes (35): is_work_day(), cancel(), check(), claim_comp_day(), credit_leave(), set_comp_rules(), submit(), Away (+27 more)

### Community 68 - "employee_lifecycle/agent.py"
Cohesion: 0.11
Nodes (17): Before you start, Never, Onboarding, Report progress, Start it, The checklist (tasks and owners), When it completes, spec() (+9 more)

### Community 69 - "get"
Cohesion: 0.04
Nodes (52): budget_report(), catalogue(), my_training(), given(), my_360_requests(), received(), active_pips(), budget_report() (+44 more)

### Community 70 - "Base"
Cohesion: 0.10
Nodes (18): Base, FinalSettlement, GratuityPosting, Loan, PaymentDetail, PaymentFile, PayPolicy, PayrollAdjustment (+10 more)

### Community 71 - "deps.py"
Cohesion: 0.09
Nodes (20): current_ctx(), discovery(), exchange_code(), issue_token(), _issuer(), _jwks_client(), _signing_key(), TokenError (+12 more)

### Community 72 - "reports/service.py"
Cohesion: 0.15
Nodes (17): Report, _audit(), check(), delete_saved(), export(), _export(), _json(), _name() (+9 more)

### Community 73 - "test_letters_signatures.py"
Cohesion: 0.27
Nodes (22): c(), call(), code_of(), ctx_of(), hdr(), issue_warning(), latest_code(), name_of() (+14 more)

### Community 74 - "payroll/router.py"
Cohesion: 0.06
Nodes (69): calculate_bonus(), change_payment_details(), hand_off(), prepare(), propose_adjustment(), propose_pf_return(), propose_revision(), propose_settlement() (+61 more)

### Community 75 - "package.json"
Cohesion: 0.15
Nodes (12): name, private, type, version, react-dom, react-markdown, remark-gfm, @types/react (+4 more)

### Community 76 - "MasterDataPage.tsx"
Cohesion: 0.17
Nodes (21): addHoliday(), addSkill(), save(), saveDepartment(), saveDesignation(), saveShift(), ActionsHead(), Departments() (+13 more)

### Community 77 - "pydantic"
Cohesion: 0.21
Nodes (9): require_ack(), upload(), AckRequirement, AckStatus, IndexState, Letter, Pending, PolicyRow (+1 more)

### Community 78 - "knowledge/library.py"
Cohesion: 0.04
Nodes (47): fernet(), _keys(), Unavailable, configured(), send(), delete(), _path(), put() (+39 more)

### Community 79 - "surveys/router.py"
Cohesion: 0.27
Nodes (9): close_survey(), create(), open_survey(), respond(), AnswersIn, Question, QuestionIn, SurveyIn (+1 more)

### Community 80 - "retention/service.py"
Cohesion: 0.18
Nodes (8): stored_cv_key(), _cutoff(), preview(), _purge(), _report_files_due(), Rule, run(), retention_task()

### Community 81 - "test_benefits.py"
Cohesion: 0.26
Nodes (23): boss(), c(), call(), ctx_of(), hdr(), pdf(), q(), run_line() (+15 more)

### Community 82 - "workforce_intelligence/agent.py"
Cohesion: 0.05
Nodes (25): Anonymous employee feedback, Never, Steps, Caveats to state when relevant, Generate, Monthly HR report, Never, Present it in chat (+17 more)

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

### Community 87 - "Finding"
Cohesion: 0.29
Nodes (11): contract_expired_active(), daily_overtime(), _f(), leave_entitlement(), minimum_wage(), missing_documents(), probation_length(), safety_training() (+3 more)

### Community 88 - "KPI definitions"
Cohesion: 0.50
Nodes (3): Comparing numbers, KPI definitions, Never

### Community 89 - "AI interview agent: production plan"
Cohesion: 0.11
Nodes (19): 0. What is built (2026-11-30), 10. Data model (new tables, schema `hr`, one Alembic migration), 11. Security and privacy, 12. Capacity and performance, 13. Testing, 14. Observability and operations, 15. Phased plan, 16. Decisions needed (+11 more)

### Community 90 - "x-hr-agent"
Cohesion: 0.25
Nodes (8): x-hr-agent, build, env_file, image, network_mode, restart, user, volumes

### Community 92 - "interview/worker.py"
Cohesion: 0.12
Nodes (9): entrypoint(), left_for_good(), on_left(), load_for_agent(), build_interview_stt(), build_interview_tts(), build_session(), build_stt() (+1 more)

### Community 93 - "redis"
Cohesion: 0.29
Nodes (7): depends_on, redis, worker, condition, condition, depends_on, depends_on

### Community 94 - "healthcheck"
Cohesion: 0.43
Nodes (7): interval, retries, start_period, test, timeout, healthcheck, healthcheck

### Community 95 - "DisciplinePage.tsx"
Cohesion: 0.12
Nodes (19): caseStep(), APPEAL_RESULTS, BY_STATUS, CaseActions(), caseSteps(), FLOW, FLOW_LABELS, LABEL (+11 more)

### Community 96 - "can"
Cohesion: 0.06
Nodes (33): can(), announcements(), drafts(), list_drafts(), list_published(), dashboard(), widgets(), _hr() (+25 more)

### Community 97 - "0002_knowledge_base.py"
Cohesion: 0.09
Nodes (9): upgrade(), upgrade(), downgrade(), upgrade(), upgrade(), downgrade(), upgrade(), upgrade() (+1 more)

### Community 98 - "test_statutory.py"
Cohesion: 0.21
Nodes (19): approve(), c(), call(), code_of(), ctx_of(), hdr(), paid_staff(), q() (+11 more)

### Community 99 - "reassign"
Cohesion: 0.15
Nodes (11): case_file(), cases(), mine(), officers(), _audit(), list_cases(), my_cases(), _officer_roles() (+3 more)

### Community 100 - "server.py"
Cohesion: 0.12
Nodes (7): check_key(), health(), lifespan(), load(), ready(), transcribe(), transcriptions()

### Community 101 - "employees/router.py"
Cohesion: 0.11
Nodes (30): add_department(), add_designation(), add_holiday(), add_shift(), add_skill(), create(), edit(), edit_department() (+22 more)

### Community 102 - "PayrollPage.tsx"
Cohesion: 0.04
Nodes (71): calculateBonus(), downloadExport(), downloadProtected(), journalPath(), paymentFilePath(), payrollExportPath(), payrollStep(), proposeAdjustment() (+63 more)

### Community 103 - "parse.py"
Cohesion: 0.12
Nodes (15): _is_white(), _ocr(), parse_cv(), _parse_docx(), _parse_pdf(), ParsedCV, ParseError, _pdf_visible_and_hidden() (+7 more)

### Community 104 - "reports/router.py"
Cohesion: 0.17
Nodes (17): change_schedule(), delete(), export(), run(), save(), schedule(), update(), ExportIn (+9 more)

### Community 106 - "monitoring/router.py"
Cohesion: 0.33
Nodes (7): acknowledge(), run(), Acknowledge, Acknowledged, Finding, MonitorRow, RunResult

### Community 107 - "EmptyState"
Cohesion: 0.07
Nodes (120): HRIS web app (phase H1 of `docs/HRIS_PLAN.md`), certificatePath(), cvPath(), goalCheckin(), myTaxCertificatePath(), payslipPdfPath(), Drawer(), EmptyState() (+112 more)

### Community 108 - "Charts.tsx"
Cohesion: 0.26
Nodes (19): barPath(), chartValue(), clip(), labelIndices(), lineSegments(), nearestIndex(), niceTicks(), scaleLinear() (+11 more)

### Community 109 - "letters/router.py"
Cohesion: 0.22
Nodes (13): cancel(), draft(), preview(), retire(), save_template(), starters(), LetterIn, LetterOut (+5 more)

### Community 110 - "anomalies.py"
Cohesion: 0.19
Nodes (10): baseline(), duplicate_bank_account(), late_pattern(), _outliers(), overtime_outlier(), pay_jump(), payroll_after_exit(), _people() (+2 more)

### Community 111 - "livekit"
Cohesion: 0.33
Nodes (6): command, image, ports, profiles, restart, livekit

### Community 112 - "approvals/router.py"
Cohesion: 0.35
Nodes (5): decide(), ApprovalView, DecideOut, DecideRequest, MyRequest

### Community 113 - "Architecture"
Cohesion: 0.11
Nodes (19): 7. PostgreSQL Data Model & Entity Relationships, 9.1 Observability, 9.2 Testing Strategy, 9.3 Deployment Topology, 9. Observability, Testing & Deployment, Core Tables & Key Fields, 8. Data model (schema `hr` unless noted), Add a background job (+11 more)

### Community 114 - "Headcount forecast"
Cohesion: 0.50
Nodes (3): Headcount forecast, Rules, Steps

### Community 115 - "employees/models.py"
Cohesion: 0.21
Nodes (10): 2. Current-State Gap Audit (Module by Module), AppUser, Assignment, Department, Designation, Employee, EmployeeDocument, EmploymentHistory (+2 more)

### Community 116 - "LettersPage.tsx"
Cohesion: 0.15
Nodes (19): draftLetter(), letterPath(), previewLetter(), saveTemplate(), AllLetters(), blank, BUILT_IN, DraftLetter() (+11 more)

### Community 117 - "supervisor.py"
Cohesion: 0.12
Nodes (9): build_agent(), build_backend(), build_registry(), tools_for(), lifespan(), get_my_profile(), list_holidays(), build_voice_graph() (+1 more)

### Community 118 - "test_surveys.py"
Cohesion: 0.28
Nodes (16): answer(), c(), call(), ctx_of(), ctx_row(), opened(), q(), sandbox() (+8 more)

### Community 119 - "voice/router.py"
Cohesion: 0.16
Nodes (8): 4. How the worker reaches the agent (two designs), rate_limited(), check(), _limit(), _apply_limit(), _ip(), _limit(), VoiceToken

### Community 120 - "test_leave_credits.py"
Cohesion: 0.27
Nodes (14): approval_for(), boss(), c(), call(), comp_line(), ctx_of(), hdr(), q() (+6 more)

### Community 121 - "get"
Cohesion: 0.09
Nodes (21): _describe(), _enrolment(), listing(), mine(), _plan(), plans(), windows(), all_plans() (+13 more)

### Community 122 - "Flow"
Cohesion: 0.23
Nodes (3): End, Flow, Say

### Community 123 - "search_hr_documents"
Cohesion: 0.12
Nodes (12): HR letters, Never, Other letters, Steps, What you can produce, Do not, Example, Method (+4 more)

### Community 124 - "CLAUDE.md"
Cohesion: 0.40
Nodes (4): frontend, graphify, langchain docs, obsidian

### Community 125 - "now"
Cohesion: 0.05
Nodes (62): local(), now(), check_key(), encrypt(), encrypt_existing(), _on_approved(), publish_direct(), _add_months() (+54 more)

### Community 126 - "AppShell.tsx"
Cohesion: 0.04
Nodes (92): 7. Phased Implementation Roadmap, 9. Immediate First Step (Phase H1 Kickoff Checklist), openProtected(), Chat(), friendly(), Props, Voice, ConfirmCard() (+84 more)

### Community 127 - "benefits/service.py"
Cohesion: 0.27
Nodes (11): _ask(), _describe(), _first_approver(), _lock(), _medical_used(), _on_approved(), _on_closed(), _role() (+3 more)

### Community 128 - "insights/router.py"
Cohesion: 0.26
Nodes (8): headcount(), policy_conflicts(), Backtest, Conflict, Conflicts, Forecast, MonthForecast, Statement

### Community 129 - "isoDay"
Cohesion: 0.06
Nodes (49): approveOvertime(), askHomeOffice(), assignTraining(), claimCompDay(), documentPath(), proposeOffboarding(), proposePip(), proposePromotion() (+41 more)

### Community 130 - "build.py"
Cohesion: 0.11
Nodes (14): create_schema(), backfill(), build(), add_req(), end_for_days(), is_work(), new_emp(), pend() (+6 more)

### Community 131 - "threads/router.py"
Cohesion: 0.15
Nodes (19): agent_for(), create_thread(), list_threads(), post_message(), resume(), _sse(), thread_state(), ApproveDecision (+11 more)

### Community 132 - "assets/router.py"
Cohesion: 0.31
Nodes (9): assign(), register(), retire(), take_back(), AssetIn, AssetOut, AssignIn, Moved (+1 more)

### Community 133 - "3.2 Complete New & Expanded REST API Surface (`/api/v1`)"
Cohesion: 0.14
Nodes (14): 3.1 Follow Existing `docs/ARCHITECTURE.md` Rules Strictly, 3.2 Complete New & Expanded REST API Surface (`/api/v1`), 3. Backend Extension Architecture, A. Identity, Admin & Governance, B. Core HR, Directory & Org Structure (`modules/employees/router.py`), C. Leave Management (`modules/leave/router.py`), D. Attendance & Shifts (`modules/attendance/router.py`), E. Approvals (`modules/approvals/router.py` — extensions) (+6 more)

### Community 135 - "run_monitor"
Cohesion: 0.13
Nodes (10): architecture, findings(), overview(), list_findings(), overview(), permission_for(), _row(), run_monitor() (+2 more)

### Community 136 - "App.tsx"
Cohesion: 0.23
Nodes (13): devLogin(), me(), oidcSignIn(), setToken(), signOut(), App(), Login(), b64url() (+5 more)

### Community 137 - "signatures/router.py"
Cohesion: 0.31
Nodes (7): sign(), CodeSent, Evidence, SignatureOut, SignatureRow, Signed, SignIn

### Community 138 - "reports/models.py"
Cohesion: 0.14
Nodes (5): Letter, LetterTemplate, ReportExport, ReportSchedule, SavedReport

### Community 139 - "json"
Cohesion: 0.07
Nodes (24): ScriptedModel, c(), call(), ctx_of(), hdr(), q(), sandbox(), status() (+16 more)

### Community 140 - "test_absences.py"
Cohesion: 0.32
Nodes (11): c(), call(), code(), ctx_of(), q(), sandbox(), status(), test_a_work_day_with_nothing_recorded_is_absent_and_unpaid() (+3 more)

### Community 141 - "system/router.py"
Cohesion: 0.33
Nodes (4): healthz(), readyz(), StatusOut, ready()

### Community 142 - "hr_agent/models.py"
Cohesion: 0.07
Nodes (21): fk(), ReportJob, Announcement, Asset, AssetAssignment, Feedback, FeedbackReceipt, AiInterview (+13 more)

### Community 143 - "HR Agent: System Design & Build Plan"
Cohesion: 0.07
Nodes (28): 10. Reliability & cost, 11. Testing & evaluation, 12. Delivery roadmap, 13. Decisions needed before Phase 1, 14. Phase 0 checklist, 15. Changes vs `_antigravity_plan.md`, 1. Core principles, 3.1 Department → agent mapping (spec §4) (+20 more)

### Community 144 - "benefits/models.py"
Cohesion: 0.17
Nodes (5): BenefitEnrolment, BenefitPlan, BenefitWindow, Claim, Dependant

### Community 145 - "configure"
Cohesion: 0.19
Nodes (8): configure(), _decode(), _encode(), make_async_engine(), _timestamptz(), prewarm(), make_model(), prewarm()

### Community 146 - "admin/router.py"
Cohesion: 0.22
Nodes (11): change_user(), create_user(), AuditPage, AuditRow, RetentionRule, RetentionView, UserChange, UserIn (+3 more)

### Community 147 - "skills_for"
Cohesion: 0.08
Nodes (21): Anomaly flags, How each flag is made, Never, Present it, Steps, Be careful with these points, Compliance findings, Never (+13 more)

### Community 148 - "test_benefit_plans.py"
Cohesion: 0.25
Nodes (22): c(), call(), ctx_of(), _gratuity_rows(), hdr(), _posting_cases(), q(), run_line() (+14 more)

### Community 149 - "3. Scope: modules and capabilities"
Cohesion: 0.18
Nodes (11): 3.10 Portals (how people see it), 3.1 Core HR (employee master and organisation), 3.2 Recruitment and onboarding (applicant tracking), 3.3 Time, attendance and leave, 3.4 Payroll and compensation, 3.5 Performance, goals and development, 3.6 Benefits, claims, loans and assets, 3.7 Employee relations and compliance (+3 more)

### Community 150 - "list_my_notifications"
Cohesion: 0.20
Nodes (6): Helpdesk and notices, Holidays, Never, Notifications, Tickets, list_my_notifications()

### Community 151 - "claim"
Cohesion: 0.07
Nodes (24): ensure(), ensure_now(), allocate(), available_for(), claim(), _comp_state(), _day_off(), _describe() (+16 more)

### Community 152 - "Invalid"
Cohesion: 0.05
Nodes (39): Invalid, _audit(), _check_role(), create_user(), _describe(), _guard_last(), _on_approved(), _on_closed() (+31 more)

### Community 153 - "attendance/service.py"
Cohesion: 0.06
Nodes (23): holidays(), mark(), _mark(), recheck(), scheduled(), _describe(), _lock(), _on_approved() (+15 more)

### Community 154 - "routers.py"
Cohesion: 0.17
Nodes (8): Card, Widget, submit(), MonthSummary, Received, SubmitFeedback, Summary, TopicSummary

### Community 155 - "safe_say"
Cohesion: 0.16
Nodes (9): 1. What runs where, 2. Findings that shaped the design, 3. API contract (worker → GPU), 4. Configuration, 5. Operating it, 6. Verification, Bilingual AI interview (English / বাংলা), Decision (+1 more)

### Community 156 - "current"
Cohesion: 0.08
Nodes (28): list_loans(), my_loans(), bonus_lines(), propose(), calculate(), note_for(), send(), _describe() (+20 more)

### Community 157 - "assets/service.py"
Cohesion: 0.25
Nodes (11): assets(), mine(), assign(), _audit(), list_assets(), _locked(), mine(), register() (+3 more)

### Community 158 - "0023_timestamps_with_time_zone.py"
Cohesion: 0.39
Nodes (5): _columns(), _convert(), _dependent_views(), downgrade(), upgrade()

### Community 159 - "benefits/router.py"
Cohesion: 0.11
Nodes (37): add_dependant(), add_plan(), ask_loan(), cancel_claim(), cancel_enrolment(), cancel_loan(), close_plan(), close_window() (+29 more)

### Community 160 - "list_pending_approvals"
Cohesion: 0.22
Nodes (6): Explaining and advising, Manager approvals, Never, Show the list, You cannot decide, list_pending_approvals()

### Community 161 - "test_voice.py"
Cohesion: 0.07
Nodes (19): build_for_role(), test_the_assistant_tool_is_a_confirm_action_and_hidden_from_voice(), test_payroll_tools_by_role_and_nothing_that_runs_or_pays_payroll(), test_development_tools_by_role_and_nothing_that_decides(), test_compliance_monitoring_is_offered_to_hr_and_the_payroll_officer_only(), test_the_assistant_cannot_submit_feedback_or_change_a_finding(), test_every_subagent_has_a_skills_folder_with_skills(), test_specs_point_at_existing_skill_folders() (+11 more)

### Community 162 - "context.py"
Cohesion: 0.03
Nodes (31): blocked_by(), allowed_views(), View, _enqueue(), _add_months(), collect(), _q(), variant_of() (+23 more)

### Community 163 - "sentiment.py"
Cohesion: 0.36
Nodes (4): common_words(), score(), words(), _block()

### Community 164 - "status.ts"
Cohesion: 0.50
Nodes (3): BAD, GOOD, WARN

### Community 166 - "get_current_date"
Cohesion: 0.06
Nodes (26): Eligibility (checked by the system, not by you), Never, Privacy, Promotion proposals, Steps, Who can propose, After approval, Money (+18 more)

### Community 167 - "login"
Cohesion: 0.03
Nodes (110): login(), sql(), c(), restore(), test_a_new_login_with_a_privileged_role_starts_as_employee(), test_a_switched_off_login_is_refused_and_nobody_changes_their_own(), test_an_upload_stuck_while_indexing_is_marked_failed(), test_lowering_a_role_is_immediate_and_raising_one_waits_for_the_hr_manager() (+102 more)

### Community 168 - "observability.py"
Cohesion: 0.15
Nodes (9): 9. After the interview, 2. Where we start (how text chat works today), 5. Identity and access (the security core), chat_ctx(), _client(), mask(), run_config(), tracer() (+1 more)

### Community 169 - "announcements/router.py"
Cohesion: 0.32
Nodes (6): draft(), publish(), AnnouncementIn, AnnouncementOut, Drafted, DraftRow

### Community 170 - "propose_revision"
Cohesion: 0.17
Nodes (8): withheld_until(), _check(), _describe(), _latest(), _locked_until(), _on_approved(), _on_closed(), propose_revision()

### Community 171 - "converse"
Cohesion: 0.18
Nodes (8): converse(), agent_quiet(), _sub(), is_speech(), run(), _on_track(), quiet_for(), spoken_part()

### Community 172 - "test_observability.py"
Cohesion: 0.20
Nodes (3): _enable(), test_run_config_uses_masking_client_and_no_duplicate_tracer(), trace_off()

### Community 173 - "discipline/models.py"
Cohesion: 0.20
Nodes (4): DisciplinaryCase, DisciplinaryEvent, DisciplinePolicy, IncrementHold

### Community 174 - "test_leave_year.py"
Cohesion: 0.24
Nodes (6): emp(), test_carry_forward_counts_a_year_in_which_the_person_never_opened_leave(), scenario(), test_next_year_opens_in_december_without_carry_forward_and_adds_it_once_the_year_is_over(), scenario(), write()

### Community 175 - "main.tsx"
Cohesion: 0.31
Nodes (8): App, CareersConfirm, CareersPage, InterviewJoin, OfferPage, page, queries, Root()

### Community 176 - "session"
Cohesion: 0.04
Nodes (66): session(), NotFound, main(), list_users(), _finish(), recent(), run(), start() (+58 more)

### Community 177 - "attendance/models.py"
Cohesion: 0.22
Nodes (4): AttendanceRecord, HomeOfficePolicy, HomeOfficeRequest, Roster

### Community 178 - "trace.py"
Cohesion: 0.24
Nodes (4): _short(), event(), stream_events(), text_of()

### Community 179 - "upload_document"
Cohesion: 0.20
Nodes (4): job_on(), org_on(), remove_holiday(), upload_document()

### Community 181 - "Enterprise HR Agent — System Architecture & Implementation Plan"
Cohesion: 0.08
Nodes (24): 10. Phased Implementation Roadmap (MVP → Full Enterprise), 11. Recommended Immediate Next Steps, 1. Executive Summary & Core Engineering Principles, 2. High-Level System Architecture, 3.1 Department-to-Subagent Mapping, 3.2 Exact LangChain Deep Agents Implementation Blueprint, 3.3 Multi-Agent Workflow Examples, 3. Multi-Agent Architecture (LangChain Deep Agents) (+16 more)

### Community 182 - "payments.py"
Cohesion: 0.07
Nodes (31): blind_index(), decrypt(), mask(), case_file(), _officer_case(), render(), _audit(), _build() (+23 more)

### Community 183 - "test_seed.py"
Cohesion: 0.26
Nodes (11): one(), q(), test_all_roles_have_a_user(), test_headcount(), test_leave_balances_sane(), test_no_attendance_after_exit_or_before_join(), test_org_tree_is_valid(), test_payroll_arithmetic_and_planted_errors() (+3 more)

### Community 184 - "PageParams"
Cohesion: 0.18
Nodes (8): 4.1 Backend, 4.2 Frontend, 4.3 How the agent and the HRIS fit together, 4. Architecture decisions, Page, page_params(), PageParams, users()

### Community 186 - "dependencies"
Cohesion: 0.25
Nodes (8): dependencies, livekit-client, react, react-dom, react-markdown, react-router-dom, remark-gfm, @tanstack/react-query

### Community 187 - "forecast.py"
Cohesion: 0.16
Nodes (8): clauses(), find_conflicts(), Topic, value_in(), _add_months(), backtest(), forecast_headcount(), project()

### Community 188 - "_on_approved"
Cohesion: 0.40
Nodes (4): _budget(), _describe(), _on_approved(), _on_closed()

### Community 190 - "ProfilePage.tsx"
Cohesion: 0.36
Nodes (7): CODED, MyAssets(), PhoneForm(), ProfilePage(), show(), SHOWN, MyRecord

### Community 191 - "config.py"
Cohesion: 0.12
Nodes (14): as_employee(), as_role(), c(), cycle(), drop_cycle(), emp(), sandbox(), test_360_answers_reach_the_person_without_names_and_only_from_three() (+6 more)

### Community 192 - "Skill gaps and training"
Cohesion: 0.29
Nodes (6): Assigning (HR only), Mandatory training, Never, Recommendations, Skill gaps, Skill gaps and training

### Community 193 - "devDependencies"
Cohesion: 0.29
Nodes (7): devDependencies, @types/react, @types/react-dom, typescript, vite, @vitejs/plugin-react, vitest

### Community 195 - "lifecycle/models.py"
Cohesion: 0.29
Nodes (3): HrTask, Termination, Workflow

### Community 198 - "Attendance help"
Cohesion: 0.33
Nodes (5): Attendance help, Get the data, Never, Rules to explain (cite the policy through the knowledge specialist if asked for the source), Statuses

### Community 199 - "fastapi"
Cohesion: 0.17
Nodes (12): info(), join(), CodeIn, InfoOut, JoinIn, JoinOut, TranscriptOut, TurnOut (+4 more)

### Community 202 - "Complete HRIS + Agentic HR Platform — Extension Plan"
Cohesion: 0.11
Nodes (11): 1. Strategic Architecture: One Core, Two Experiences, 4. Database Schema Extensions (Migrations `0010`–`0013`), 5.1 Technology Choices (Minimal & Battle-Tested), 5.2 Unified App Shell Layout, 5.3 Frontend Folder Structure, 5.4 Role-Based Navigation Matrix (Driven by `GET /me -> permissions`), 5. Traditional HRIS Frontend Architecture (`frontend/`), 6. How the HR Agent Integrates as an "Agentic Service" (+3 more)

### Community 204 - "test_reports.py"
Cohesion: 0.20
Nodes (16): call(), ctx_of(), keys(), _now(), q(), sandbox(), test_a_schedule_exports_as_its_owner_and_pauses_when_they_may_not(), test_each_role_gets_its_own_dashboard_and_one_audit_row() (+8 more)

### Community 207 - "Reading monitor findings"
Cohesion: 0.50
Nodes (3): Never, Presenting, Reading monitor findings

### Community 208 - "0034_half_days_absences.py"
Cohesion: 0.83
Nodes (3): downgrade(), _retype(), upgrade()

### Community 209 - "scripts"
Cohesion: 0.33
Nodes (6): scripts, build, dev, preview, test, typecheck

### Community 210 - "dbsetup.py"
Cohesion: 0.33
Nodes (3): _admin_dsn(), _langgraph_tables(), main()

### Community 211 - "try_link.py"
Cohesion: 0.60
Nodes (3): book(), cleanup(), main()

### Community 212 - "entrypoint"
Cohesion: 0.33
Nodes (3): identity_by_user_id(), context_for(), entrypoint()

### Community 216 - "Appraisal summaries"
Cohesion: 0.50
Nodes (3): Appraisal summaries, Never, Who sees what

### Community 240 - "CV screening review"
Cohesion: 0.29
Nodes (6): CV screening review, Flags, Limits to mention when it matters, Never, Presenting results, What the score means (rubric v1, advisory)

### Community 265 - "compute"
Cohesion: 0.10
Nodes (17): balance(), _credits(), _describe(), _on_closed(), _ready(), _year(), percent_of(), _by_item() (+9 more)

### Community 266 - "ingest.py"
Cohesion: 0.13
Nodes (11): aembed_query(), embed_passages(), embed_query(), _model(), chunk(), ingest(), read_lines(), index_document() (+3 more)

## Knowledge Gaps
- **401 isolated node(s):** `reference-langchain`, `name`, `private`, `version`, `type` (+396 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 1805 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **73 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `HRRequestContext` connect `HRRequestContext` to `employee_relations/agent.py`, `test_pay_policy.py`, `test_hiring.py`, `talent/agent.py`, `test_interviews.py`, `sign_request`, `test_recruitment.py`, `test_leave_approvals.py`, `recruitment/router.py`, `test_report_jobs.py`, `Conflict`, `test_lifecycle_relations.py`, `HRIS plan: a traditional HRIS next to the HR agent`, `test_performance.py`, `test_proactive.py`, `discipline/router.py`, `_request`, `request`, `grievances/router.py`, `calculate`, `guarded`, `analytics/router.py`, `leave/tools.py`, `performance/router.py`, `relations/router.py`, `get_engine`, `policy.py`, `sqlalchemy`, `authorize`, `employee_ops/agent.py`, `tax.py`, `test_discipline.py`, `offers.py`, `test_analytics.py`, `today`, `attendance/router.py`, `set_requires_ack`, `lifecycle/router.py`, `leave/router.py`, `employee_lifecycle/agent.py`, `get`, `deps.py`, `reports/service.py`, `test_letters_signatures.py`, `payroll/router.py`, `pydantic`, `knowledge/library.py`, `surveys/router.py`, `test_benefits.py`, `workforce_intelligence/agent.py`, `interview/worker.py`, `can`, `test_statutory.py`, `reassign`, `employees/router.py`, `reports/router.py`, `monitoring/router.py`, `letters/router.py`, `approvals/router.py`, `Architecture`, `supervisor.py`, `test_surveys.py`, `voice/router.py`, `test_leave_credits.py`, `get`, `search_hr_documents`, `now`, `benefits/service.py`, `insights/router.py`, `threads/router.py`, `assets/router.py`, `run_monitor`, `signatures/router.py`, `json`, `test_absences.py`, `HR Agent: System Design & Build Plan`, `admin/router.py`, `skills_for`, `test_benefit_plans.py`, `list_my_notifications`, `claim`, `Invalid`, `attendance/service.py`, `routers.py`, `current`, `assets/service.py`, `benefits/router.py`, `list_pending_approvals`, `context.py`, `observability.py`, `announcements/router.py`, `propose_revision`, `session`, `upload_document`, `Enterprise HR Agent — System Architecture & Implementation Plan`, `payments.py`, `PageParams`, `forecast.py`, `fastapi`, `Complete HRIS + Agentic HR Platform — Extension Plan`, `test_reports.py`, `try_link.py`, `entrypoint`, `compute`?**
  _High betweenness centrality (0.321) - this node is a cross-community bridge._
- **Are the 829 inferred relationships involving `HRRequestContext` (e.g. with `11. Recommended Immediate Next Steps` and `5.1 Tool-to-Service Pattern (Zero Business Logic in Prompts)`) actually correct?**
  _`HRRequestContext` has 829 INFERRED edges - model-reasoned connections that need verification._
- **What connects `reference-langchain`, `name`, `private` to the rest of the system?**
  _401 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `employee_relations/agent.py` be split into smaller, more focused modules?**
  _Cohesion score 0.06280193236714976 - nodes in this community are weakly interconnected._
- **Why does `HRIS web app (phase H1 of `docs/HRIS_PLAN.md`)` connect `EmptyState` to `HRRequestContext`, `compute`, `recruitment/router.py`, `configure`, `Conflict`, `api.ts`, `claim`, `Invalid`, `seed/documents.py`, `_request`, `calculate`, `context.py`, `analytics/router.py`, `performance/router.py`, `errorText`, `get_engine`, `session`, `authorize`, `employee_ops/agent.py`, `PageParams`, `today`, `ProfilePage.tsx`, `lifecycle/router.py`, `get`, `payroll/router.py`, `knowledge/library.py`, `can`, `PayrollPage.tsx`, `parse.py`, `Architecture`, `LettersPage.tsx`, `now`, `AppShell.tsx`?**
  _High betweenness centrality (0.277) - this node is a cross-community bridge._
- **Are the 5 inferred relationships involving `authorize()` (e.g. with `architecture` and `Rules`) actually correct?**
  _`authorize()` has 5 INFERRED edges - model-reasoned connections that need verification._
- **Should `scripted` be split into smaller, more focused modules?**
  _Cohesion score 0.034324942791762014 - nodes in this community are weakly interconnected._