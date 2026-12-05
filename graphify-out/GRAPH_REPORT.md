# Graph Report - HR_AGENT  (2026-12-05)

## Corpus Check
- 533 files · ~344,013 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 21 file(s) not represented in the graph (top: (none) 9, .j2 5, .ini 1)

## Summary
- 6039 nodes · 19164 edges · 237 communities (182 shown, 55 thin omitted)
- Extraction: 92% EXTRACTED · 8% INFERRED · 0% AMBIGUOUS · INFERRED: 1530 edges (avg confidence: 0.94)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `6803bcf0`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- employee_relations/agent.py
- my_projection
- test_pay_policy.py
- test_hiring.py
- talent/agent.py
- test_interviews.py
- test_knowledge.py
- test_recruitment.py
- today
- collect
- get_engine
- recruitment/router.py
- AGENTS.md
- .mcp.json
- hr-agent
- test_report_jobs.py
- authorize
- MyReviewPage.tsx
- minio
- HRIS plan: a traditional HRIS next to the HR agent
- test_performance.py
- api.ts
- AuditEvent
- test_security_hitl.py
- test_proactive.py
- assets/service.py
- seed/documents.py
- ApprovalRequest
- leave/tools.py
- grievances/router.py
- AsyncSession
- payroll/service.py
- Making the HR assistant voice-capable: full plan
- employee_development/agent.py
- post
- Chat.tsx
- charts.py
- re
- performance/router.py
- insert
- relations/router.py
- PayrollPage.tsx
- feedback.py
- test_payroll.py
- controller.py
- policy.py
- library.py
- notify
- current
- test_interview_flow.py
- fastapi
- employee_ops/agent.py
- hr_agent/models.py
- employees/models.py
- Base
- json
- test_analytics.py
- sqlalchemy
- Job description writing
- InterviewJoin.tsx
- attendance/router.py
- compilerOptions
- interview/selftest.py
- interviews/service.py
- lifecycle/router.py
- leave/router.py
- employee_lifecycle/agent.py
- HRRequestContext
- HrTable
- asyncio
- relations/service.py
- save
- payroll/router.py
- package.json
- MasterDataPage.tsx
- pydantic
- session
- Development.tsx
- parse.py
- test_benefits.py
- get_report_status
- services
- beat
- worker
- detectors.py
- ingest.py
- KPI definitions
- AI interview agent: production plan
- x-hr-agent
- Settings
- interview/worker.py
- redis
- healthcheck
- sqlalchemy_orm
- upload_document
- public.py
- db.py
- test_lifecycle_relations.py
- deps.py
- grievances/tools.py
- isoDay
- test_history.py
- anomalies.py
- test_benefit_plans.py
- monitoring/router.py
- PersonActions.tsx
- guarded
- make_candidate
- offers.py
- livekit
- test_hris_relations_console.py
- sql_guard.py
- Headcount forecast
- assets/router.py
- employees/router.py
- benefits/models.py
- test_absences.py
- OrgChartPage.tsx
- Finding
- submit
- server.py
- test_declining_the_confirmation_assigns_nothing
- findings.py
- notify_many
- AppShell.tsx
- mine
- insights/router.py
- analytics/router.py
- build
- threads/router.py
- approvals/router.py
- Promotion proposals
- AgentTrace
- test_voice.py
- errorText
- routers.py
- Skill gaps and training
- validate
- safe_say
- search_hr_documents
- forecast.py
- HR Agent: System Design & Build Plan
- test_leave_credits.py
- test_hris_lifecycle_assets.py
- admin/router.py
- compliance_monitoring/agent.py
- test_statutory.py
- feedback/router.py
- test_seed.py
- attendance/models.py
- Complete HRIS + Agentic HR Platform — Extension Plan
- test_home_office.py
- dbsetup.py
- test_development.py
- build.py
- App.tsx
- lifecycle/models.py
- benefits/router.py
- post_message
- test_observability.py
- list_pending_approvals
- grievances/models.py
- sentiment.py
- list_my_notifications
- main.py
- conftest.py
- observability.py
- 3.2 Complete New & Expanded REST API Surface (`/api/v1`)
- ensure_open
- trace.py
- get_feedback_summary
- _parse_dt
- .clock
- emp
- CV screening review
- audit
- scripted
- expire_approvals
- shifts_on
- Enterprise HR Agent — System Architecture & Implementation Plan
- _encode
- svc.sh
- login
- interview_rules.py
- 3. Scope: modules and capabilities
- PageParams
- _registry
- _service_months
- __main__.py
- Appraisal summaries
- HR tickets
- conn
- entrypoint
- templates.py
- Interview planning
- _on_approved
- _budget
- relations/models.py
- import_csv
- annual_prorata
- Entry
- _describe

## God Nodes (most connected - your core abstractions)
1. `HRRequestContext` - 800 edges
2. `session()` - 293 edges
3. `authorize()` - 235 edges
4. `Invalid` - 232 edges
5. `Conflict` - 208 edges
6. `errorText()` - 201 edges
7. `NotFound` - 173 edges
8. `json()` - 150 edges
9. `AuditEvent` - 138 edges
10. `humanize()` - 136 edges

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

## Communities (237 total, 55 thin omitted)

### Community 0 - "employee_relations/agent.py"
Cohesion: 0.05
Nodes (19): 4. Memory & context engineering, AuditMiddleware, _contains_sensitive_data(), guard_middleware(), PIIGuardMiddleware, SubagentNameMiddleware, spec(), tools_for() (+11 more)

### Community 1 - "my_projection"
Cohesion: 0.08
Nodes (20): balance(), _credits(), _describe(), _on_approved(), _on_closed(), _ready(), _year(), fiscal_months() (+12 more)

### Community 2 - "test_pay_policy.py"
Cohesion: 0.18
Nodes (29): approve(), c(), call(), closed_leaver(), ctx_of(), hdr(), q(), record() (+21 more)

### Community 3 - "test_hiring.py"
Cohesion: 0.11
Nodes (34): info(), join(), _limit(), CodeIn, InfoOut, JoinIn, JoinOut, TranscriptOut (+26 more)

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

### Community 8 - "today"
Cohesion: 0.07
Nodes (30): today(), list_holidays(), summary(), purge_comments(), summary(), appraisal_history(), appraisal_summary(), assign_training() (+22 more)

### Community 9 - "collect"
Cohesion: 0.50
Nodes (3): _add_months(), collect(), _q()

### Community 10 - "get_engine"
Cohesion: 0.10
Nodes (45): get_engine(), test_the_app_login_is_refused(), clean_test_tickets(), wipe(), att_restore(), balance(), call(), check() (+37 more)

### Community 11 - "recruitment/router.py"
Cohesion: 0.07
Nodes (42): add_candidate(), ai_interview(), application_detail(), change_vacancy(), feedback(), hire(), offer(), open_vacancy() (+34 more)

### Community 15 - "test_report_jobs.py"
Cohesion: 0.11
Nodes (34): call(), ctx_of(), hdr(), job_row(), q(), queued(), sandbox(), test_a_job_that_lost_its_worker_reads_as_failed() (+26 more)

### Community 17 - "authorize"
Cohesion: 0.04
Nodes (93): Rules, now(), Conflict, Invalid, NotAllowed, authorize(), create(), decide() (+85 more)

### Community 18 - "MyReviewPage.tsx"
Cohesion: 0.08
Nodes (36): calibrate(), cycleDetail(), cycleStep(), deleteCycle(), goalCheckin(), goalCheckins(), managerGoals(), myReview() (+28 more)

### Community 19 - "minio"
Cohesion: 0.22
Nodes (9): MINIO_ROOT_PASSWORD, MINIO_ROOT_USER, command, environment, image, ports, restart, volumes (+1 more)

### Community 20 - "HRIS plan: a traditional HRIS next to the HR agent"
Cohesion: 0.12
Nodes (15): 10. Delivery roadmap, 11. Decisions needed from you, 12. Risks, 13. Definition of done for a module, 14. First steps, 1. Goal, 6. Roles and permissions, 7. Security, resilience and operations (+7 more)

### Community 21 - "test_performance.py"
Cohesion: 0.21
Nodes (27): Forbidden, c(), call(), code_of(), ctx_of(), q(), sandbox(), small_manager() (+19 more)

### Community 22 - "api.ts"
Cohesion: 0.02
Nodes (233): ackStatus(), activePips(), analyticsViews(), announcementDrafts(), announcements(), appraisals(), auditLog(), benefitPlans() (+225 more)

### Community 23 - "AuditEvent"
Cohesion: 0.07
Nodes (26): AuditEvent, run(), case_file(), cases(), mine(), officers(), acknowledge(), add_note() (+18 more)

### Community 24 - "test_security_hitl.py"
Cohesion: 0.11
Nodes (20): clean_test_artifacts(), wipe(), delegate(), login(), stream(), test_hitl_resume_persists_across_app_restart(), test_model_call_limit_caps_runaway_loop(), test_pii_guard_blocks_sensitive_writes_to_memory() (+12 more)

### Community 25 - "test_proactive.py"
Cohesion: 0.07
Nodes (59): c(), call(), codes(), ctx_of(), _expire(), hdr(), keys(), q() (+51 more)

### Community 26 - "assets/service.py"
Cohesion: 0.25
Nodes (11): assets(), mine(), assign(), _audit(), list_assets(), _locked(), mine(), register() (+3 more)

### Community 27 - "seed/documents.py"
Cohesion: 0.14
Nodes (11): cv_sections(), cvs(), employee_docs(), main(), pdf(), policies(), render_cv_docx(), render_cv_pdf() (+3 more)

### Community 28 - "ApprovalRequest"
Cohesion: 0.06
Nodes (35): 16. Build log: deviations from this plan (as built), ApprovalRequest, approval_detail(), mine(), pending(), close(), count_mine_pending(), count_pending() (+27 more)

### Community 29 - "leave/tools.py"
Cohesion: 0.15
Nodes (14): Workflow B: Leave Request with Asynchronous Manager Approval, Apply, Cancel, Check balances and status, Compensatory days, Explaining validation results, Leave application, Never (+6 more)

### Community 30 - "grievances/router.py"
Cohesion: 0.22
Nodes (15): acknowledge(), add_note(), reassign(), register(), status(), CaseFile, CaseOut, CaseStep (+7 more)

### Community 31 - "AsyncSession"
Cohesion: 0.25
Nodes (5): _by_item(), default_separation(), _describe(), _on_closed(), _row()

### Community 32 - "payroll/service.py"
Cohesion: 0.04
Nodes (65): Payroll and performance (Phase 6), approved_for(), listing(), _build(), _cell(), discrepancies(), download_payment_file(), export() (+57 more)

### Community 33 - "Making the HR assistant voice-capable: full plan"
Cohesion: 0.10
Nodes (18): 3. How it fits what already exists, 0.1 Scope change (2026-11-29, after the first browser test), 0. Spike results (2026-11-29, fake data only), 10. Tests and evaluation, 11. Phases, 12. Risks, 13. Decisions needed from you, 14. Not verified (+10 more)

### Community 34 - "employee_development/agent.py"
Cohesion: 0.11
Nodes (22): 3.5 Tools per subagent (thin adapters → services), Steps, Never, Performance improvement plans, Proposing a change (HR executive), Reading, spec(), tools_for() (+14 more)

### Community 35 - "post"
Cohesion: 0.04
Nodes (66): acknowledgeGrievance(), acknowledgePolicy(), addCandidate(), addDependant(), addPlan(), analyticsQuery(), answer360(), askLoan() (+58 more)

### Community 36 - "Chat.tsx"
Cohesion: 0.10
Nodes (26): createThread(), listThreads(), myTaxCertificatePath(), openProtected(), payslipPdfPath(), resume(), sendMessage(), stream() (+18 more)

### Community 37 - "charts.py"
Cohesion: 0.13
Nodes (18): _c(), _clip(), columns(), _css(), _finish(), fmt_int(), fmt_money(), fmt_pct() (+10 more)

### Community 38 - "re"
Cohesion: 0.05
Nodes (25): _clean_name(), Topic, value_in(), Rule, stored_cv_key(), cv_on_disk(), engine(), _j() (+17 more)

### Community 39 - "performance/router.py"
Cohesion: 0.06
Nodes (63): add_goal(), answer_360(), assign(), calibrate(), change_goal(), close_cycle(), create_cycle(), give_feedback() (+55 more)

### Community 40 - "insert"
Cohesion: 0.06
Nodes (31): blind_index(), check_key(), decrypt(), encrypt(), mask(), create(), insert(), _next_code() (+23 more)

### Community 41 - "relations/router.py"
Cohesion: 0.21
Nodes (14): comment(), create(), update(), Comment, Commented, CommentIn, QueueRow, TeamMember (+6 more)

### Community 42 - "PayrollPage.tsx"
Cohesion: 0.04
Nodes (82): adjustments(), application(), calculateBonus(), candidate(), cvPath(), downloadProtected(), gratuityProvision(), journalPath() (+74 more)

### Community 43 - "feedback.py"
Cohesion: 0.29
Nodes (6): _audit(), _current(), _form(), give(), request_360(), results_360()

### Community 44 - "test_payroll.py"
Cohesion: 0.14
Nodes (35): ask(), call(), ctx_of(), employee_in_run(), hdr(), prepared(), q(), Recording (+27 more)

### Community 46 - "controller.py"
Cohesion: 0.18
Nodes (5): 8. The interviewer agent, End, Flow, intro(), Say

### Community 47 - "policy.py"
Cohesion: 0.06
Nodes (23): Analytics and reports (`modules/analytics`), counted(), pay(), Claims, FestivalBonus, FileColumn, Gratuity, GratuityTier (+15 more)

### Community 48 - "library.py"
Cohesion: 0.05
Nodes (21): run(), generate_report_task(), mark_absences_task(), no_shows_task(), reminders_task(), send_invite_task(), fail_stuck(), mark_failed() (+13 more)

### Community 49 - "notify"
Cohesion: 0.08
Nodes (25): _audit(), audit_log(), _check_role(), create_user(), _describe(), _guard_last(), _on_approved(), _on_closed() (+17 more)

### Community 50 - "current"
Cohesion: 0.05
Nodes (37): my_loans(), ensure(), ensure_now(), balances(), bonus_lines(), _pay(), salary(), calculate() (+29 more)

### Community 51 - "test_interview_flow.py"
Cohesion: 0.09
Nodes (21): flow(), _Model, says(), test_a_dead_model_asks_for_a_repeat_a_few_times_and_then_stops_asking(), test_a_safe_lead_in_is_spoken_before_the_next_question(), test_an_unsafe_reply_is_not_spoken(), test_decide_returns_none_when_the_model_is_too_slow(), test_decide_sends_the_history_and_returns_the_decision() (+13 more)

### Community 52 - "fastapi"
Cohesion: 0.18
Nodes (5): Card, healthz(), readyz(), StatusOut, ready()

### Community 53 - "employee_ops/agent.py"
Cohesion: 0.08
Nodes (22): Attendance help, Get the data, Never, Rules to explain (cite the policy through the knowledge specialist if asked for the source), Statuses, Claims and loans, HR manager, Never (+14 more)

### Community 54 - "hr_agent/models.py"
Cohesion: 0.14
Nodes (14): LeaveBalance, LeaveCredit, LeavePolicy, LeaveRequest, DesignationSkill, EmployeeSkill, Goal, PerformanceReview (+6 more)

### Community 55 - "employees/models.py"
Cohesion: 0.21
Nodes (10): 2. Current-State Gap Audit (Module by Module), AppUser, Assignment, Department, Designation, Employee, EmployeeDocument, EmploymentHistory (+2 more)

### Community 56 - "Base"
Cohesion: 0.10
Nodes (15): Base, MonitorFinding, MonitorRun, ContinuousFeedback, FeedbackRequest, GoalCheckin, TrainingBudget, Application (+7 more)

### Community 57 - "json"
Cohesion: 0.06
Nodes (28): BrokenModel, ScriptedModel, chat(), RateLimitedModel, RateLimitError, _system_text(), test_a_rate_limited_model_gives_a_clear_message_and_a_clean_end_of_stream(), test_company_context_is_read_only_for_the_agent() (+20 more)

### Community 58 - "test_analytics.py"
Cohesion: 0.10
Nodes (27): call(), _clock(), ctx_of(), hdr(), q(), stream(), test_a_slow_query_is_cancelled_by_the_timeout(), test_agent_runs_a_query_and_a_refused_query_does_not_crash_the_run() (+19 more)

### Community 59 - "sqlalchemy"
Cohesion: 0.03
Nodes (49): upgrade(), upgrade(), downgrade(), upgrade(), downgrade(), upgrade(), upgrade(), upgrade() (+41 more)

### Community 60 - "Job description writing"
Cohesion: 0.29
Nodes (5): Job description layout, Content rules, Job description writing, Never, Steps

### Community 61 - "InterviewJoin.tsx"
Cohesion: 0.07
Nodes (42): ApiError, careersApply(), careersConfirm(), careersVacancies(), interviewInfo(), interviewJoin(), offerInfo(), offerRespond() (+34 more)

### Community 62 - "attendance/router.py"
Cohesion: 0.16
Nodes (23): HomeOfficeIn, HomeOfficePolicyIn, OvertimeApproveIn, RosterIn, save_roster(), set_home_office_policy(), HomeOfficeCancelled, HomeOfficeMine (+15 more)

### Community 63 - "compilerOptions"
Cohesion: 0.12
Nodes (15): compilerOptions, isolatedModules, jsx, lib, module, moduleResolution, noEmit, noFallthroughCasesInSwitch (+7 more)

### Community 64 - "interview/selftest.py"
Cohesion: 0.08
Nodes (13): 4. How the worker reaches the agent (two designs), check(), decide(), converse(), agent_quiet(), _sub(), is_speech(), run() (+5 more)

### Community 65 - "interviews/service.py"
Cohesion: 0.06
Nodes (31): local(), encrypt_existing(), fernet(), _keys(), Unavailable, configured(), send(), payload_hash() (+23 more)

### Community 66 - "lifecycle/router.py"
Cohesion: 0.15
Nodes (22): complete_task(), propose_offboarding(), propose_transfer(), request_termination(), review_termination(), start_onboarding(), withdraw_termination(), CompleteOut (+14 more)

### Community 67 - "leave/router.py"
Cohesion: 0.16
Nodes (19): cancel(), check(), claim_comp_day(), credit_leave(), set_comp_rules(), submit(), Away, Balance (+11 more)

### Community 68 - "employee_lifecycle/agent.py"
Cohesion: 0.06
Nodes (31): After approval, Money, Never, Offboarding, Steps, Track, Before you start, Never (+23 more)

### Community 69 - "HRRequestContext"
Cohesion: 0.02
Nodes (110): 5. Data model additions (outline), HRRequestContext, can(), retention_preview(), allowed_views(), describe(), download_monthly_report(), my_report_jobs() (+102 more)

### Community 70 - "HrTable"
Cohesion: 0.10
Nodes (18): HrTable, FinalSettlement, GratuityPosting, Loan, PaymentDetail, PaymentFile, PayPolicy, PayrollAdjustment (+10 more)

### Community 71 - "asyncio"
Cohesion: 0.15
Nodes (12): current_ctx(), identity_by_email(), auth_config(), dev_token(), me(), oidc_token(), AuthConfig, DevLogin (+4 more)

### Community 72 - "relations/service.py"
Cohesion: 0.08
Nodes (22): add_holiday(), add_skill(), add_working_days(), _audit(), remove_holiday(), save_department(), save_designation(), save_shift() (+14 more)

### Community 73 - "save"
Cohesion: 0.10
Nodes (14): cancel(), mine(), approve(), _month(), team(), save(), scope(), approve_overtime() (+6 more)

### Community 74 - "payroll/router.py"
Cohesion: 0.05
Nodes (74): _html_to_pdf(), calculate_bonus(), hand_off(), payslip_pdf(), prepare(), propose_adjustment(), propose_pf_return(), propose_revision() (+66 more)

### Community 75 - "package.json"
Cohesion: 0.06
Nodes (31): dependencies, livekit-client, react, react-dom, react-markdown, react-router-dom, remark-gfm, @tanstack/react-query (+23 more)

### Community 76 - "MasterDataPage.tsx"
Cohesion: 0.21
Nodes (17): addHoliday(), addSkill(), save(), saveDepartment(), saveDesignation(), saveShift(), Departments(), Dept (+9 more)

### Community 77 - "pydantic"
Cohesion: 0.21
Nodes (9): require_ack(), upload(), AckRequirement, AckStatus, IndexState, Letter, Pending, PolicyRow (+1 more)

### Community 78 - "session"
Cohesion: 0.03
Nodes (78): session(), NotFound, delete(), get(), _path(), put(), main(), book() (+70 more)

### Community 79 - "Development.tsx"
Cohesion: 0.12
Nodes (25): appraisalSummary(), assignTraining(), certificatePath(), completeTraining(), mandatoryTraining(), pips(), proposePip(), proposePromotion() (+17 more)

### Community 80 - "parse.py"
Cohesion: 0.13
Nodes (14): _is_white(), _ocr(), parse_cv(), _parse_docx(), _parse_pdf(), ParsedCV, ParseError, _pdf_visible_and_hidden() (+6 more)

### Community 81 - "test_benefits.py"
Cohesion: 0.26
Nodes (23): boss(), c(), call(), ctx_of(), hdr(), pdf(), q(), run_line() (+15 more)

### Community 82 - "get_report_status"
Cohesion: 0.10
Nodes (17): Caveats to state when relevant, Generate, Monthly HR report, Never, Present it in chat, What the report contains, Choosing the view, Examples (these run as written) (+9 more)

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
Cohesion: 0.17
Nodes (15): Never, Presenting, Reading monitor findings, Steps, What each check means, approvals_pending(), attendance(), contracts_and_documents() (+7 more)

### Community 87 - "ingest.py"
Cohesion: 0.13
Nodes (11): aembed_query(), embed_passages(), embed_query(), _model(), chunk(), ingest(), read_lines(), index_document() (+3 more)

### Community 88 - "KPI definitions"
Cohesion: 0.50
Nodes (3): Comparing numbers, KPI definitions, Never

### Community 89 - "AI interview agent: production plan"
Cohesion: 0.08
Nodes (17): 0. What is built (2026-11-30), 10. Data model (new tables, schema `hr`, one Alembic migration), 11. Security and privacy, 12. Capacity and performance, 13. Testing, 14. Observability and operations, 15. Phased plan, 16. Decisions needed (+9 more)

### Community 90 - "x-hr-agent"
Cohesion: 0.25
Nodes (8): x-hr-agent, build, env_file, image, network_mode, restart, user, volumes

### Community 92 - "interview/worker.py"
Cohesion: 0.08
Nodes (17): configure(), make_async_engine(), cleanup(), main(), prewarm(), make_model(), identity_by_user_id(), build_voice_graph() (+9 more)

### Community 93 - "redis"
Cohesion: 0.29
Nodes (7): depends_on, redis, worker, condition, condition, depends_on, depends_on

### Community 94 - "healthcheck"
Cohesion: 0.43
Nodes (7): interval, retries, start_period, test, timeout, healthcheck, healthcheck

### Community 95 - "sqlalchemy_orm"
Cohesion: 0.09
Nodes (11): fk(), ReportJob, Announcement, Asset, AssetAssignment, Feedback, FeedbackReceipt, AiInterview (+3 more)

### Community 96 - "upload_document"
Cohesion: 0.25
Nodes (3): job_on(), org_on(), upload_document()

### Community 97 - "public.py"
Cohesion: 0.16
Nodes (12): read_capped(), apply(), _apply_limit(), confirm(), _ip(), _limit(), offer_info(), offer_respond() (+4 more)

### Community 98 - "db.py"
Cohesion: 0.05
Nodes (20): DomainError, Expired, permissions_for(), View, _enqueue(), variant_of(), _jsonable(), Handler (+12 more)

### Community 99 - "test_lifecycle_relations.py"
Cohesion: 0.10
Nodes (55): draft(), publish(), AnnouncementIn, AnnouncementOut, Drafted, DraftRow, c(), call() (+47 more)

### Community 100 - "deps.py"
Cohesion: 0.12
Nodes (10): rate_limited(), discovery(), exchange_code(), issue_token(), _issuer(), _jwks_client(), _signing_key(), TokenError (+2 more)

### Community 101 - "grievances/tools.py"
Cohesion: 0.15
Nodes (12): For HR officers, Grievance intake, If someone is in danger or being harmed now, If they start telling you what happened, Never, Opening, Status, Steps (+4 more)

### Community 102 - "isoDay"
Cohesion: 0.06
Nodes (54): approveOvertime(), askHomeOffice(), attendanceMonth(), claimCompDay(), claims(), enrolments(), myRoster(), overtimeMonth() (+46 more)

### Community 103 - "test_history.py"
Cohesion: 0.19
Nodes (17): c(), call(), ctx_of(), eid(), hdr(), in_tx(), q(), sandbox() (+9 more)

### Community 104 - "anomalies.py"
Cohesion: 0.19
Nodes (10): baseline(), duplicate_bank_account(), late_pattern(), _outliers(), overtime_outlier(), pay_jump(), payroll_after_exit(), _people() (+2 more)

### Community 105 - "test_benefit_plans.py"
Cohesion: 0.25
Nodes (22): c(), call(), ctx_of(), _gratuity_rows(), hdr(), _posting_cases(), q(), run_line() (+14 more)

### Community 106 - "monitoring/router.py"
Cohesion: 0.33
Nodes (7): acknowledge(), run(), Acknowledge, Acknowledged, Finding, MonitorRow, RunResult

### Community 107 - "PersonActions.tsx"
Cohesion: 0.25
Nodes (13): assets(), proposeOffboarding(), proposeTransfer(), requestTermination(), startOnboarding(), HeldAssets(), PersonActions(), ProposeExit() (+5 more)

### Community 108 - "guarded"
Cohesion: 0.08
Nodes (10): Announcements, Drafting (HR executives), Never, Reading, The HR manager, guarded(), draft_announcement(), list_announcements() (+2 more)

### Community 109 - "make_candidate"
Cohesion: 0.28
Nodes (11): decide(), make_candidate(), promote(), rules_split(), test_a_promotion_is_picked_up_by_payroll_from_its_effective_date(), test_a_promotion_is_refused_if_the_designation_changed_after_the_proposal(), test_an_eligible_promotion_goes_through_approval_and_changes_designation_and_pay(), test_eligibility_is_checked_again_at_approval() (+3 more)

### Community 110 - "offers.py"
Cohesion: 0.09
Nodes (21): add_months(), _by_code(), create_on_approval(), describe_terms(), for_application(), info(), link_for(), _mac() (+13 more)

### Community 111 - "livekit"
Cohesion: 0.33
Nodes (6): command, image, ports, profiles, restart, livekit

### Community 112 - "test_hris_relations_console.py"
Cohesion: 0.23
Nodes (11): case(), emp(), test_an_hr_managers_own_grievance_is_not_in_their_queue_and_they_cannot_open_it(), test_only_the_hr_manager_reassigns_and_the_new_officer_can_work_it(), test_reassignment_refuses_the_complainant_the_same_officer_and_resolved_cases(), test_the_analytics_page_default_query_runs(), test_the_case_file_is_for_its_officer_and_the_hr_manager_and_notes_are_encrypted(), test_the_database_hides_case_notes_from_everyone_but_the_officer_and_hr_manager() (+3 more)

### Community 113 - "sql_guard.py"
Cohesion: 0.21
Nodes (4): _force_limit(), GuardRejected, _table_name(), validate()

### Community 114 - "Headcount forecast"
Cohesion: 0.50
Nodes (3): Headcount forecast, Rules, Steps

### Community 115 - "assets/router.py"
Cohesion: 0.31
Nodes (9): assign(), register(), retire(), take_back(), AssetIn, AssetOut, AssignIn, Moved (+1 more)

### Community 116 - "employees/router.py"
Cohesion: 0.11
Nodes (30): add_department(), add_designation(), add_holiday(), add_shift(), add_skill(), create(), edit(), edit_department() (+22 more)

### Community 117 - "benefits/models.py"
Cohesion: 0.15
Nodes (5): BenefitEnrolment, BenefitPlan, BenefitWindow, Claim, Dependant

### Community 118 - "test_absences.py"
Cohesion: 0.32
Nodes (11): c(), call(), code(), ctx_of(), q(), sandbox(), status(), test_a_work_day_with_nothing_recorded_is_absent_and_unpaid() (+3 more)

### Community 119 - "OrgChartPage.tsx"
Cohesion: 0.33
Nodes (6): orgAsOf(), buildTree(), OrgTree, Branch(), OrgChartPage(), OrgNode

### Community 120 - "Finding"
Cohesion: 0.29
Nodes (11): contract_expired_active(), daily_overtime(), _f(), leave_entitlement(), minimum_wage(), missing_documents(), probation_length(), safety_training() (+3 more)

### Community 121 - "submit"
Cohesion: 0.07
Nodes (33): _describe(), _enrolment(), listing(), mine(), _plan(), plans(), _window(), windows() (+25 more)

### Community 122 - "server.py"
Cohesion: 0.12
Nodes (7): check_key(), health(), lifespan(), load(), ready(), transcribe(), transcriptions()

### Community 123 - "test_declining_the_confirmation_assigns_nothing"
Cohesion: 0.22
Nodes (8): ask(), hdr(), Recording, stream(), test_declining_the_confirmation_assigns_nothing(), test_hr_executive_promotion_through_the_assistant_needs_a_confirmation_and_then_the_hr_manager(), test_performance_endpoints_enforce_scope(), test_the_assistants_pending_approvals_view_hides_names_and_pay_for_a_promotion()

### Community 124 - "findings.py"
Cohesion: 0.14
Nodes (9): architecture, frontend, graphify, langchain docs, obsidian, apply_effects(), reconcile(), record() (+1 more)

### Community 125 - "notify_many"
Cohesion: 0.07
Nodes (31): _audience(), _check_audience(), _clean(), _describe(), draft(), _on_approved(), _on_closed(), publish_direct() (+23 more)

### Community 126 - "AppShell.tsx"
Cohesion: 0.06
Nodes (61): 7. Phased Implementation Roadmap, 9. Immediate First Step (Phase H1 Kickoff Checklist), markAllRead(), notices(), Notifications(), AnalyticsPage, AnnouncementsPage, ApplicationPage (+53 more)

### Community 127 - "mine"
Cohesion: 0.16
Nodes (12): allocate(), available_for(), _comp_state(), _day_off(), _describe(), _lock(), mine(), _on_closed() (+4 more)

### Community 128 - "insights/router.py"
Cohesion: 0.26
Nodes (8): headcount(), policy_conflicts(), Backtest, Conflict, Conflicts, Forecast, MonthForecast, Statement

### Community 129 - "analytics/router.py"
Cohesion: 0.24
Nodes (10): make_monthly_report(), query(), start_monthly_report_job(), ColumnOut, MonthlyRequest, QueryOut, QueryRequest, ReportJobOut (+2 more)

### Community 130 - "build"
Cohesion: 0.17
Nodes (10): backfill(), build(), add_req(), end_for_days(), is_work(), new_emp(), pend(), work_days() (+2 more)

### Community 131 - "threads/router.py"
Cohesion: 0.23
Nodes (11): create_thread(), ApproveDecision, ChatMessage, EditDecision, EditedAction, Message, RejectDecision, Resume (+3 more)

### Community 132 - "approvals/router.py"
Cohesion: 0.35
Nodes (5): decide(), ApprovalView, DecideOut, DecideRequest, MyRequest

### Community 133 - "Promotion proposals"
Cohesion: 0.29
Nodes (6): Eligibility (checked by the system, not by you), Never, Privacy, Promotion proposals, Steps, Who can propose

### Community 135 - "test_voice.py"
Cohesion: 0.07
Nodes (19): build_for_role(), test_the_assistant_tool_is_a_confirm_action_and_hidden_from_voice(), test_payroll_tools_by_role_and_nothing_that_runs_or_pays_payroll(), test_development_tools_by_role_and_nothing_that_decides(), test_compliance_monitoring_is_offered_to_hr_and_the_payroll_officer_only(), test_the_assistant_cannot_submit_feedback_or_change_a_finding(), test_every_subagent_has_a_skills_folder_with_skills(), test_specs_point_at_existing_skill_folders() (+11 more)

### Community 136 - "errorText"
Cohesion: 0.04
Nodes (120): HRIS web app (phase H1 of `docs/HRIS_PLAN.md`), acknowledgeFinding(), commentTicket(), decide(), feedbackSummary(), findings(), grievanceCases(), offer() (+112 more)

### Community 137 - "routers.py"
Cohesion: 0.12
Nodes (17): 7. PostgreSQL Data Model & Entity Relationships, Core Tables & Key Fields, 8. Data model (schema `hr` unless noted), Add a background job, Add a new domain (example: payroll), Add a new specialist agent, Architecture, Commands (+9 more)

### Community 138 - "Skill gaps and training"
Cohesion: 0.29
Nodes (6): Assigning (HR only), Mandatory training, Never, Recommendations, Skill gaps, Skill gaps and training

### Community 139 - "validate"
Cohesion: 0.22
Nodes (10): is_work_day(), check(), counted_days(), _describe(), end_for_days(), fmt(), _holidays(), _on_approved() (+2 more)

### Community 140 - "safe_say"
Cohesion: 0.14
Nodes (10): 1. What runs where, 2. Findings that shaped the design, 3. API contract (worker → GPU), 4. Configuration, 5. Operating it, 6. Verification, Bilingual AI interview (English / বাংলা), Decision (+2 more)

### Community 141 - "search_hr_documents"
Cohesion: 0.11
Nodes (13): HR letters, Never, Other letters, Steps, What you can produce, Do not, Example, Method (+5 more)

### Community 142 - "forecast.py"
Cohesion: 0.21
Nodes (6): clauses(), find_conflicts(), _add_months(), backtest(), forecast_headcount(), project()

### Community 143 - "HR Agent: System Design & Build Plan"
Cohesion: 0.07
Nodes (28): 10. Reliability & cost, 11. Testing & evaluation, 12. Delivery roadmap, 13. Decisions needed before Phase 1, 14. Phase 0 checklist, 15. Changes vs `_antigravity_plan.md`, 1. Core principles, 3.1 Department → agent mapping (spec §4) (+20 more)

### Community 144 - "test_leave_credits.py"
Cohesion: 0.27
Nodes (14): approval_for(), boss(), c(), call(), comp_line(), ctx_of(), hdr(), q() (+6 more)

### Community 145 - "test_hris_lifecycle_assets.py"
Cohesion: 0.27
Nodes (10): code_of(), files(), test_an_exit_cannot_complete_while_the_person_still_holds_assets(), test_asset_moves_from_stock_to_a_person_and_back(), test_bad_upload_headers_and_bad_phone_corrections_are_refused_cleanly(), test_document_is_encrypted_on_disk_and_only_the_person_and_hr_can_download_it(), test_only_pdf_jpeg_png_by_content_and_only_hr_uploads(), test_transfer_proposal_from_the_web_waits_for_the_hr_manager() (+2 more)

### Community 146 - "admin/router.py"
Cohesion: 0.22
Nodes (11): change_user(), create_user(), AuditPage, AuditRow, RetentionRule, RetentionView, UserChange, UserIn (+3 more)

### Community 147 - "compliance_monitoring/agent.py"
Cohesion: 0.08
Nodes (20): Anomaly flags, How each flag is made, Never, Present it, Steps, Be careful with these points, Compliance findings, Never (+12 more)

### Community 148 - "test_statutory.py"
Cohesion: 0.21
Nodes (19): approve(), c(), call(), code_of(), ctx_of(), hdr(), paid_staff(), q() (+11 more)

### Community 149 - "feedback/router.py"
Cohesion: 0.33
Nodes (6): submit(), MonthSummary, Received, SubmitFeedback, Summary, TopicSummary

### Community 150 - "test_seed.py"
Cohesion: 0.26
Nodes (11): one(), q(), test_all_roles_have_a_user(), test_headcount(), test_leave_balances_sane(), test_no_attendance_after_exit_or_before_join(), test_org_tree_is_valid(), test_payroll_arithmetic_and_planted_errors() (+3 more)

### Community 151 - "attendance/models.py"
Cohesion: 0.22
Nodes (4): AttendanceRecord, HomeOfficePolicy, HomeOfficeRequest, Roster

### Community 152 - "Complete HRIS + Agentic HR Platform — Extension Plan"
Cohesion: 0.15
Nodes (13): 1. Strategic Architecture: One Core, Two Experiences, 3.1 Follow Existing `docs/ARCHITECTURE.md` Rules Strictly, 3. Backend Extension Architecture, 4. Database Schema Extensions (Migrations `0010`–`0013`), 5.1 Technology Choices (Minimal & Battle-Tested), 5.2 Unified App Shell Layout, 5.3 Frontend Folder Structure, 5.4 Role-Based Navigation Matrix (Driven by `GET /me -> permissions`) (+5 more)

### Community 153 - "test_home_office.py"
Cohesion: 0.39
Nodes (9): call(), ctx_of(), hdr(), q(), sandbox(), status(), test_ask_in_advance_capped_per_month_and_the_manager_approves(), test_cancel_and_absences_skip_home_office_days() (+1 more)

### Community 154 - "dbsetup.py"
Cohesion: 0.33
Nodes (3): _admin_dsn(), _langgraph_tables(), main()

### Community 155 - "test_development.py"
Cohesion: 0.23
Nodes (14): as_employee(), as_role(), c(), cycle(), drop_cycle(), emp(), sandbox(), test_360_answers_reach_the_person_without_names_and_only_from_three() (+6 more)

### Community 157 - "App.tsx"
Cohesion: 0.17
Nodes (17): authConfig, devLogin(), getToken(), me(), oidcSignIn(), request(), setToken(), signOut() (+9 more)

### Community 158 - "lifecycle/models.py"
Cohesion: 0.29
Nodes (3): HrTask, Termination, Workflow

### Community 159 - "benefits/router.py"
Cohesion: 0.11
Nodes (37): add_dependant(), add_plan(), ask_loan(), cancel_claim(), cancel_enrolment(), cancel_loan(), close_plan(), close_window() (+29 more)

### Community 160 - "post_message"
Cohesion: 0.26
Nodes (9): agent_for(), list_threads(), post_message(), resume(), _sse(), thread_state(), get_owned(), list_for() (+1 more)

### Community 161 - "test_observability.py"
Cohesion: 0.20
Nodes (3): _enable(), test_run_config_uses_masking_client_and_no_duplicate_tracer(), trace_off()

### Community 162 - "list_pending_approvals"
Cohesion: 0.22
Nodes (6): Explaining and advising, Manager approvals, Never, Show the list, You cannot decide, list_pending_approvals()

### Community 164 - "sentiment.py"
Cohesion: 0.38
Nodes (3): common_words(), score(), words()

### Community 165 - "list_my_notifications"
Cohesion: 0.20
Nodes (6): Helpdesk and notices, Holidays, Never, Notifications, Tickets, list_my_notifications()

### Community 166 - "main.py"
Cohesion: 0.05
Nodes (15): register_handlers(), id_token(), idp(), token_endpoint(), old_records(), test_the_retention_page_is_for_the_audit_roles_and_shows_what_is_due(), test_with_removal_off_the_job_only_counts(), test_with_removal_on_expired_records_go_and_candidates_are_anonymised() (+7 more)

### Community 168 - "observability.py"
Cohesion: 0.15
Nodes (9): 9. After the interview, 2. Where we start (how text chat works today), 5. Identity and access (the security core), chat_ctx(), _client(), mask(), run_config(), tracer() (+1 more)

### Community 169 - "3.2 Complete New & Expanded REST API Surface (`/api/v1`)"
Cohesion: 0.17
Nodes (12): 3.2 Complete New & Expanded REST API Surface (`/api/v1`), A. Identity, Admin & Governance, B. Core HR, Directory & Org Structure (`modules/employees/router.py`), C. Leave Management (`modules/leave/router.py`), D. Attendance & Shifts (`modules/attendance/router.py`), E. Approvals (`modules/approvals/router.py` — extensions), F. Recruitment / Full ATS (`modules/recruitment/router.py` — extensions), G. Payroll & Compensation (`modules/payroll/router.py` — extensions) (+4 more)

### Community 170 - "ensure_open"
Cohesion: 0.48
Nodes (4): closed_months(), ensure_open(), is_closed(), message()

### Community 171 - "trace.py"
Cohesion: 0.24
Nodes (4): _short(), event(), stream_events(), text_of()

### Community 172 - "get_feedback_summary"
Cohesion: 0.22
Nodes (5): Anonymous employee feedback, Never, Steps, Proactive operations (Phase 7), get_feedback_summary()

### Community 175 - "emp"
Cohesion: 0.25
Nodes (6): emp(), test_carry_forward_counts_a_year_in_which_the_person_never_opened_leave(), scenario(), test_next_year_opens_in_december_without_carry_forward_and_adds_it_once_the_year_is_over(), scenario(), write()

### Community 176 - "CV screening review"
Cohesion: 0.29
Nodes (6): CV screening review, Flags, Limits to mention when it matters, Never, Presenting results, What the score means (rubric v1, advisory)

### Community 177 - "audit"
Cohesion: 0.15
Nodes (10): 2. System architecture, 15. Reconciliation with `HRIS_EXTENSION_PLAN.md`, 2. Where we are today, Adopted as written, Changed, with the reason, Open items in both plans, What the extension plan adds that this plan lacked, What this plan adds that the extension plan does not cover (+2 more)

### Community 178 - "scripted"
Cohesion: 0.06
Nodes (63): build_registry(), create_app(), lifespan(), scripted(), tool_call(), c(), test_me_and_sysadmin_cannot_chat(), test_requires_token() (+55 more)

### Community 180 - "shifts_on"
Cohesion: 0.23
Nodes (6): _fmt(), mine(), shifts_on(), week(), my_roster(), roster_week()

### Community 181 - "Enterprise HR Agent — System Architecture & Implementation Plan"
Cohesion: 0.07
Nodes (28): 10. Phased Implementation Roadmap (MVP → Full Enterprise), 11. Recommended Immediate Next Steps, 1. Executive Summary & Core Engineering Principles, 2. High-Level System Architecture, 3.1 Department-to-Subagent Mapping, 3.2 Exact LangChain Deep Agents Implementation Blueprint, 3.3 Multi-Agent Workflow Examples, 3. Multi-Agent Architecture (LangChain Deep Agents) (+20 more)

### Community 188 - "_encode"
Cohesion: 0.50
Nodes (3): _decode(), _encode(), _timestamptz()

### Community 191 - "login"
Cohesion: 0.05
Nodes (84): login(), sql(), c(), restore(), test_a_new_login_with_a_privileged_role_starts_as_employee(), test_a_switched_off_login_is_refused_and_nobody_changes_their_own(), test_an_upload_stuck_while_indexing_is_marked_failed(), test_lowering_a_role_is_immediate_and_raising_one_waits_for_the_hr_manager() (+76 more)

### Community 194 - "3. Scope: modules and capabilities"
Cohesion: 0.18
Nodes (11): 3.10 Portals (how people see it), 3.1 Core HR (employee master and organisation), 3.2 Recruitment and onboarding (applicant tracking), 3.3 Time, attendance and leave, 3.4 Payroll and compensation, 3.5 Performance, goals and development, 3.6 Benefits, claims, loans and assets, 3.7 Employee relations and compliance (+3 more)

### Community 195 - "PageParams"
Cohesion: 0.22
Nodes (7): 4.1 Backend, 4.2 Frontend, 4.3 How the agent and the HRIS fit together, 4. Architecture decisions, Page, page_params(), PageParams

### Community 199 - "__main__.py"
Cohesion: 0.43
Nodes (3): create_schema(), get_admin_engine(), main()

### Community 202 - "Appraisal summaries"
Cohesion: 0.50
Nodes (3): Appraisal summaries, Never, Who sees what

### Community 203 - "HR tickets"
Cohesion: 0.33
Nodes (5): After, Do not open a ticket for, HR tickets, Open a ticket when, Writing it

### Community 204 - "conn"
Cohesion: 0.40
Nodes (4): include_name(), run_migrations_online(), conn(), kb()

### Community 207 - "entrypoint"
Cohesion: 0.25
Nodes (4): entrypoint(), left_for_good(), on_left(), load_for_agent()

### Community 210 - "Interview planning"
Cohesion: 0.25
Nodes (6): Question patterns by skill type, Book an interview, Interview planning, Never, Questions, Questions that must never be asked

### Community 211 - "_on_approved"
Cohesion: 0.39
Nodes (6): _describe(), _lock(), _on_approved(), _on_closed(), policy(), _work_days()

### Community 220 - "_budget"
Cohesion: 0.50
Nodes (3): _budget(), _describe(), _on_closed()

### Community 233 - "import_csv"
Cohesion: 0.12
Nodes (10): holidays(), mark(), _mark(), recheck(), scheduled(), import_attendance(), import_csv(), ImportRejected (+2 more)

## Knowledge Gaps
- **348 isolated node(s):** `reference-langchain`, `name`, `private`, `version`, `type` (+343 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 1637 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **55 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `HRRequestContext` connect `HRRequestContext` to `employee_relations/agent.py`, `my_projection`, `test_pay_policy.py`, `test_hiring.py`, `talent/agent.py`, `test_interviews.py`, `test_knowledge.py`, `test_recruitment.py`, `today`, `collect`, `get_engine`, `recruitment/router.py`, `test_report_jobs.py`, `authorize`, `test_performance.py`, `AuditEvent`, `test_proactive.py`, `assets/service.py`, `ApprovalRequest`, `leave/tools.py`, `grievances/router.py`, `payroll/service.py`, `employee_development/agent.py`, `re`, `performance/router.py`, `insert`, `relations/router.py`, `feedback.py`, `test_payroll.py`, `policy.py`, `library.py`, `notify`, `current`, `fastapi`, `employee_ops/agent.py`, `test_analytics.py`, `attendance/router.py`, `interview/selftest.py`, `interviews/service.py`, `lifecycle/router.py`, `leave/router.py`, `employee_lifecycle/agent.py`, `asyncio`, `relations/service.py`, `save`, `payroll/router.py`, `pydantic`, `session`, `test_benefits.py`, `get_report_status`, `interview/worker.py`, `upload_document`, `db.py`, `test_lifecycle_relations.py`, `deps.py`, `grievances/tools.py`, `test_history.py`, `test_benefit_plans.py`, `monitoring/router.py`, `guarded`, `offers.py`, `assets/router.py`, `employees/router.py`, `test_absences.py`, `submit`, `notify_many`, `mine`, `insights/router.py`, `analytics/router.py`, `threads/router.py`, `approvals/router.py`, `routers.py`, `validate`, `search_hr_documents`, `forecast.py`, `HR Agent: System Design & Build Plan`, `test_leave_credits.py`, `admin/router.py`, `compliance_monitoring/agent.py`, `test_statutory.py`, `feedback/router.py`, `Complete HRIS + Agentic HR Platform — Extension Plan`, `test_home_office.py`, `benefits/router.py`, `post_message`, `list_pending_approvals`, `list_my_notifications`, `observability.py`, `get_feedback_summary`, `audit`, `shifts_on`, `Enterprise HR Agent — System Architecture & Implementation Plan`, `import_csv`?**
  _High betweenness centrality (0.332) - this node is a cross-community bridge._
- **Are the 681 inferred relationships involving `HRRequestContext` (e.g. with `11. Recommended Immediate Next Steps` and `5.1 Tool-to-Service Pattern (Zero Business Logic in Prompts)`) actually correct?**
  _`HRRequestContext` has 681 INFERRED edges - model-reasoned connections that need verification._
- **What connects `reference-langchain`, `name`, `private` to the rest of the system?**
  _348 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `employee_relations/agent.py` be split into smaller, more focused modules?**
  _Cohesion score 0.052083333333333336 - nodes in this community are weakly interconnected._
- **Why does `HRIS web app (phase H1 of `docs/HRIS_PLAN.md`)` connect `errorText` to `routers.py`, `get_engine`, `recruitment/router.py`, `authorize`, `MyReviewPage.tsx`, `payroll/service.py`, `post`, `Chat.tsx`, `re`, `performance/router.py`, `insert`, `PayrollPage.tsx`, `feedback.py`, `notify`, `current`, `employee_ops/agent.py`, `interviews/service.py`, `lifecycle/router.py`, `PageParams`, `HRRequestContext`, `__main__.py`, `relations/service.py`, `payroll/router.py`, `MasterDataPage.tsx`, `session`, `Development.tsx`, `interview/worker.py`, `isoDay`, `OrgChartPage.tsx`, `AppShell.tsx`, `mine`?**
  _High betweenness centrality (0.214) - this node is a cross-community bridge._
- **Are the 5 inferred relationships involving `authorize()` (e.g. with `architecture` and `Rules`) actually correct?**
  _`authorize()` has 5 INFERRED edges - model-reasoned connections that need verification._
- **Should `my_projection` be split into smaller, more focused modules?**
  _Cohesion score 0.08095238095238096 - nodes in this community are weakly interconnected._