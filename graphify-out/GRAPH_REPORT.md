# Graph Report - HR_AGENT  (2026-12-04)

## Corpus Check
- 483 files · ~284,332 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 21 file(s) not represented in the graph (top: (none) 9, .j2 5, .ini 1)

## Summary
- 5122 nodes · 15693 edges · 177 communities (155 shown, 22 thin omitted)
- Extraction: 92% EXTRACTED · 8% INFERRED · 0% AMBIGUOUS · INFERRED: 1279 edges (avg confidence: 0.94)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `5ba6ff89`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- development.py
- NotFound
- test_pay_policy.py
- HR Agent: System Design & Build Plan
- guarded
- test_interviews.py
- seed/documents.py
- test_recruitment.py
- Invalid
- test_knowledge.py
- get_engine
- db.py
- AGENTS.md
- .mcp.json
- hr-agent
- test_report_jobs.py
- compensation.py
- Base
- minio
- HRIS plan: a traditional HRIS next to the HR agent
- test_lifecycle_relations.py
- api.ts
- anomalies.py
- recruitment/router.py
- test_proactive.py
- retention/service.py
- test_performance.py
- interviews/service.py
- Finding
- grievances/router.py
- scripted
- payroll/service.py
- Making the HR assistant voice-capable: full plan
- employee_development/agent.py
- post
- login
- charts.py
- today
- performance/router.py
- test_security_hitl.py
- relations/router.py
- settlement.py
- current_ctx
- test_payroll.py
- test_hiring.py
- oidc.ts
- MyReviewPage.tsx
- guard_middleware
- OrgChartPage.tsx
- test_interview_flow.py
- offers.py
- employee_ops/agent.py
- approvals/service.py
- main.py
- dbsetup.py
- pathlib
- test_analytics.py
- sqlalchemy
- Job description writing
- InterviewJoin.tsx
- Enterprise HR Agent — System Architecture & Implementation Plan
- compilerOptions
- asyncio
- config.py
- lifecycle/router.py
- errorText
- employee_lifecycle/agent.py
- grievances/service.py
- test_auth_ratelimit.py
- identity/router.py
- supervisor.py
- handlers.py
- payroll/router.py
- Chat.tsx
- lifecycle/service.py
- pydantic
- auth.py
- search_hr_documents
- server.py
- 3. Scope: modules and capabilities
- workforce_intelligence/agent.py
- services
- beat
- worker
- detectors.py
- ingest.py
- KPI definitions
- AI interview agent: production plan
- x-hr-agent
- Settings
- list_pending_approvals
- redis
- healthcheck
- leave/service.py
- employees/router.py
- assets/router.py
- core/__init__.py
- announcements/router.py
- threads/router.py
- employee_relations/agent.py
- PayrollPage.tsx
- test_seed.py
- 3.2 Complete New & Expanded REST API Surface (`/api/v1`)
- HRRequestContext
- monitoring/router.py
- interviews/router.py
- crypto.py
- LibraryPage.tsx
- session
- livekit
- Complete HRIS + Agentic HR Platform — Extension Plan
- sql_guard.py
- Headcount forecast
- report.py
- PageParams
- Interview planning
- admin/service.py
- ensure
- Skill gaps and training
- test_hris_relations_console.py
- conftest.py
- run_config
- audit
- backtest
- AppShell.tsx
- test_leave_year.py
- insights/router.py
- analytics/router.py
- json
- Appraisal summaries
- approvals/router.py
- middleware.py
- AgentTrace
- feedback.py
- threads/schemas.py
- Architecture
- subagents/__init__.py
- conflicts.py
- check
- test_hris_recruitment.py
- admin/router.py
- get_current_date
- UsersPage.tsx
- test_hris_lifecycle_assets.py
- mail.py
- templates.py
- tax.py
- notifications/router.py
- 7. FastAPI backend
- upload_document
- Performance improvement plans
- 6. What the voice assistant may do (tool policy)
- Promotion proposals
- voice/router.py
- monitoring/rules.py
- c
- re
- authorize
- Transfers
- io
- CV screening review
- AuditEvent
- Policy conflicts
- get_my_attendance_summary
- sse.py
- CLAUDE.md
- Reading monitor findings
- svc.sh
- routers.py

## God Nodes (most connected - your core abstractions)
1. `HRRequestContext` - 658 edges
2. `session()` - 237 edges
3. `authorize()` - 184 edges
4. `Invalid` - 175 edges
5. `errorText()` - 165 edges
6. `NotFound` - 143 edges
7. `Conflict` - 141 edges
8. `json()` - 121 edges
9. `humanize()` - 111 edges
10. `scripted()` - 111 edges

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

## Communities (177 total, 22 thin omitted)

### Community 0 - "development.py"
Cohesion: 0.11
Nodes (18): fernet(), delete(), get(), _path(), put(), upload(), remove_holiday(), upload() (+10 more)

### Community 1 - "NotFound"
Cohesion: 0.08
Nodes (34): NotFound, transcript(), transcript(), add_candidate(), _audit(), candidate(), check_cv(), cv_file() (+26 more)

### Community 2 - "test_pay_policy.py"
Cohesion: 0.24
Nodes (23): approve(), call(), closed_leaver(), ctx_of(), hdr(), q(), record(), sandbox() (+15 more)

### Community 3 - "HR Agent: System Design & Build Plan"
Cohesion: 0.09
Nodes (23): 10. Reliability & cost, 11. Testing & evaluation, 12. Delivery roadmap, 13. Decisions needed before Phase 1, 14. Phase 0 checklist, 15. Changes vs `_antigravity_plan.md`, 1. Core principles, 3.1 Department → agent mapping (spec §4) (+15 more)

### Community 4 - "guarded"
Cohesion: 0.07
Nodes (18): Candidate decisions, Draft an email, Never, Propose a decision, Role limits, Run a screening batch, guarded(), invite_candidate_to_ai_interview() (+10 more)

### Community 5 - "test_interviews.py"
Cohesion: 0.06
Nodes (45): build_for_role(), at(), bangla_on(), call(), code_of(), ctx_of(), invite(), q() (+37 more)

### Community 6 - "seed/documents.py"
Cohesion: 0.11
Nodes (11): cv_sections(), cvs(), employee_docs(), main(), pdf(), policies(), render_cv_docx(), render_cv_pdf() (+3 more)

### Community 7 - "test_recruitment.py"
Cohesion: 0.10
Nodes (48): Controls and evidence, Known limits (reviewers must read), Recruitment screening: bias and fairness checklist (rubric v1), Sign-off, What the screening does, _app(), c(), call() (+40 more)

### Community 8 - "Invalid"
Cohesion: 0.07
Nodes (35): Conflict, Invalid, _screen(), submit(), _locked_case(), _pick_officer(), reassign(), set_status() (+27 more)

### Community 9 - "test_knowledge.py"
Cohesion: 0.18
Nodes (17): allowed_files(), clause_of(), conn(), ctx(), identities(), kb(), run(), test_conflicting_active_policies_both_surface() (+9 more)

### Community 10 - "get_engine"
Cohesion: 0.11
Nodes (44): get_engine(), clean_test_tickets(), wipe(), att_restore(), balance(), call(), check(), ctx_of() (+36 more)

### Community 11 - "db.py"
Cohesion: 0.10
Nodes (7): configure(), _decode(), _encode(), fk(), make_async_engine(), _timestamptz(), annual_prorata()

### Community 15 - "test_report_jobs.py"
Cohesion: 0.17
Nodes (22): report(), call(), ctx_of(), hdr(), job_row(), q(), queued(), sandbox() (+14 more)

### Community 17 - "compensation.py"
Cohesion: 0.10
Nodes (20): bonus_lines(), propose(), _approver(), _check(), _describe(), _latest(), _locked_until(), _on_approved() (+12 more)

### Community 18 - "Base"
Cohesion: 0.05
Nodes (67): 2. Current-State Gap Audit (Module by Module), Base, HrTable, ReportJob, Announcement, Asset, AssetAssignment, AttendanceRecord (+59 more)

### Community 19 - "minio"
Cohesion: 0.22
Nodes (9): MINIO_ROOT_PASSWORD, MINIO_ROOT_USER, command, environment, image, ports, restart, volumes (+1 more)

### Community 20 - "HRIS plan: a traditional HRIS next to the HR agent"
Cohesion: 0.12
Nodes (15): 10. Delivery roadmap, 11. Decisions needed from you, 12. Risks, 13. Definition of done for a module, 14. First steps, 1. Goal, 6. Roles and permissions, 7. Security, resilience and operations (+7 more)

### Community 21 - "test_lifecycle_relations.py"
Cohesion: 0.15
Nodes (47): c(), call(), ctx_in(), ctx_of(), decide(), _default_type(), finish_all_tasks(), hdr() (+39 more)

### Community 22 - "api.ts"
Cohesion: 0.02
Nodes (213): ackStatus(), activePips(), adjustments(), analyticsViews(), announcementDrafts(), announcements(), application(), appraisals() (+205 more)

### Community 23 - "anomalies.py"
Cohesion: 0.19
Nodes (10): baseline(), duplicate_bank_account(), late_pattern(), _outliers(), overtime_outlier(), pay_jump(), payroll_after_exit(), _people() (+2 more)

### Community 24 - "recruitment/router.py"
Cohesion: 0.06
Nodes (46): apply(), confirm(), offer_info(), offer_respond(), vacancies(), add_candidate(), ai_interview(), change_vacancy() (+38 more)

### Community 25 - "test_proactive.py"
Cohesion: 0.07
Nodes (59): c(), call(), codes(), ctx_of(), _expire(), hdr(), keys(), q() (+51 more)

### Community 26 - "retention/service.py"
Cohesion: 0.07
Nodes (23): stored_cv_key(), _is_white(), _ocr(), parse_cv(), _parse_docx(), _parse_pdf(), ParsedCV, ParseError (+15 more)

### Community 27 - "test_performance.py"
Cohesion: 0.12
Nodes (46): Forbidden, ask(), c(), call(), code_of(), ctx_of(), decide(), hdr() (+38 more)

### Community 28 - "interviews/service.py"
Cohesion: 0.12
Nodes (18): local(), add_turn(), build_questions(), _by_code(), _enqueue(), info(), invitation_text(), languages() (+10 more)

### Community 29 - "Finding"
Cohesion: 0.29
Nodes (11): contract_expired_active(), daily_overtime(), _f(), leave_entitlement(), minimum_wage(), missing_documents(), probation_length(), safety_training() (+3 more)

### Community 30 - "grievances/router.py"
Cohesion: 0.24
Nodes (15): acknowledge(), add_note(), reassign(), register(), status(), CaseFile, CaseOut, CaseStep (+7 more)

### Community 31 - "scripted"
Cohesion: 0.06
Nodes (60): build_registry(), create_app(), lifespan(), scripted(), tool_call(), c(), chat(), RateLimitedModel (+52 more)

### Community 32 - "payroll/service.py"
Cohesion: 0.07
Nodes (34): Payroll and performance (Phase 6), import_csv(), ImportRejected, approved_for(), absence_deduction(), monthly_tax(), net_pay(), overtime_pay() (+26 more)

### Community 33 - "Making the HR assistant voice-capable: full plan"
Cohesion: 0.10
Nodes (18): 3. How it fits what already exists, 0.1 Scope change (2026-11-29, after the first browser test), 0. Spike results (2026-11-29, fake data only), 10. Tests and evaluation, 11. Phases, 12. Risks, 13. Decisions needed from you, 14. Not verified (+10 more)

### Community 34 - "employee_development/agent.py"
Cohesion: 0.12
Nodes (18): 3.5 Tools per subagent (thin adapters → services), Steps, spec(), tools_for(), analyze_skill_gaps(), assign_training(), _day(), generate_appraisal_summary() (+10 more)

### Community 35 - "post"
Cohesion: 0.04
Nodes (68): acknowledgeFinding(), acknowledgeGrievance(), acknowledgePolicy(), analyticsQuery(), answer360(), assignAsset(), cancelLeave(), checkLeave() (+60 more)

### Community 36 - "login"
Cohesion: 0.04
Nodes (87): login(), sql(), as_employee(), as_role(), c(), cycle(), drop_cycle(), emp() (+79 more)

### Community 37 - "charts.py"
Cohesion: 0.17
Nodes (11): _c(), _clip(), columns(), _css(), _finish(), fmt_int(), hbar(), line() (+3 more)

### Community 38 - "today"
Cohesion: 0.07
Nodes (30): today(), my_month(), summary(), purge_comments(), team(), appraisal_history(), appraisal_summary(), assign_training() (+22 more)

### Community 39 - "performance/router.py"
Cohesion: 0.06
Nodes (63): add_goal(), answer_360(), assign(), calibrate(), change_goal(), close_cycle(), create_cycle(), give_feedback() (+55 more)

### Community 40 - "test_security_hitl.py"
Cohesion: 0.11
Nodes (18): clean_test_artifacts(), wipe(), delegate(), login(), stream(), test_hitl_resume_persists_across_app_restart(), test_pii_guard_blocks_sensitive_writes_to_memory(), test_resume_validates_decisions_schema() (+10 more)

### Community 41 - "relations/router.py"
Cohesion: 0.23
Nodes (14): comment(), create(), update(), Comment, Commented, CommentIn, QueueRow, TeamMember (+6 more)

### Community 42 - "settlement.py"
Cohesion: 0.11
Nodes (11): _describe(), _on_approved(), _on_closed(), _run_status(), _service_months(), balance(), _by_item(), default_separation() (+3 more)

### Community 43 - "current_ctx"
Cohesion: 0.21
Nodes (8): current_ctx(), identity_by_email(), submit(), MonthSummary, Received, SubmitFeedback, Summary, TopicSummary

### Community 44 - "test_payroll.py"
Cohesion: 0.14
Nodes (35): ask(), call(), ctx_of(), employee_in_run(), hdr(), prepared(), q(), Recording (+27 more)

### Community 46 - "test_hiring.py"
Cohesion: 0.06
Nodes (37): 1. What runs where, 3. API contract (worker → GPU), 4. Configuration, 5. Operating it, 6. Verification, Bilingual AI interview (English / বাংলা), 8. The interviewer agent, End (+29 more)

### Community 47 - "oidc.ts"
Cohesion: 0.16
Nodes (17): ApiError, devLogin(), downloadProtected(), getToken(), me(), oidcSignIn(), request(), setToken() (+9 more)

### Community 48 - "MyReviewPage.tsx"
Cohesion: 0.13
Nodes (23): calibrate(), goalCheckin(), request360(), results360(), submitManagerReview(), Answers(), Manage360(), My360() (+15 more)

### Community 49 - "guard_middleware"
Cohesion: 0.08
Nodes (11): After, Do not open a ticket for, HR tickets, Open a ticket when, Writing it, AuditMiddleware, guard_middleware(), SubagentNameMiddleware (+3 more)

### Community 50 - "OrgChartPage.tsx"
Cohesion: 0.39
Nodes (5): buildTree(), OrgTree, Branch(), OrgChartPage(), OrgNode

### Community 51 - "test_interview_flow.py"
Cohesion: 0.09
Nodes (21): flow(), _Model, says(), test_a_dead_model_asks_for_a_repeat_a_few_times_and_then_stops_asking(), test_a_safe_lead_in_is_spoken_before_the_next_question(), test_an_unsafe_reply_is_not_spoken(), test_decide_returns_none_when_the_model_is_too_slow(), test_decide_sends_the_history_and_returns_the_decision() (+13 more)

### Community 52 - "offers.py"
Cohesion: 0.09
Nodes (20): add_months(), _by_code(), check_terms(), create_on_approval(), describe_terms(), for_application(), info(), link_for() (+12 more)

### Community 53 - "employee_ops/agent.py"
Cohesion: 0.11
Nodes (15): HR manager, Never, Payroll, Payroll officer: checking a month, Salary slips (everyone), Settlement estimates (payroll officer), spec(), tools_for() (+7 more)

### Community 54 - "approvals/service.py"
Cohesion: 0.07
Nodes (34): Rules, DomainError, Expired, NotAllowed, ApprovalRequest, close(), count_mine_pending(), count_pending() (+26 more)

### Community 55 - "main.py"
Cohesion: 0.05
Nodes (15): register_handlers(), id_token(), idp(), token_endpoint(), old_records(), test_the_retention_page_is_for_the_audit_roles_and_shows_what_is_due(), test_with_removal_off_the_job_only_counts(), test_with_removal_on_expired_records_go_and_candidates_are_anonymised() (+7 more)

### Community 56 - "dbsetup.py"
Cohesion: 0.33
Nodes (3): _admin_dsn(), _langgraph_tables(), main()

### Community 57 - "pathlib"
Cohesion: 0.09
Nodes (14): BrokenModel, ScriptedModel, Recording, parse(), Recording, run_delegation(), skill_files(), system_text() (+6 more)

### Community 58 - "test_analytics.py"
Cohesion: 0.10
Nodes (27): call(), _clock(), ctx_of(), hdr(), q(), stream(), test_a_slow_query_is_cancelled_by_the_timeout(), test_agent_runs_a_query_and_a_refused_query_does_not_crash_the_run() (+19 more)

### Community 59 - "sqlalchemy"
Cohesion: 0.04
Nodes (38): upgrade(), upgrade(), downgrade(), upgrade(), downgrade(), upgrade(), upgrade(), upgrade() (+30 more)

### Community 60 - "Job description writing"
Cohesion: 0.29
Nodes (5): Job description layout, Content rules, Job description writing, Never, Steps

### Community 61 - "InterviewJoin.tsx"
Cohesion: 0.07
Nodes (43): careersApply(), careersConfirm(), interviewInfo(), interviewJoin(), offerInfo(), offerRespond(), publicPost(), Apply() (+35 more)

### Community 62 - "Enterprise HR Agent — System Architecture & Implementation Plan"
Cohesion: 0.08
Nodes (24): 10. Phased Implementation Roadmap (MVP → Full Enterprise), 11. Recommended Immediate Next Steps, 1. Executive Summary & Core Engineering Principles, 2. High-Level System Architecture, 3.1 Department-to-Subagent Mapping, 3.2 Exact LangChain Deep Agents Implementation Blueprint, 3.3 Multi-Agent Workflow Examples, 3. Multi-Agent Architecture (LangChain Deep Agents) (+16 more)

### Community 63 - "compilerOptions"
Cohesion: 0.12
Nodes (15): compilerOptions, isolatedModules, jsx, lib, module, moduleResolution, noEmit, noFallthroughCasesInSwitch (+7 more)

### Community 64 - "asyncio"
Cohesion: 0.07
Nodes (16): 2. Findings that shaped the design, main(), decide(), Decision, blocked_by(), safe_say(), converse(), agent_quiet() (+8 more)

### Community 65 - "config.py"
Cohesion: 0.07
Nodes (15): entrypoint(), left_for_good(), on_left(), prewarm(), make_model(), identity_by_user_id(), load_for_agent(), build_interview_stt() (+7 more)

### Community 66 - "lifecycle/router.py"
Cohesion: 0.15
Nodes (22): complete_task(), propose_offboarding(), propose_transfer(), request_termination(), review_termination(), start_onboarding(), withdraw_termination(), CompleteOut (+14 more)

### Community 67 - "errorText"
Cohesion: 0.04
Nodes (110): HRIS web app (phase H1 of `docs/HRIS_PLAN.md`), addHoliday(), addSkill(), assignTraining(), certificatePath(), commentTicket(), completeTask(), createTicket() (+102 more)

### Community 68 - "employee_lifecycle/agent.py"
Cohesion: 0.11
Nodes (17): Before you start, Never, Onboarding, Report progress, Start it, The checklist (tasks and owners), When it completes, spec() (+9 more)

### Community 69 - "grievances/service.py"
Cohesion: 0.15
Nodes (12): case_file(), cases(), mine(), officers(), _audit(), case_file(), list_cases(), my_cases() (+4 more)

### Community 70 - "test_auth_ratelimit.py"
Cohesion: 0.17
Nodes (12): chat(), me(), oidc(), test_algorithm_confusion_is_rejected(), test_bad_oidc_tokens_are_rejected(), test_daily_limit(), test_dev_tokens_only_work_when_enabled(), test_rate_limit_per_user_with_retry_after() (+4 more)

### Community 71 - "identity/router.py"
Cohesion: 0.19
Nodes (10): auth_config(), dev_token(), me(), oidc_token(), AuthConfig, DevLogin, MeOut, OidcCallback (+2 more)

### Community 72 - "supervisor.py"
Cohesion: 0.13
Nodes (7): build_agent(), build_backend(), tools_for(), get_my_profile(), list_holidays(), build_voice_graph(), voice_style()

### Community 73 - "handlers.py"
Cohesion: 0.07
Nodes (15): run(), no_shows_task(), reminders_task(), send_invite_task(), expire_approvals(), monthly_digest(), purge_feedback(), run_anomalies() (+7 more)

### Community 74 - "payroll/router.py"
Cohesion: 0.06
Nodes (62): at_version(), base_amount(), FestivalBonus, Gratuity, GratuityTier, PerformanceBonus, Policy, preset() (+54 more)

### Community 75 - "Chat.tsx"
Cohesion: 0.04
Nodes (56): dependencies, livekit-client, react, react-dom, react-markdown, react-router-dom, remark-gfm, @tanstack/react-query (+48 more)

### Community 76 - "lifecycle/service.py"
Cohesion: 0.09
Nodes (26): count_held(), list_terminations(), offboarding_preview(), tasks(), workflow(), workflows(), _audit(), complete_task() (+18 more)

### Community 77 - "pydantic"
Cohesion: 0.11
Nodes (13): read_capped(), import_attendance(), ImportOut, MonthSummary, require_ack(), upload(), AckRequirement, AckStatus (+5 more)

### Community 78 - "auth.py"
Cohesion: 0.21
Nodes (8): discovery(), exchange_code(), issue_token(), _issuer(), _jwks_client(), _signing_key(), TokenError, verify()

### Community 79 - "search_hr_documents"
Cohesion: 0.12
Nodes (12): HR letters, Never, Other letters, Steps, What you can produce, Do not, Example, Method (+4 more)

### Community 80 - "server.py"
Cohesion: 0.16
Nodes (7): check_key(), health(), lifespan(), load(), ready(), transcribe(), transcriptions()

### Community 81 - "3. Scope: modules and capabilities"
Cohesion: 0.18
Nodes (11): 3.10 Portals (how people see it), 3.1 Core HR (employee master and organisation), 3.2 Recruitment and onboarding (applicant tracking), 3.3 Time, attendance and leave, 3.4 Payroll and compensation, 3.5 Performance, goals and development, 3.6 Benefits, claims, loans and assets, 3.7 Employee relations and compliance (+3 more)

### Community 82 - "workforce_intelligence/agent.py"
Cohesion: 0.06
Nodes (26): 16. Build log: deviations from this plan (as built), Anonymous employee feedback, Never, Steps, Caveats to state when relevant, Generate, Monthly HR report, Never (+18 more)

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

### Community 87 - "ingest.py"
Cohesion: 0.08
Nodes (16): aembed_query(), embed_passages(), embed_query(), _model(), chunk(), ingest(), read_lines(), fail_stuck() (+8 more)

### Community 88 - "KPI definitions"
Cohesion: 0.50
Nodes (3): Comparing numbers, KPI definitions, Never

### Community 89 - "AI interview agent: production plan"
Cohesion: 0.12
Nodes (17): 0. What is built (2026-11-30), 10. Data model (new tables, schema `hr`, one Alembic migration), 11. Security and privacy, 12. Capacity and performance, 13. Testing, 14. Observability and operations, 15. Phased plan, 16. Decisions needed (+9 more)

### Community 90 - "x-hr-agent"
Cohesion: 0.25
Nodes (8): x-hr-agent, build, env_file, image, network_mode, restart, user, volumes

### Community 92 - "list_pending_approvals"
Cohesion: 0.22
Nodes (6): Explaining and advising, Manager approvals, Never, Show the list, You cannot decide, list_pending_approvals()

### Community 93 - "redis"
Cohesion: 0.29
Nodes (7): depends_on, redis, worker, condition, condition, depends_on, depends_on

### Community 94 - "healthcheck"
Cohesion: 0.43
Nodes (7): interval, retries, start_period, test, timeout, healthcheck, healthcheck

### Community 95 - "leave/service.py"
Cohesion: 0.12
Nodes (21): is_work_day(), cancel(), check(), submit(), Away, Balance, CancelOut, CheckOut (+13 more)

### Community 96 - "employees/router.py"
Cohesion: 0.13
Nodes (26): add_department(), add_designation(), add_holiday(), add_shift(), add_skill(), create(), edit(), edit_department() (+18 more)

### Community 97 - "assets/router.py"
Cohesion: 0.31
Nodes (9): assign(), register(), retire(), take_back(), AssetIn, AssetOut, AssignIn, Moved (+1 more)

### Community 98 - "core/__init__.py"
Cohesion: 0.05
Nodes (18): permissions_for(), View, _enqueue(), _jsonable(), generate_report_task(), _audience(), _describe(), _on_approved() (+10 more)

### Community 99 - "announcements/router.py"
Cohesion: 0.32
Nodes (6): draft(), publish(), AnnouncementIn, AnnouncementOut, Drafted, DraftRow

### Community 100 - "threads/router.py"
Cohesion: 0.18
Nodes (11): agent_for(), rate_limited(), create_thread(), list_threads(), post_message(), resume(), _sse(), thread_state() (+3 more)

### Community 101 - "employee_relations/agent.py"
Cohesion: 0.07
Nodes (21): Announcements, Drafting (HR executives), Never, Reading, The HR manager, For HR officers, Grievance intake, If someone is in danger or being harmed now (+13 more)

### Community 102 - "PayrollPage.tsx"
Cohesion: 0.08
Nodes (35): calculateBonus(), creditPfReturn(), payrollExportPath(), payrollStep(), proposeAdjustment(), proposeSettlement(), approverText(), BonusCalculator() (+27 more)

### Community 103 - "test_seed.py"
Cohesion: 0.26
Nodes (11): one(), q(), test_all_roles_have_a_user(), test_headcount(), test_leave_balances_sane(), test_no_attendance_after_exit_or_before_join(), test_org_tree_is_valid(), test_payroll_arithmetic_and_planted_errors() (+3 more)

### Community 104 - "3.2 Complete New & Expanded REST API Surface (`/api/v1`)"
Cohesion: 0.17
Nodes (12): 3.2 Complete New & Expanded REST API Surface (`/api/v1`), A. Identity, Admin & Governance, B. Core HR, Directory & Org Structure (`modules/employees/router.py`), C. Leave Management (`modules/leave/router.py`), D. Attendance & Shifts (`modules/attendance/router.py`), E. Approvals (`modules/approvals/router.py` — extensions), F. Recruitment / Full ATS (`modules/recruitment/router.py` — extensions), G. Payroll & Compensation (`modules/payroll/router.py` — extensions) (+4 more)

### Community 105 - "HRRequestContext"
Cohesion: 0.03
Nodes (87): 5. Data model additions (outline), HRRequestContext, allowed_views(), describe(), recent(), status(), open_file(), sections_for() (+79 more)

### Community 106 - "monitoring/router.py"
Cohesion: 0.25
Nodes (9): acknowledge(), findings(), overview(), run(), Acknowledge, Acknowledged, Finding, MonitorRow (+1 more)

### Community 107 - "interviews/router.py"
Cohesion: 0.36
Nodes (8): info(), join(), CodeIn, InfoOut, JoinIn, JoinOut, TranscriptOut, TurnOut

### Community 108 - "crypto.py"
Cohesion: 0.19
Nodes (7): blind_index(), check_key(), decrypt(), encrypt(), encrypt_existing(), _keys(), mask()

### Community 109 - "LibraryPage.tsx"
Cohesion: 0.14
Nodes (15): addCandidate(), base64(), policyPath(), reindexPolicy(), retirePolicy(), startScreening(), uploadPolicy(), Acks() (+7 more)

### Community 110 - "session"
Cohesion: 0.04
Nodes (60): now(), session(), Unavailable, main(), _finish(), run(), start(), _check_audience() (+52 more)

### Community 111 - "livekit"
Cohesion: 0.33
Nodes (6): command, image, ports, profiles, restart, livekit

### Community 112 - "Complete HRIS + Agentic HR Platform — Extension Plan"
Cohesion: 0.15
Nodes (13): 1. Strategic Architecture: One Core, Two Experiences, 3.1 Follow Existing `docs/ARCHITECTURE.md` Rules Strictly, 3. Backend Extension Architecture, 4. Database Schema Extensions (Migrations `0010`–`0013`), 5.1 Technology Choices (Minimal & Battle-Tested), 5.2 Unified App Shell Layout, 5.3 Frontend Folder Structure, 5.4 Role-Based Navigation Matrix (Driven by `GET /me -> permissions`) (+5 more)

### Community 113 - "sql_guard.py"
Cohesion: 0.21
Nodes (4): _force_limit(), GuardRejected, _table_name(), validate()

### Community 114 - "Headcount forecast"
Cohesion: 0.50
Nodes (3): Headcount forecast, Rules, Steps

### Community 115 - "report.py"
Cohesion: 0.19
Nodes (13): fmt_money(), fmt_pct(), _add_months(), collect(), _context(), generate(), _kpis(), _n() (+5 more)

### Community 116 - "PageParams"
Cohesion: 0.22
Nodes (7): 4.1 Backend, 4.2 Frontend, 4.3 How the agent and the HRIS fit together, 4. Architecture decisions, Page, page_params(), PageParams

### Community 117 - "Interview planning"
Cohesion: 0.25
Nodes (6): Question patterns by skill type, Book an interview, Interview planning, Never, Questions, Questions that must never be asked

### Community 118 - "admin/service.py"
Cohesion: 0.23
Nodes (9): _audit(), audit_log(), _check_role(), create_user(), _describe(), _guard_last(), _on_closed(), _propose_role() (+1 more)

### Community 119 - "ensure"
Cohesion: 0.12
Nodes (8): ensure(), ensure_now(), calendar(), my_balances(), my_requests(), balances(), my_requests(), team_calendar()

### Community 120 - "Skill gaps and training"
Cohesion: 0.29
Nodes (6): Assigning (HR only), Mandatory training, Never, Recommendations, Skill gaps, Skill gaps and training

### Community 121 - "test_hris_relations_console.py"
Cohesion: 0.22
Nodes (12): c(), case(), emp(), test_an_hr_managers_own_grievance_is_not_in_their_queue_and_they_cannot_open_it(), test_only_the_hr_manager_reassigns_and_the_new_officer_can_work_it(), test_reassignment_refuses_the_complainant_the_same_officer_and_resolved_cases(), test_the_analytics_page_default_query_runs(), test_the_case_file_is_for_its_officer_and_the_hr_manager_and_notes_are_encrypted() (+4 more)

### Community 123 - "run_config"
Cohesion: 0.33
Nodes (5): 2. Where we start (how text chat works today), 5. Identity and access (the security core), chat_ctx(), run_config(), test_off_by_default_and_no_trace_object()

### Community 124 - "audit"
Cohesion: 0.15
Nodes (10): 2. System architecture, 15. Reconciliation with `HRIS_EXTENSION_PLAN.md`, 2. Where we are today, Adopted as written, Changed, with the reason, Open items in both plans, What the extension plan adds that this plan lacked, What this plan adds that the extension plan does not cover (+2 more)

### Community 125 - "backtest"
Cohesion: 0.33
Nodes (3): _add_months(), backtest(), project()

### Community 126 - "AppShell.tsx"
Cohesion: 0.05
Nodes (74): 7. Phased Implementation Roadmap, 9. Immediate First Step (Phase H1 Kickoff Checklist), Notifications(), csvCell(), saveCsv(), AnalyticsPage, AnnouncementsPage, ApplicationPage (+66 more)

### Community 127 - "test_leave_year.py"
Cohesion: 0.21
Nodes (6): emp(), test_carry_forward_counts_a_year_in_which_the_person_never_opened_leave(), scenario(), test_next_year_opens_in_december_without_carry_forward_and_adds_it_once_the_year_is_over(), scenario(), write()

### Community 128 - "insights/router.py"
Cohesion: 0.26
Nodes (8): headcount(), policy_conflicts(), Backtest, Conflict, Conflicts, Forecast, MonthForecast, Statement

### Community 129 - "analytics/router.py"
Cohesion: 0.32
Nodes (8): make_monthly_report(), ColumnOut, MonthlyRequest, QueryOut, QueryRequest, ReportJobOut, ReportOut, ViewOut

### Community 130 - "json"
Cohesion: 0.07
Nodes (19): include_name(), run_migrations_online(), create_schema(), get_admin_engine(), book(), cleanup(), main(), build() (+11 more)

### Community 131 - "Appraisal summaries"
Cohesion: 0.50
Nodes (3): Appraisal summaries, Never, Who sees what

### Community 132 - "approvals/router.py"
Cohesion: 0.24
Nodes (8): approval_detail(), decide(), mine(), pending(), ApprovalView, DecideOut, DecideRequest, MyRequest

### Community 133 - "middleware.py"
Cohesion: 0.09
Nodes (10): 4. Memory & context engineering, 9. After the interview, _contains_sensitive_data(), PIIGuardMiddleware, _client(), mask(), tracer(), _enable() (+2 more)

### Community 135 - "feedback.py"
Cohesion: 0.13
Nodes (12): architecture, send_monthly_digest(), apply_effects(), run_monitor(), notify_many(), answer_360(), _audit(), _current() (+4 more)

### Community 136 - "threads/schemas.py"
Cohesion: 0.30
Nodes (10): ApproveDecision, ChatMessage, EditDecision, EditedAction, Message, RejectDecision, Resume, ThreadCreated (+2 more)

### Community 137 - "Architecture"
Cohesion: 0.11
Nodes (18): 7. PostgreSQL Data Model & Entity Relationships, 9.1 Observability, 9.2 Testing Strategy, 9.3 Deployment Topology, 9. Observability, Testing & Deployment, Core Tables & Key Fields, 8. Data model (schema `hr` unless noted), Add a background job (+10 more)

### Community 143 - "conflicts.py"
Cohesion: 0.29
Nodes (4): clauses(), find_conflicts(), Topic, value_in()

### Community 144 - "check"
Cohesion: 0.31
Nodes (6): 4. How the worker reaches the agent (two designs), check(), _limit(), _apply_limit(), _ip(), _limit()

### Community 145 - "test_hris_recruitment.py"
Cohesion: 0.24
Nodes (11): a_cv(), add(), code_of(), test_a_candidate_is_added_with_an_encrypted_cv_and_screened_from_it(), test_a_second_application_does_not_replace_the_first_ones_cv(), test_candidate_details_stay_out_of_the_url(), test_interview_feedback_only_after_it_happened_and_decisions_wait_for_approval(), test_the_candidate_page_and_cv_are_for_hr_and_the_hiring_manager_and_are_audited() (+3 more)

### Community 146 - "admin/router.py"
Cohesion: 0.22
Nodes (11): change_user(), create_user(), AuditPage, AuditRow, RetentionRule, RetentionView, UserChange, UserIn (+3 more)

### Community 147 - "get_current_date"
Cohesion: 0.07
Nodes (21): Anomaly flags, How each flag is made, Never, Present it, Steps, Be careful with these points, Compliance findings, Never (+13 more)

### Community 148 - "UsersPage.tsx"
Cohesion: 0.28
Nodes (8): createLogin(), CURRENT, NewLogin(), PRIVILEGED, ROLES, Row(), UsersPage(), LoginRow

### Community 149 - "test_hris_lifecycle_assets.py"
Cohesion: 0.27
Nodes (10): code_of(), files(), test_an_exit_cannot_complete_while_the_person_still_holds_assets(), test_asset_moves_from_stock_to_a_person_and_back(), test_bad_upload_headers_and_bad_phone_corrections_are_refused_cleanly(), test_document_is_encrypted_on_disk_and_only_the_person_and_hr_can_download_it(), test_only_pdf_jpeg_png_by_content_and_only_hr_uploads(), test_transfer_proposal_from_the_web_waits_for_the_hr_manager() (+2 more)

### Community 152 - "tax.py"
Cohesion: 0.10
Nodes (21): credit_year(), save_policy(), save_tax_profile(), save_tax_year(), fiscal_months(), fiscal_year(), percent_of(), annual() (+13 more)

### Community 153 - "notifications/router.py"
Cohesion: 0.50
Nodes (4): mark_read(), MarkRead, NotificationOut, ReadOut

### Community 156 - "7. FastAPI backend"
Cohesion: 0.40
Nodes (5): 7.1 Endpoints (`/api/v1`), 7.2 SSE event contract, 7.3 Lifespan, 7.4 Project structure, 7. FastAPI backend

### Community 158 - "Performance improvement plans"
Cohesion: 0.40
Nodes (4): Never, Performance improvement plans, Proposing a change (HR executive), Reading

### Community 159 - "6. What the voice assistant may do (tool policy)"
Cohesion: 0.09
Nodes (20): Workflow B: Leave Request with Asynchronous Manager Approval, Apply, Cancel, Check balances and status, Explaining validation results, Leave application, Never, Helpdesk and notices (+12 more)

### Community 160 - "Promotion proposals"
Cohesion: 0.29
Nodes (6): Eligibility (checked by the system, not by you), Never, Privacy, Promotion proposals, Steps, Who can propose

### Community 164 - "re"
Cohesion: 0.09
Nodes (16): _clean_name(), common_words(), score(), words(), engine(), _j(), record_result(), screen_application() (+8 more)

### Community 165 - "authorize"
Cohesion: 0.08
Nodes (30): authorize(), retention_preview(), list_users(), assets(), mine(), assign(), _audit(), list_assets() (+22 more)

### Community 168 - "Transfers"
Cohesion: 0.25
Nodes (7): After approval, Never, Steps, Track, Transfers, What does not change, What you need

### Community 169 - "io"
Cohesion: 0.17
Nodes (5): _html_to_pdf(), payslip_pdf(), _money(), render(), _rows()

### Community 170 - "CV screening review"
Cohesion: 0.29
Nodes (6): CV screening review, Flags, Limits to mention when it matters, Never, Presenting results, What the score means (rubric v1, advisory)

### Community 174 - "AuditEvent"
Cohesion: 0.05
Nodes (38): can(), _on_approved(), AuditEvent, _card(), create(), directory(), insert(), _iso() (+30 more)

### Community 180 - "Policy conflicts"
Cohesion: 0.33
Nodes (5): Caveats to state, Good answer shape, Never, Policy conflicts, Steps

### Community 181 - "get_my_attendance_summary"
Cohesion: 0.20
Nodes (6): Attendance help, Get the data, Never, Rules to explain (cite the policy through the knowledge specialist if asked for the source), Statuses, get_my_attendance_summary()

### Community 182 - "sse.py"
Cohesion: 0.47
Nodes (3): event(), stream_events(), text_of()

### Community 183 - "CLAUDE.md"
Cohesion: 0.40
Nodes (4): frontend, graphify, langchain docs, obsidian

### Community 184 - "Reading monitor findings"
Cohesion: 0.50
Nodes (3): Never, Presenting, Reading monitor findings

### Community 190 - "routers.py"
Cohesion: 0.21
Nodes (5): dashboard(), healthz(), readyz(), StatusOut, ready()

## Knowledge Gaps
- **336 isolated node(s):** `reference-langchain`, `name`, `private`, `version`, `type` (+331 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 1444 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **22 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `HRRequestContext` connect `HRRequestContext` to `development.py`, `NotFound`, `test_pay_policy.py`, `HR Agent: System Design & Build Plan`, `guarded`, `test_interviews.py`, `test_recruitment.py`, `Invalid`, `test_knowledge.py`, `get_engine`, `test_report_jobs.py`, `compensation.py`, `test_lifecycle_relations.py`, `recruitment/router.py`, `test_proactive.py`, `test_performance.py`, `interviews/service.py`, `grievances/router.py`, `payroll/service.py`, `employee_development/agent.py`, `today`, `performance/router.py`, `relations/router.py`, `settlement.py`, `current_ctx`, `test_payroll.py`, `test_hiring.py`, `guard_middleware`, `offers.py`, `employee_ops/agent.py`, `approvals/service.py`, `test_analytics.py`, `Enterprise HR Agent — System Architecture & Implementation Plan`, `asyncio`, `config.py`, `lifecycle/router.py`, `employee_lifecycle/agent.py`, `grievances/service.py`, `identity/router.py`, `supervisor.py`, `payroll/router.py`, `lifecycle/service.py`, `pydantic`, `search_hr_documents`, `workforce_intelligence/agent.py`, `ingest.py`, `list_pending_approvals`, `leave/service.py`, `employees/router.py`, `assets/router.py`, `core/__init__.py`, `announcements/router.py`, `threads/router.py`, `employee_relations/agent.py`, `monitoring/router.py`, `interviews/router.py`, `session`, `Complete HRIS + Agentic HR Platform — Extension Plan`, `report.py`, `admin/service.py`, `ensure`, `run_config`, `audit`, `insights/router.py`, `analytics/router.py`, `json`, `approvals/router.py`, `feedback.py`, `Architecture`, `conflicts.py`, `admin/router.py`, `get_current_date`, `tax.py`, `notifications/router.py`, `upload_document`, `6. What the voice assistant may do (tool policy)`, `voice/router.py`, `authorize`, `io`, `AuditEvent`, `get_my_attendance_summary`, `routers.py`?**
  _High betweenness centrality (0.343) - this node is a cross-community bridge._
- **Are the 553 inferred relationships involving `HRRequestContext` (e.g. with `11. Recommended Immediate Next Steps` and `5.1 Tool-to-Service Pattern (Zero Business Logic in Prompts)`) actually correct?**
  _`HRRequestContext` has 553 INFERRED edges - model-reasoned connections that need verification._
- **What connects `reference-langchain`, `name`, `private` to the rest of the system?**
  _336 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `development.py` be split into smaller, more focused modules?**
  _Cohesion score 0.10752688172043011 - nodes in this community are weakly interconnected._
- **Why does `HRIS web app (phase H1 of `docs/HRIS_PLAN.md`)` connect `errorText` to `NotFound`, `json`, `feedback.py`, `Architecture`, `get_engine`, `db.py`, `UsersPage.tsx`, `api.ts`, `mail.py`, `recruitment/router.py`, `retention/service.py`, `interviews/service.py`, `post`, `authorize`, `performance/router.py`, `AuditEvent`, `MyReviewPage.tsx`, `OrgChartPage.tsx`, `employee_ops/agent.py`, `lifecycle/router.py`, `Chat.tsx`, `PayrollPage.tsx`, `LibraryPage.tsx`, `session`, `PageParams`, `AppShell.tsx`?**
  _High betweenness centrality (0.215) - this node is a cross-community bridge._
- **Are the 5 inferred relationships involving `authorize()` (e.g. with `architecture` and `Rules`) actually correct?**
  _`authorize()` has 5 INFERRED edges - model-reasoned connections that need verification._
- **Should `NotFound` be split into smaller, more focused modules?**
  _Cohesion score 0.08350168350168351 - nodes in this community are weakly interconnected._