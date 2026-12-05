# Graph Report - HR_AGENT  (2026-12-05)

## Corpus Check
- 572 files · ~375,816 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 21 file(s) not represented in the graph (top: (none) 9, .j2 5, .ini 1)

## Summary
- 6561 nodes · 21208 edges · 222 communities (172 shown, 50 thin omitted)
- Extraction: 92% EXTRACTED · 8% INFERRED · 0% AMBIGUOUS · INFERRED: 1711 edges (avg confidence: 0.94)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `8598523c`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- subagents/__init__.py
- MyReviewPage.tsx
- test_pay_policy.py
- test_hiring.py
- talent/agent.py
- test_interviews.py
- test_knowledge.py
- test_recruitment.py
- lifecycle/service.py
- get
- get_engine
- recruitment/router.py
- AGENTS.md
- .mcp.json
- hr-agent
- test_report_jobs.py
- HRRequestContext
- offers.py
- minio
- HRIS plan: a traditional HRIS next to the HR agent
- test_lifecycle_relations.py
- api.ts
- Invalid
- fakes.py
- test_proactive.py
- discipline/router.py
- seed/documents.py
- analytics/router.py
- test_statutory.py
- grievances/router.py
- payroll/router.py
- payroll/service.py
- Making the HR assistant voice-capable: full plan
- guarded
- post
- Chat.tsx
- forecast.py
- slip.py
- performance/schemas.py
- payments.py
- relations/router.py
- PayrollPage.tsx
- test_payroll.py
- plans.py
- controller.py
- policy.py
- monitoring/tasks.py
- SurveysPage.tsx
- core/__init__.py
- test_interview_flow.py
- routers.py
- employee_ops/agent.py
- wppf.py
- test_discipline.py
- post
- test_skills.py
- test_analytics.py
- sqlalchemy
- Job description writing
- main.tsx
- attendance/router.py
- compilerOptions
- interview/selftest.py
- hr_agent/worker.py
- lifecycle/router.py
- leave/router.py
- middleware.py
- performance/router.py
- Base
- asyncio
- q
- Finding
- payroll/schemas.py
- package.json
- MasterDataPage.tsx
- pydantic
- interviews/service.py
- surveys/router.py
- retention/service.py
- test_benefits.py
- toolkit.py
- services
- beat
- worker
- detectors.py
- db.py
- KPI definitions
- AI interview agent: production plan
- x-hr-agent
- Settings
- interview/worker.py
- redis
- healthcheck
- compliance.py
- history.py
- pytest
- auth.py
- grievances/service.py
- deps.py
- employee_relations/agent.py
- BenefitsPage.tsx
- parse.py
- entrypoint
- test_voice.py
- monitoring/router.py
- LettersPage.tsx
- monitoring/service.py
- letters/router.py
- test_hris_relations_console.py
- livekit
- approvals/router.py
- sql_guard.py
- Headcount forecast
- generate
- employees/router.py
- call
- test_absences.py
- re
- test_leave_credits.py
- benefits/service.py
- server.py
- ingest.py
- CLAUDE.md
- Conflict
- AppShell.tsx
- claim
- insights/router.py
- signatures/router.py
- build
- threads/router.py
- test_s1_time.py
- 3.2 Complete New & Expanded REST API Surface (`/api/v1`)
- AgentTrace
- feedback/router.py
- errorText
- notifications/router.py
- emp
- add_goal
- humanize
- json
- build.py
- HR Agent: System Design & Build Plan
- test_history.py
- get_my_attendance_summary
- admin/router.py
- compliance_monitoring/agent.py
- test_benefit_plans.py
- test_documents.py
- list_my_notifications
- edit
- build_for_role
- test_home_office.py
- interview_rules.py
- test_development.py
- Reading monitor findings
- dataclasses
- mail.py
- benefits/router.py
- publish_direct
- listing
- list_pending_approvals
- sentiment.py
- Skill gaps and training
- Cases
- test_hris_oidc.py
- conftest.py
- observability.py
- announcements/router.py
- interviews/router.py
- conn
- set_reviewer
- _budget
- upload_certificate
- Appraisal summaries
- CV screening review
- calibrate
- scripted
- get
- request_enrolment
- Enterprise HR Agent — System Architecture & Implementation Plan
- test_a_failed_celery_monitor_is_swallowed_and_recorded
- svc.sh
- login
- 3. Scope: modules and capabilities
- PageParams
- today
- get_current_date

## God Nodes (most connected - your core abstractions)
1. `HRRequestContext` - 912 edges
2. `session()` - 338 edges
3. `authorize()` - 278 edges
4. `Invalid` - 270 edges
5. `Conflict` - 243 edges
6. `errorText()` - 232 edges
7. `NotFound` - 203 edges
8. `json()` - 165 edges
9. `humanize()` - 152 edges
10. `AuditEvent` - 150 edges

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

## Communities (222 total, 50 thin omitted)

### Community 0 - "subagents/__init__.py"
Cohesion: 0.06
Nodes (20): HR letters, Never, Other letters, Steps, What you can produce, After, Do not open a ticket for, HR tickets (+12 more)

### Community 1 - "MyReviewPage.tsx"
Cohesion: 0.07
Nodes (40): calibrate(), createCycle(), cycleDetail(), cycleStep(), deleteCycle(), goalCheckin(), goalCheckins(), managerGoals() (+32 more)

### Community 2 - "test_pay_policy.py"
Cohesion: 0.20
Nodes (27): approve(), c(), call(), closed_leaver(), ctx_of(), hdr(), q(), record() (+19 more)

### Community 3 - "test_hiring.py"
Cohesion: 0.18
Nodes (25): an_interview_application(), apply_body(), approved_offer(), booked_interview(), c(), call(), code_of(), ctx_of() (+17 more)

### Community 4 - "talent/agent.py"
Cohesion: 0.09
Nodes (18): Candidate decisions, Draft an email, Never, Propose a decision, Role limits, Run a screening batch, spec(), tools_for() (+10 more)

### Community 5 - "test_interviews.py"
Cohesion: 0.17
Nodes (26): at(), bangla_on(), call(), code_of(), ctx_of(), invite(), q(), queued() (+18 more)

### Community 6 - "test_knowledge.py"
Cohesion: 0.22
Nodes (15): allowed_files(), clause_of(), ctx(), identities(), run(), test_conflicting_active_policies_both_surface(), test_golden_questions_cite_the_right_clause(), test_holiday_question_finds_the_calendar() (+7 more)

### Community 7 - "test_recruitment.py"
Cohesion: 0.10
Nodes (48): Controls and evidence, Known limits (reviewers must read), Recruitment screening: bias and fairness checklist (rubric v1), Sign-off, What the screening does, _app(), c(), call() (+40 more)

### Community 8 - "lifecycle/service.py"
Cohesion: 0.12
Nodes (22): create(), count_held(), _audit(), complete_task(), _complete_workflow(), _create(), _describe(), _employee() (+14 more)

### Community 9 - "get"
Cohesion: 0.08
Nodes (28): 5. Data model additions (outline), loans(), discrepancies(), download_payment_file(), export(), _file(), get_policy(), journal() (+20 more)

### Community 10 - "get_engine"
Cohesion: 0.11
Nodes (49): get_engine(), att_restore(), balance(), c(), call(), check(), ctx_of(), delegate_ops() (+41 more)

### Community 11 - "recruitment/router.py"
Cohesion: 0.05
Nodes (54): read_capped(), apply(), confirm(), offer_info(), offer_respond(), vacancies(), add_candidate(), ai_interview() (+46 more)

### Community 15 - "test_report_jobs.py"
Cohesion: 0.18
Nodes (21): call(), ctx_of(), hdr(), job_row(), q(), queued(), sandbox(), test_a_job_that_lost_its_worker_reads_as_failed() (+13 more)

### Community 17 - "HRRequestContext"
Cohesion: 0.02
Nodes (184): HRRequestContext, session(), NotFound, authorize(), can(), permissions_for(), _execute(), _jsonable() (+176 more)

### Community 18 - "offers.py"
Cohesion: 0.07
Nodes (25): add_months(), _by_code(), check_terms(), create_on_approval(), describe_terms(), for_application(), hire(), info() (+17 more)

### Community 19 - "minio"
Cohesion: 0.22
Nodes (9): MINIO_ROOT_PASSWORD, MINIO_ROOT_USER, command, environment, image, ports, restart, volumes (+1 more)

### Community 20 - "HRIS plan: a traditional HRIS next to the HR agent"
Cohesion: 0.07
Nodes (26): 2. System architecture, 1. Strategic Architecture: One Core, Two Experiences, Core Principle: Zero Duplicated Business Logic, 10. Delivery roadmap, 11. Decisions needed from you, 12. Risks, 13. Definition of done for a module, 14. First steps (+18 more)

### Community 21 - "test_lifecycle_relations.py"
Cohesion: 0.07
Nodes (95): Forbidden, c(), call(), ctx_in(), ctx_of(), decide(), _default_type(), finish_all_tasks() (+87 more)

### Community 22 - "api.ts"
Cohesion: 0.02
Nodes (246): activePips(), analyticsViews(), announcementDrafts(), announcements(), appraisals(), appraisalSummary(), auditLog(), benefitPlans() (+238 more)

### Community 23 - "Invalid"
Cohesion: 0.07
Nodes (33): Invalid, _audit(), audit_log(), _check_role(), create_user(), _describe(), _guard_last(), list_users() (+25 more)

### Community 24 - "fakes.py"
Cohesion: 0.07
Nodes (37): tool_call(), test_every_application_timestamp_column_has_a_time_zone(), test_times_come_back_in_company_time_and_a_typed_time_means_company_time(), clean_test_tickets(), wipe(), delegate(), login(), stream() (+29 more)

### Community 25 - "test_proactive.py"
Cohesion: 0.08
Nodes (13): c(), _expire(), hdr(), sandbox(), test_celery_task_runs_a_monitor_end_to_end(), test_feedback_endpoints(), test_feedback_tables_have_no_way_to_name_the_sender(), test_findings_endpoints() (+5 more)

### Community 26 - "discipline/router.py"
Cohesion: 0.11
Nodes (37): appeal(), assign(), case(), cases(), charge(), close(), decide(), decide_appeal() (+29 more)

### Community 27 - "seed/documents.py"
Cohesion: 0.14
Nodes (11): cv_sections(), cvs(), employee_docs(), main(), pdf(), policies(), render_cv_docx(), render_cv_pdf() (+3 more)

### Community 28 - "analytics/router.py"
Cohesion: 0.13
Nodes (17): allowed_views(), describe(), View, download_monthly_report(), make_monthly_report(), my_report_jobs(), query(), report_job_status() (+9 more)

### Community 29 - "test_statutory.py"
Cohesion: 0.21
Nodes (19): approve(), c(), call(), code_of(), ctx_of(), hdr(), paid_staff(), q() (+11 more)

### Community 30 - "grievances/router.py"
Cohesion: 0.16
Nodes (19): acknowledge(), add_note(), case_file(), cases(), mine(), officers(), reassign(), register() (+11 more)

### Community 31 - "payroll/router.py"
Cohesion: 0.09
Nodes (25): DetailsIn, calculate_bonus(), change_payment_details(), hand_off(), prepare(), propose_adjustment(), propose_pf_return(), propose_revision() (+17 more)

### Community 32 - "payroll/service.py"
Cohesion: 0.04
Nodes (56): Payroll and performance (Phase 6), approved_for(), bonus_lines(), _service_months(), _pay(), salary(), balance(), liability() (+48 more)

### Community 33 - "Making the HR assistant voice-capable: full plan"
Cohesion: 0.10
Nodes (18): 3. How it fits what already exists, 0.1 Scope change (2026-11-29, after the first browser test), 0. Spike results (2026-11-29, fake data only), 10. Tests and evaluation, 11. Phases, 12. Risks, 13. Decisions needed from you, 14. Not verified (+10 more)

### Community 34 - "guarded"
Cohesion: 0.10
Nodes (22): Steps, Never, Performance improvement plans, Proposing a change (HR executive), Reading, spec(), tools_for(), guarded() (+14 more)

### Community 35 - "post"
Cohesion: 0.02
Nodes (122): HRIS web app (phase H1 of `docs/HRIS_PLAN.md`), acknowledgeGrievance(), acknowledgePolicy(), ackStatus(), addCandidate(), analyticsQuery(), answer360(), application() (+114 more)

### Community 36 - "Chat.tsx"
Cohesion: 0.05
Nodes (50): 7. Phased Implementation Roadmap, createThread(), interviewJoin(), listThreads(), myTaxCertificatePath(), openProtected(), orgAsOf(), payslipPdfPath() (+42 more)

### Community 37 - "forecast.py"
Cohesion: 0.07
Nodes (26): _c(), _clip(), columns(), _css(), _finish(), fmt_int(), fmt_money(), fmt_pct() (+18 more)

### Community 38 - "slip.py"
Cohesion: 0.31
Nodes (5): payslip_pdf(), _money(), pdf(), render(), _rows()

### Community 39 - "performance/schemas.py"
Cohesion: 0.13
Nodes (27): Answer360, BudgetRow, Calibrated, Checkin, CheckinIn, Course, Cycle, CycleBase (+19 more)

### Community 40 - "payments.py"
Cohesion: 0.08
Nodes (35): blind_index(), check_key(), decrypt(), encrypt_existing(), fernet(), _keys(), mask(), _audit() (+27 more)

### Community 41 - "relations/router.py"
Cohesion: 0.16
Nodes (18): comment(), create(), mine(), queue(), team(), ticket(), update(), Comment (+10 more)

### Community 42 - "PayrollPage.tsx"
Cohesion: 0.04
Nodes (77): adjustments(), calculateBonus(), changePaymentDetails(), downloadProtected(), gratuityProvision(), journalPath(), leaveEncashment(), paymentDetails() (+69 more)

### Community 43 - "test_payroll.py"
Cohesion: 0.14
Nodes (36): Rules the guard enforces, ask(), call(), ctx_of(), employee_in_run(), hdr(), prepared(), q() (+28 more)

### Community 44 - "plans.py"
Cohesion: 0.11
Nodes (25): _activate(), add_plan(), _audit(), cancel(), close_plan(), close_window(), _describe(), enrol() (+17 more)

### Community 46 - "controller.py"
Cohesion: 0.09
Nodes (14): 1. What runs where, 2. Findings that shaped the design, 3. API contract (worker → GPU), 4. Configuration, 5. Operating it, 6. Verification, Bilingual AI interview (English / বাংলা), Decision (+6 more)

### Community 47 - "policy.py"
Cohesion: 0.07
Nodes (21): counted(), at_version(), Claims, FestivalBonus, FileColumn, Gratuity, GratuityTier, JournalAccounts (+13 more)

### Community 48 - "monitoring/tasks.py"
Cohesion: 0.09
Nodes (17): run(), no_shows_task(), reminders_task(), send_invite_task(), remind_comp_leave_task(), expire_approvals(), monthly_digest(), purge_feedback() (+9 more)

### Community 49 - "SurveysPage.tsx"
Cohesion: 0.13
Nodes (23): createSurvey(), respondSurvey(), setSurveyState(), surveyResults(), AllSurveys(), AnswerForm(), Answers, answersProblem() (+15 more)

### Community 50 - "core/__init__.py"
Cohesion: 0.03
Nodes (53): DomainError, Expired, ApprovalRequest, close(), count_mine_pending(), count_pending(), decide(), _decide() (+45 more)

### Community 51 - "test_interview_flow.py"
Cohesion: 0.09
Nodes (21): flow(), _Model, says(), test_a_dead_model_asks_for_a_repeat_a_few_times_and_then_stops_asking(), test_a_safe_lead_in_is_spoken_before_the_next_question(), test_an_unsafe_reply_is_not_spoken(), test_decide_returns_none_when_the_model_is_too_slow(), test_decide_sends_the_history_and_returns_the_decision() (+13 more)

### Community 52 - "routers.py"
Cohesion: 0.15
Nodes (6): dashboard(), Card, healthz(), readyz(), StatusOut, ready()

### Community 53 - "employee_ops/agent.py"
Cohesion: 0.07
Nodes (33): 3.3 Multi-Agent Workflow Examples, Workflow A: Cross-Department Onboarding (Parallel Delegation), Workflow B: Leave Request with Asynchronous Manager Approval, 3.5 Tools per subagent (thin adapters → services), Apply, Cancel, Check balances and status, Compensatory days (+25 more)

### Community 54 - "wppf.py"
Cohesion: 0.06
Nodes (32): _credits(), _describe(), _on_closed(), propose_return(), _year(), my_tax(), save_tax_year(), fiscal_months() (+24 more)

### Community 55 - "test_discipline.py"
Cohesion: 0.07
Nodes (61): Interviewer, c(), call(), charged_case(), code_of(), ctx_of(), hdr(), heard_case() (+53 more)

### Community 56 - "post"
Cohesion: 0.10
Nodes (19): answer_360(), assign(), close_cycle(), create_cycle(), give_feedback(), goal_checkin(), manager_review(), open_cycle() (+11 more)

### Community 57 - "test_skills.py"
Cohesion: 0.16
Nodes (11): parse(), Recording, run_delegation(), skill_files(), system_text(), test_a_skill_file_is_readable_through_the_read_only_company_route(), test_each_subagent_sees_its_own_skills_and_not_the_others(), test_skill_follows_the_agent_skills_format() (+3 more)

### Community 58 - "test_analytics.py"
Cohesion: 0.10
Nodes (28): c(), call(), _clock(), ctx_of(), hdr(), q(), stream(), test_a_slow_query_is_cancelled_by_the_timeout() (+20 more)

### Community 59 - "sqlalchemy"
Cohesion: 0.03
Nodes (52): upgrade(), upgrade(), downgrade(), upgrade(), downgrade(), upgrade(), upgrade(), upgrade() (+44 more)

### Community 60 - "Job description writing"
Cohesion: 0.29
Nodes (5): Job description layout, Content rules, Job description writing, Never, Steps

### Community 61 - "main.tsx"
Cohesion: 0.07
Nodes (42): ApiError, authConfig, careersApply(), careersConfirm(), careersVacancies(), devLogin(), getToken(), interviewInfo() (+34 more)

### Community 62 - "attendance/router.py"
Cohesion: 0.09
Nodes (32): approve_overtime(), ask_home_office(), cancel_home_office(), HomeOfficeIn, HomeOfficePolicyIn, import_attendance(), my_home_office(), my_month() (+24 more)

### Community 63 - "compilerOptions"
Cohesion: 0.12
Nodes (15): compilerOptions, isolatedModules, jsx, lib, module, moduleResolution, noEmit, noFallthroughCasesInSwitch (+7 more)

### Community 64 - "interview/selftest.py"
Cohesion: 0.09
Nodes (11): decide(), converse(), agent_quiet(), _sub(), is_speech(), run(), _on_track(), quiet_for() (+3 more)

### Community 65 - "hr_agent/worker.py"
Cohesion: 0.08
Nodes (7): generate_report_task(), mark_absences_task(), fail_stuck(), mark_failed(), fail_stuck_indexing_task(), index_document_task(), policy_ack_reminders_task()

### Community 66 - "lifecycle/router.py"
Cohesion: 0.11
Nodes (27): complete_task(), list_terminations(), offboarding_preview(), propose_offboarding(), propose_transfer(), request_termination(), review_termination(), start_onboarding() (+19 more)

### Community 67 - "leave/router.py"
Cohesion: 0.12
Nodes (24): calendar(), cancel(), check(), claim_comp_day(), credit_leave(), my_balances(), my_credits(), my_requests() (+16 more)

### Community 68 - "middleware.py"
Cohesion: 0.07
Nodes (23): 4. Memory & context engineering, Before you start, Never, Onboarding, Report progress, Start it, The checklist (tasks and owners), When it completes (+15 more)

### Community 69 - "performance/router.py"
Cohesion: 0.12
Nodes (25): active_pips(), budget_report(), course_catalogue(), cycle(), cycles(), download_certificate(), feedback_given(), feedback_received() (+17 more)

### Community 70 - "Base"
Cohesion: 0.04
Nodes (88): 2. Current-State Gap Audit (Module by Module), Base, HrTable, ReportJob, Announcement, Asset, AssetAssignment, AttendanceRecord (+80 more)

### Community 71 - "asyncio"
Cohesion: 0.15
Nodes (12): current_ctx(), identity_by_email(), auth_config(), dev_token(), me(), oidc_token(), AuthConfig, DevLogin (+4 more)

### Community 72 - "q"
Cohesion: 0.22
Nodes (25): codes(), keys(), q(), run(), test_a_case_one_working_day_late_is_only_a_reminder(), test_a_failing_monitor_is_logged_without_data_and_raises_nothing_new(), test_a_second_run_tells_nobody_again(), test_acknowledging_a_case_clears_its_finding() (+17 more)

### Community 73 - "Finding"
Cohesion: 0.21
Nodes (11): baseline(), duplicate_bank_account(), late_pattern(), _outliers(), overtime_outlier(), pay_jump(), payroll_after_exit(), _people() (+3 more)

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
Cohesion: 0.10
Nodes (19): 7. PostgreSQL Data Model & Entity Relationships, Core Tables & Key Fields, acknowledge(), acks(), document_file(), documents(), employment_verification(), reindex() (+11 more)

### Community 78 - "interviews/service.py"
Cohesion: 0.06
Nodes (45): Rules, local(), Unavailable, main(), add_turn(), build_questions(), _by_code(), _enqueue() (+37 more)

### Community 79 - "surveys/router.py"
Cohesion: 0.17
Nodes (12): close_survey(), create(), listing(), open_for_me(), open_survey(), respond(), results(), AnswersIn (+4 more)

### Community 80 - "retention/service.py"
Cohesion: 0.18
Nodes (8): stored_cv_key(), _cutoff(), preview(), _purge(), _report_files_due(), Rule, run(), retention_task()

### Community 81 - "test_benefits.py"
Cohesion: 0.13
Nodes (34): assets(), assign(), mine(), register(), retire(), take_back(), AssetIn, AssetOut (+26 more)

### Community 82 - "toolkit.py"
Cohesion: 0.04
Nodes (34): 16. Build log: deviations from this plan (as built), Anonymous employee feedback, Never, Steps, Caveats to state when relevant, Generate, Monthly HR report, Never (+26 more)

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

### Community 87 - "db.py"
Cohesion: 0.06
Nodes (10): _decode(), _encode(), fk(), _timestamptz(), FeedbackReceipt, PolicyAck, Survey, SurveyReceipt (+2 more)

### Community 88 - "KPI definitions"
Cohesion: 0.50
Nodes (3): Comparing numbers, KPI definitions, Never

### Community 89 - "AI interview agent: production plan"
Cohesion: 0.08
Nodes (18): 0. What is built (2026-11-30), 10. Data model (new tables, schema `hr`, one Alembic migration), 11. Security and privacy, 12. Capacity and performance, 13. Testing, 14. Observability and operations, 15. Phased plan, 16. Decisions needed (+10 more)

### Community 90 - "x-hr-agent"
Cohesion: 0.25
Nodes (8): x-hr-agent, build, env_file, image, network_mode, restart, user, volumes

### Community 92 - "interview/worker.py"
Cohesion: 0.08
Nodes (15): configure(), make_async_engine(), prewarm(), make_model(), identity_by_user_id(), build_voice_graph(), voice_style(), build_interview_stt() (+7 more)

### Community 93 - "redis"
Cohesion: 0.29
Nodes (7): depends_on, redis, worker, condition, condition, depends_on, depends_on

### Community 94 - "healthcheck"
Cohesion: 0.43
Nodes (7): interval, retries, start_period, test, timeout, healthcheck, healthcheck

### Community 95 - "compliance.py"
Cohesion: 0.24
Nodes (10): contract_expired_active(), daily_overtime(), _f(), leave_entitlement(), minimum_wage(), missing_documents(), probation_length(), safety_training() (+2 more)

### Community 96 - "history.py"
Cohesion: 0.22
Nodes (9): apply_due(), as_of(), backfill(), org_as_of(), _pay(), _policy_version(), record(), _row() (+1 more)

### Community 97 - "pytest"
Cohesion: 0.09
Nodes (10): test_the_api_refuses_to_start_with_a_bad_key(), test_the_app_login_can_still_append_to_the_audit_log_and_use_the_reader_roles(), test_the_app_login_is_not_a_superuser_and_cannot_bypass_row_level_security(), test_the_app_login_is_refused(), c(), old_records(), test_the_retention_page_is_for_the_audit_roles_and_shows_what_is_due(), test_with_removal_off_the_job_only_counts() (+2 more)

### Community 98 - "auth.py"
Cohesion: 0.21
Nodes (8): discovery(), exchange_code(), issue_token(), _issuer(), _jwks_client(), _signing_key(), TokenError, verify()

### Community 99 - "grievances/service.py"
Cohesion: 0.12
Nodes (13): add_note(), _audit(), case_file(), list_cases(), _locked_case(), my_cases(), _officer_case(), _officer_roles() (+5 more)

### Community 100 - "deps.py"
Cohesion: 0.13
Nodes (8): 4. How the worker reaches the agent (two designs), rate_limited(), check(), _apply_limit(), _ip(), _limit(), voice_token(), VoiceToken

### Community 101 - "employee_relations/agent.py"
Cohesion: 0.06
Nodes (24): Announcements, Drafting (HR executives), Never, Reading, The HR manager, For HR officers, Grievance intake, If someone is in danger or being harmed now (+16 more)

### Community 102 - "BenefitsPage.tsx"
Cohesion: 0.10
Nodes (29): addDependant(), addPlan(), askLoan(), claims(), enrol(), enrolments(), leavePlan(), openWindow() (+21 more)

### Community 103 - "parse.py"
Cohesion: 0.18
Nodes (11): _is_white(), _ocr(), parse_cv(), _parse_docx(), _parse_pdf(), ParsedCV, ParseError, _pdf_visible_and_hidden() (+3 more)

### Community 104 - "entrypoint"
Cohesion: 0.29
Nodes (3): entrypoint(), left_for_good(), on_left()

### Community 105 - "test_voice.py"
Cohesion: 0.11
Nodes (11): row(), test_a_person_who_left_cannot_start_a_voice_session(), test_identity_comes_from_the_database_not_from_the_caller(), test_session_never_guesses_ahead_and_cuts_turns_with_the_vad(), test_the_voice_graph_is_the_real_supervisor_and_answers(), test_the_voice_style_carries_today_and_the_rules(), test_tool_results_are_not_spoken(), test_voice_keeps_the_lookups_the_text_chat_has() (+3 more)

### Community 106 - "monitoring/router.py"
Cohesion: 0.33
Nodes (7): acknowledge(), run(), Acknowledge, Acknowledged, Finding, MonitorRow, RunResult

### Community 107 - "LettersPage.tsx"
Cohesion: 0.15
Nodes (19): draftLetter(), letterPath(), letters(), previewLetter(), saveTemplate(), verificationLetter(), AllLetters(), blank (+11 more)

### Community 108 - "monitoring/service.py"
Cohesion: 0.10
Nodes (14): apply_effects(), reconcile(), record(), findings(), overview(), expire_approvals(), list_findings(), overview() (+6 more)

### Community 109 - "letters/router.py"
Cohesion: 0.17
Nodes (17): cancel(), draft(), file(), listing(), mine(), preview(), retire(), save_template() (+9 more)

### Community 110 - "test_hris_relations_console.py"
Cohesion: 0.22
Nodes (12): c(), case(), emp(), test_an_hr_managers_own_grievance_is_not_in_their_queue_and_they_cannot_open_it(), test_only_the_hr_manager_reassigns_and_the_new_officer_can_work_it(), test_reassignment_refuses_the_complainant_the_same_officer_and_resolved_cases(), test_the_analytics_page_default_query_runs(), test_the_case_file_is_for_its_officer_and_the_hr_manager_and_notes_are_encrypted() (+4 more)

### Community 111 - "livekit"
Cohesion: 0.33
Nodes (6): command, image, ports, profiles, restart, livekit

### Community 112 - "approvals/router.py"
Cohesion: 0.25
Nodes (7): approval_detail(), decide(), mine(), ApprovalView, DecideOut, DecideRequest, MyRequest

### Community 113 - "sql_guard.py"
Cohesion: 0.21
Nodes (4): _force_limit(), GuardRejected, _table_name(), validate()

### Community 114 - "Headcount forecast"
Cohesion: 0.50
Nodes (3): Headcount forecast, Rules, Steps

### Community 115 - "generate"
Cohesion: 0.11
Nodes (15): _enqueue(), recent(), run(), start(), status(), _add_months(), collect(), generate() (+7 more)

### Community 116 - "employees/router.py"
Cohesion: 0.13
Nodes (28): add_department(), add_designation(), add_holiday(), add_shift(), add_skill(), create(), edit_department(), edit_designation() (+20 more)

### Community 117 - "call"
Cohesion: 0.18
Nodes (19): call(), ctx_of(), seed_feedback(), test_a_group_under_five_responses_is_not_shown(), test_a_small_department_is_not_recorded(), test_acknowledging_keeps_the_finding_open_until_the_condition_clears(), test_comments_naming_a_colleague_are_refused(), test_comments_with_contact_details_or_codes_are_refused() (+11 more)

### Community 118 - "test_absences.py"
Cohesion: 0.32
Nodes (11): c(), call(), code(), ctx_of(), q(), sandbox(), status(), test_a_work_day_with_nothing_recorded_is_absent_and_unpaid() (+3 more)

### Community 119 - "re"
Cohesion: 0.13
Nodes (12): engine(), _j(), record_result(), screen_application(), _evidence_text(), extract_facts(), Facts, injection_flags() (+4 more)

### Community 120 - "test_leave_credits.py"
Cohesion: 0.27
Nodes (14): approval_for(), boss(), c(), call(), comp_line(), ctx_of(), hdr(), q() (+6 more)

### Community 121 - "benefits/service.py"
Cohesion: 0.07
Nodes (36): delete(), get(), _path(), put(), remove_dependant(), add_dependant(), _ask(), _audit() (+28 more)

### Community 122 - "server.py"
Cohesion: 0.12
Nodes (7): check_key(), health(), lifespan(), load(), ready(), transcribe(), transcriptions()

### Community 123 - "ingest.py"
Cohesion: 0.14
Nodes (11): aembed_query(), embed_passages(), embed_query(), _model(), chunk(), ingest(), read_lines(), index_document() (+3 more)

### Community 124 - "CLAUDE.md"
Cohesion: 0.33
Nodes (5): architecture, frontend, graphify, langchain docs, obsidian

### Community 125 - "Conflict"
Cohesion: 0.04
Nodes (98): now(), encrypt(), Conflict, NotAllowed, _on_approved(), _finish(), _on_approved(), _on_approved() (+90 more)

### Community 126 - "AppShell.tsx"
Cohesion: 0.05
Nodes (86): saveVacancy(), RECEIPT_TYPES, AnalyticsPage, AnnouncementsPage, ApplicationPage, ApprovalsPage, AppShell(), AssetsPage (+78 more)

### Community 127 - "claim"
Cohesion: 0.04
Nodes (45): is_work_day(), deciding_manager(), holidays(), mark(), _mark(), recheck(), scheduled(), _describe() (+37 more)

### Community 128 - "insights/router.py"
Cohesion: 0.26
Nodes (8): headcount(), policy_conflicts(), Backtest, Conflict, Conflicts, Forecast, MonthForecast, Statement

### Community 129 - "signatures/router.py"
Cohesion: 0.19
Nodes (12): evidence(), file(), listing(), mine(), send_code(), sign(), CodeSent, Evidence (+4 more)

### Community 130 - "build"
Cohesion: 0.21
Nodes (9): build(), add_req(), end_for_days(), is_work(), new_emp(), pend(), work_days(), d_iso() (+1 more)

### Community 131 - "threads/router.py"
Cohesion: 0.12
Nodes (22): agent_for(), create_thread(), list_threads(), post_message(), resume(), _sse(), thread_state(), ApproveDecision (+14 more)

### Community 132 - "test_s1_time.py"
Cohesion: 0.29
Nodes (13): att_row(), c(), call(), ctx_of(), hdr(), other_team(), q(), report() (+5 more)

### Community 133 - "3.2 Complete New & Expanded REST API Surface (`/api/v1`)"
Cohesion: 0.08
Nodes (24): 3.1 Follow Existing `docs/ARCHITECTURE.md` Rules Strictly, 3.2 Complete New & Expanded REST API Surface (`/api/v1`), 3. Backend Extension Architecture, 4. Database Schema Extensions (Migrations `0010`–`0013`), 5.1 Technology Choices (Minimal & Battle-Tested), 5.2 Unified App Shell Layout, 5.3 Frontend Folder Structure, 5.4 Role-Based Navigation Matrix (Driven by `GET /me -> permissions`) (+16 more)

### Community 135 - "feedback/router.py"
Cohesion: 0.23
Nodes (7): submit(), summary(), MonthSummary, Received, SubmitFeedback, Summary, TopicSummary

### Community 136 - "errorText"
Cohesion: 0.04
Nodes (93): approveOvertime(), askHomeOffice(), attendanceMonth(), certificatePath(), claimCompDay(), completeTraining(), creditLeave(), decide() (+85 more)

### Community 137 - "notifications/router.py"
Cohesion: 0.22
Nodes (9): 8. Data model (schema `hr` unless noted), Layout, Lifecycle, relations and notifications, mark_read(), notifications(), MarkRead, NotificationOut, ReadOut (+1 more)

### Community 138 - "emp"
Cohesion: 0.33
Nodes (4): emp(), test_carry_forward_counts_a_year_in_which_the_person_never_opened_leave(), scenario(), write()

### Community 139 - "add_goal"
Cohesion: 0.20
Nodes (7): add_goal(), change_goal(), set_budget(), update_cycle(), BudgetIn, CycleEdit, GoalIn

### Community 140 - "humanize"
Cohesion: 0.05
Nodes (68): acknowledgeFinding(), appealCase(), changeLogin(), createLogin(), feedbackSummary(), findings(), logins(), noticePath() (+60 more)

### Community 141 - "json"
Cohesion: 0.06
Nodes (26): build_agent(), build_backend(), build_registry(), tools_for(), create_schema(), get_admin_engine(), _admin_dsn(), _langgraph_tables() (+18 more)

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
Cohesion: 0.16
Nodes (13): change_user(), create_user(), retention_preview(), users(), AuditPage, AuditRow, RetentionRule, RetentionView (+5 more)

### Community 147 - "compliance_monitoring/agent.py"
Cohesion: 0.08
Nodes (20): Anomaly flags, How each flag is made, Never, Present it, Steps, Be careful with these points, Compliance findings, Never (+12 more)

### Community 148 - "test_benefit_plans.py"
Cohesion: 0.25
Nodes (22): c(), call(), ctx_of(), _gratuity_rows(), hdr(), _posting_cases(), q(), run_line() (+14 more)

### Community 149 - "test_documents.py"
Cohesion: 0.33
Nodes (4): pdf_text(), test_hidden_injection_is_extractable_only_for_planted_cvs(), test_policy_conflict_is_real(), test_scanned_cvs_have_no_text_layer()

### Community 150 - "list_my_notifications"
Cohesion: 0.20
Nodes (6): Helpdesk and notices, Holidays, Never, Notifications, Tickets, list_my_notifications()

### Community 151 - "edit"
Cohesion: 0.33
Nodes (5): 8.1 Role-Based Access Control (RBAC Matrix), 8.2 Defense-in-Depth Controls, 8. Security, RBAC, Compliance & Governance, edit(), update_phone()

### Community 152 - "build_for_role"
Cohesion: 0.22
Nodes (8): build_for_role(), test_the_assistant_tool_is_a_confirm_action_and_hidden_from_voice(), test_payroll_tools_by_role_and_nothing_that_runs_or_pays_payroll(), test_development_tools_by_role_and_nothing_that_decides(), test_compliance_monitoring_is_offered_to_hr_and_the_payroll_officer_only(), test_the_assistant_cannot_submit_feedback_or_change_a_finding(), test_every_subagent_has_a_skills_folder_with_skills(), test_specs_point_at_existing_skill_folders()

### Community 153 - "test_home_office.py"
Cohesion: 0.36
Nodes (10): c(), call(), ctx_of(), hdr(), q(), sandbox(), status(), test_ask_in_advance_capped_per_month_and_the_manager_approves() (+2 more)

### Community 155 - "test_development.py"
Cohesion: 0.22
Nodes (14): as_employee(), as_role(), c(), cycle(), drop_cycle(), emp(), sandbox(), test_360_answers_reach_the_person_without_names_and_only_from_three() (+6 more)

### Community 156 - "Reading monitor findings"
Cohesion: 0.50
Nodes (3): Never, Presenting, Reading monitor findings

### Community 159 - "benefits/router.py"
Cohesion: 0.08
Nodes (48): add_dependant(), add_plan(), all_plans(), ask_loan(), cancel_claim(), cancel_enrolment(), cancel_loan(), claim_receipt() (+40 more)

### Community 160 - "publish_direct"
Cohesion: 0.31
Nodes (7): _audience(), _check_audience(), _clean(), _describe(), draft(), _on_closed(), publish_direct()

### Community 161 - "listing"
Cohesion: 0.33
Nodes (4): _describe(), listing(), _scope(), separation_type()

### Community 162 - "list_pending_approvals"
Cohesion: 0.22
Nodes (6): Explaining and advising, Manager approvals, Never, Show the list, You cannot decide, list_pending_approvals()

### Community 163 - "sentiment.py"
Cohesion: 0.36
Nodes (4): common_words(), score(), words(), _block()

### Community 164 - "Skill gaps and training"
Cohesion: 0.29
Nodes (6): Assigning (HR only), Mandatory training, Never, Recommendations, Skill gaps, Skill gaps and training

### Community 165 - "Cases"
Cohesion: 0.33
Nodes (7): grievanceCases(), raiseGrievance(), Cases(), GrievancesPage(), Mine(), Raise(), Table()

### Community 166 - "test_hris_oidc.py"
Cohesion: 0.16
Nodes (4): c(), id_token(), idp(), token_endpoint()

### Community 168 - "observability.py"
Cohesion: 0.09
Nodes (12): 9. After the interview, 2. Where we start (how text chat works today), 5. Identity and access (the security core), chat_ctx(), _client(), mask(), run_config(), tracer() (+4 more)

### Community 169 - "announcements/router.py"
Cohesion: 0.22
Nodes (8): announcements(), draft(), drafts(), publish(), AnnouncementIn, AnnouncementOut, Drafted, DraftRow

### Community 170 - "interviews/router.py"
Cohesion: 0.23
Nodes (10): info(), join(), _limit(), transcript(), CodeIn, InfoOut, JoinIn, JoinOut (+2 more)

### Community 171 - "conn"
Cohesion: 0.40
Nodes (4): include_name(), run_migrations_online(), conn(), kb()

### Community 172 - "set_reviewer"
Cohesion: 0.33
Nodes (4): set_reviewer(), update_record(), ReviewerIn, UpdateTraining

### Community 173 - "_budget"
Cohesion: 0.50
Nodes (3): _budget(), _describe(), _on_closed()

### Community 175 - "Appraisal summaries"
Cohesion: 0.50
Nodes (3): Appraisal summaries, Never, Who sees what

### Community 176 - "CV screening review"
Cohesion: 0.29
Nodes (6): CV screening review, Flags, Limits to mention when it matters, Never, Presenting results, What the score means (rubric v1, advisory)

### Community 178 - "scripted"
Cohesion: 0.04
Nodes (54): create_app(), BrokenModel, scripted(), ScriptedModel, chat(), RateLimitedModel, RateLimitError, _system_text() (+46 more)

### Community 179 - "get"
Cohesion: 0.12
Nodes (12): download_document(), job_history(), job_on(), lists(), me(), org_chart(), org_on(), people() (+4 more)

### Community 181 - "Enterprise HR Agent — System Architecture & Implementation Plan"
Cohesion: 0.09
Nodes (23): 10. Phased Implementation Roadmap (MVP → Full Enterprise), 11. Recommended Immediate Next Steps, 1. Executive Summary & Core Engineering Principles, 2. High-Level System Architecture, 3.1 Department-to-Subagent Mapping, 3.2 Exact LangChain Deep Agents Implementation Blueprint, 3. Multi-Agent Architecture (LangChain Deep Agents), 4. Memory, Context Engineering & Virtual Filesystem (+15 more)

### Community 191 - "login"
Cohesion: 0.04
Nodes (93): login(), sql(), restore(), test_a_new_login_with_a_privileged_role_starts_as_employee(), test_a_switched_off_login_is_refused_and_nobody_changes_their_own(), test_an_upload_stuck_while_indexing_is_marked_failed(), test_lowering_a_role_is_immediate_and_raising_one_waits_for_the_hr_manager(), test_my_recent_report_jobs() (+85 more)

### Community 194 - "3. Scope: modules and capabilities"
Cohesion: 0.18
Nodes (11): 3.10 Portals (how people see it), 3.1 Core HR (employee master and organisation), 3.2 Recruitment and onboarding (applicant tracking), 3.3 Time, attendance and leave, 3.4 Payroll and compensation, 3.5 Performance, goals and development, 3.6 Benefits, claims, loans and assets, 3.7 Employee relations and compliance (+3 more)

### Community 195 - "PageParams"
Cohesion: 0.22
Nodes (7): 4.1 Backend, 4.2 Frontend, 4.3 How the agent and the HRIS fit together, 4. Architecture decisions, Page, page_params(), PageParams

### Community 207 - "today"
Cohesion: 0.06
Nodes (29): today(), withheld_until(), purge_comments(), set_requires_ack(), appraisal_history(), appraisal_summary(), assign_training(), _audit() (+21 more)

### Community 210 - "get_current_date"
Cohesion: 0.06
Nodes (26): Eligibility (checked by the system, not by you), Never, Privacy, Promotion proposals, Steps, Who can propose, After approval, Money (+18 more)

## Knowledge Gaps
- **368 isolated node(s):** `reference-langchain`, `name`, `private`, `version`, `type` (+363 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 1730 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **50 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `HRRequestContext` connect `HRRequestContext` to `subagents/__init__.py`, `test_pay_policy.py`, `test_hiring.py`, `talent/agent.py`, `test_interviews.py`, `test_knowledge.py`, `test_recruitment.py`, `lifecycle/service.py`, `get`, `get_engine`, `recruitment/router.py`, `test_report_jobs.py`, `offers.py`, `HRIS plan: a traditional HRIS next to the HR agent`, `test_lifecycle_relations.py`, `Invalid`, `discipline/router.py`, `analytics/router.py`, `test_statutory.py`, `grievances/router.py`, `payroll/router.py`, `payroll/service.py`, `guarded`, `forecast.py`, `slip.py`, `payments.py`, `relations/router.py`, `test_payroll.py`, `plans.py`, `policy.py`, `core/__init__.py`, `routers.py`, `employee_ops/agent.py`, `wppf.py`, `test_discipline.py`, `post`, `test_analytics.py`, `attendance/router.py`, `interview/selftest.py`, `lifecycle/router.py`, `leave/router.py`, `middleware.py`, `performance/router.py`, `asyncio`, `pydantic`, `interviews/service.py`, `surveys/router.py`, `test_benefits.py`, `toolkit.py`, `db.py`, `interview/worker.py`, `history.py`, `grievances/service.py`, `deps.py`, `employee_relations/agent.py`, `monitoring/router.py`, `monitoring/service.py`, `letters/router.py`, `approvals/router.py`, `generate`, `employees/router.py`, `call`, `test_absences.py`, `test_leave_credits.py`, `benefits/service.py`, `ingest.py`, `Conflict`, `claim`, `insights/router.py`, `signatures/router.py`, `threads/router.py`, `test_s1_time.py`, `3.2 Complete New & Expanded REST API Surface (`/api/v1`)`, `feedback/router.py`, `notifications/router.py`, `add_goal`, `json`, `HR Agent: System Design & Build Plan`, `test_history.py`, `get_my_attendance_summary`, `admin/router.py`, `compliance_monitoring/agent.py`, `test_benefit_plans.py`, `list_my_notifications`, `edit`, `test_home_office.py`, `benefits/router.py`, `publish_direct`, `listing`, `list_pending_approvals`, `observability.py`, `announcements/router.py`, `interviews/router.py`, `set_reviewer`, `upload_certificate`, `calibrate`, `get`, `request_enrolment`, `Enterprise HR Agent — System Architecture & Implementation Plan`, `today`?**
  _High betweenness centrality (0.315) - this node is a cross-community bridge._
- **Are the 785 inferred relationships involving `HRRequestContext` (e.g. with `11. Recommended Immediate Next Steps` and `5.1 Tool-to-Service Pattern (Zero Business Logic in Prompts)`) actually correct?**
  _`HRRequestContext` has 785 INFERRED edges - model-reasoned connections that need verification._
- **What connects `reference-langchain`, `name`, `private` to the rest of the system?**
  _368 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `subagents/__init__.py` be split into smaller, more focused modules?**
  _Cohesion score 0.05647840531561462 - nodes in this community are weakly interconnected._
- **Why does `HRIS web app (phase H1 of `docs/HRIS_PLAN.md`)` connect `post` to `MyReviewPage.tsx`, `errorText`, `get`, `get_engine`, `recruitment/router.py`, `humanize`, `json`, `HRRequestContext`, `offers.py`, `mail.py`, `payroll/router.py`, `payroll/service.py`, `Chat.tsx`, `Cases`, `PayrollPage.tsx`, `plans.py`, `employee_ops/agent.py`, `post`, `lifecycle/router.py`, `PageParams`, `MasterDataPage.tsx`, `interviews/service.py`, `today`, `toolkit.py`, `interview/worker.py`, `history.py`, `parse.py`, `LettersPage.tsx`, `benefits/service.py`, `Conflict`, `AppShell.tsx`, `claim`?**
  _High betweenness centrality (0.280) - this node is a cross-community bridge._
- **Are the 5 inferred relationships involving `authorize()` (e.g. with `architecture` and `Rules`) actually correct?**
  _`authorize()` has 5 INFERRED edges - model-reasoned connections that need verification._
- **Should `MyReviewPage.tsx` be split into smaller, more focused modules?**
  _Cohesion score 0.06755260243632337 - nodes in this community are weakly interconnected._