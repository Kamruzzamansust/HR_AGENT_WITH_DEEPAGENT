# Graph Report - HR_AGENT  (2026-12-04)

## Corpus Check
- 511 files · ~313,605 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 21 file(s) not represented in the graph (top: (none) 9, .j2 5, .ini 1)

## Summary
- 5627 nodes · 17491 edges · 242 communities (179 shown, 63 thin omitted)
- Extraction: 92% EXTRACTED · 8% INFERRED · 0% AMBIGUOUS · INFERRED: 1404 edges (avg confidence: 0.94)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `58e47fdd`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- context.py
- HRRequestContext
- test_pay_policy.py
- test_hiring.py
- talent/agent.py
- test_interviews.py
- test_knowledge.py
- test_recruitment.py
- NotFound
- now
- test_leave_approvals.py
- recruitment/router.py
- AGENTS.md
- .mcp.json
- hr-agent
- test_report_jobs.py
- Invalid
- HrTable
- minio
- HRIS plan: a traditional HRIS next to the HR agent
- test_lifecycle_relations.py
- api.ts
- test_history.py
- scripted
- test_proactive.py
- get_engine
- test_performance.py
- can
- test_leave_credits.py
- grievances/router.py
- pytest
- calculate
- Making the HR assistant voice-capable: full plan
- guarded
- post
- sql
- charts.py
- get
- performance/router.py
- test_statutory.py
- relations/router.py
- errorText
- deps.py
- test_payroll.py
- controller.py
- policy.py
- core/__init__.py
- voice/worker.py
- Chat.tsx
- test_interview_flow.py
- offers.py
- employee_ops/agent.py
- session
- sqlalchemy_orm
- interviews/service.py
- test_skills.py
- test_analytics.py
- typing
- Job description writing
- InterviewJoin.tsx
- leave/router.py
- compilerOptions
- interview/selftest.py
- json
- lifecycle/router.py
- Development.tsx
- guard_middleware
- get
- hr_agent/models.py
- identity/router.py
- relations/service.py
- approve
- payroll/router.py
- package.json
- ApplicationPage.tsx
- pydantic
- observability.py
- subagents/__init__.py
- server.py
- 3. Scope: modules and capabilities
- execute_readonly_sql
- services
- beat
- worker
- Finding
- ingest.py
- KPI definitions
- AI interview agent: production plan
- x-hr-agent
- Settings
- interview/worker.py
- redis
- healthcheck
- .clock
- employees/router.py
- assets/router.py
- sqlalchemy
- announcements/router.py
- threads/router.py
- employee_relations/agent.py
- isoDay
- test_seed.py
- 3.2 Complete New & Expanded REST API Surface (`/api/v1`)
- test_hris_desk.py
- monitoring/router.py
- interviews/router.py
- MasterDataPage.tsx
- workforce_intelligence/agent.py
- check
- livekit
- Complete HRIS + Agentic HR Platform — Extension Plan
- sql_guard.py
- Headcount forecast
- validate
- oidc.ts
- Interview planning
- payroll/rules.py
- current
- notify
- safe_say
- test_hris_admin.py
- test_hris_recruitment.py
- recruitment/models.py
- MyReviewPage.tsx
- AppShell.tsx
- embedder.py
- insights/router.py
- analytics/router.py
- build
- test_hris_lifecycle_assets.py
- current_ctx
- test_observability.py
- AgentTrace
- main.py
- pathlib
- Architecture
- audit
- post_message
- _guard_last
- HR Agent: System Design & Build Plan
- attendance/router.py
- AnalyticsPage.tsx
- admin/router.py
- get_current_date
- PageParams
- list_my_notifications
- trace.py
- test_hris_shell.py
- my_projection
- GrievancesPage.tsx
- forecast.py
- login
- get_my_attendance_summary
- get_report_status
- list_pending_approvals
- feedback/router.py
- MonitoringPage.tsx
- upload_document
- Transfers
- Base
- sentiment.py
- assets/service.py
- PayPolicy.tsx
- grievances/service.py
- get_feedback_summary
- slip.py
- ColleagueFeedbackPage.tsx
- OrgChartPage.tsx
- Skill gaps and training
- 0002_knowledge_base.py
- configure
- 0023_timestamps_with_time_zone.py
- CV screening review
- _context
- test_api.py
- lifecycle/models.py
- 3. Multi-agent design
- Enterprise HR Agent — System Architecture & Implementation Plan
- Policy conflicts
- CLAUDE.md
- _on_approved
- 3. Multi-Agent Architecture (LangChain Deep Agents)
- 5. Data-heavy components
- 0031_s1_assignments.py
- attendance/models.py
- svc.sh
- system/router.py
- grievances/models.py
- applications
- identity/service.py
- Appraisal summaries
- assets/models.py
- 0003_recruitment_screening.py
- 0005_lifecycle_relations_notifications.py
- 0006_payroll_lifecycle_and_performance.py
- 0015_cv_per_application.py
- 0016_review_cycles_forms_and_goals.py
- 0018_appraisal_comment_length.py
- 0019_policy_acknowledgements.py
- 0020_grievance_case_notes.py
- 0027_goals_feedback_training.py
- 0030_s2_payments_wppf.py
- annual_prorata
- Entry
- _describe
- _service_months

## God Nodes (most connected - your core abstractions)
1. `HRRequestContext` - 729 edges
2. `session()` - 264 edges
3. `Invalid` - 207 edges
4. `authorize()` - 207 edges
5. `errorText()` - 185 edges
6. `Conflict` - 174 edges
7. `NotFound` - 161 edges
8. `json()` - 137 edges
9. `humanize()` - 123 edges
10. `AuditEvent` - 123 edges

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

## Communities (242 total, 63 thin omitted)

### Community 0 - "context.py"
Cohesion: 0.05
Nodes (12): _iso(), _names(), clauses(), Topic, value_in(), reconcile(), record(), Rule (+4 more)

### Community 1 - "HRRequestContext"
Cohesion: 0.03
Nodes (93): HRRequestContext, delete(), get(), _path(), put(), retention_preview(), allowed_views(), describe() (+85 more)

### Community 2 - "test_pay_policy.py"
Cohesion: 0.18
Nodes (29): approve(), c(), call(), closed_leaver(), ctx_of(), hdr(), q(), record() (+21 more)

### Community 3 - "test_hiring.py"
Cohesion: 0.18
Nodes (25): an_interview_application(), apply_body(), approved_offer(), booked_interview(), c(), call(), code_of(), ctx_of() (+17 more)

### Community 4 - "talent/agent.py"
Cohesion: 0.08
Nodes (19): Candidate decisions, Draft an email, Never, Propose a decision, Role limits, Run a screening batch, 9. After the interview, spec() (+11 more)

### Community 5 - "test_interviews.py"
Cohesion: 0.17
Nodes (26): at(), bangla_on(), call(), code_of(), ctx_of(), invite(), q(), queued() (+18 more)

### Community 6 - "test_knowledge.py"
Cohesion: 0.08
Nodes (28): cv_sections(), cvs(), employee_docs(), main(), pdf(), policies(), render_cv_docx(), render_cv_pdf() (+20 more)

### Community 7 - "test_recruitment.py"
Cohesion: 0.10
Nodes (48): Controls and evidence, Known limits (reviewers must read), Recruitment screening: bias and fairness checklist (rubric v1), Sign-off, What the screening does, _app(), c(), call() (+40 more)

### Community 8 - "NotFound"
Cohesion: 0.07
Nodes (28): NotFound, add_holiday(), add_skill(), add_working_days(), _audit(), remove_holiday(), save_department(), save_designation() (+20 more)

### Community 9 - "now"
Cohesion: 0.06
Nodes (36): architecture, now(), main(), book(), _audience(), _describe(), _on_approved(), _on_closed() (+28 more)

### Community 10 - "test_leave_approvals.py"
Cohesion: 0.11
Nodes (48): att_restore(), balance(), c(), call(), check(), ctx_of(), delegate_ops(), hdr() (+40 more)

### Community 11 - "recruitment/router.py"
Cohesion: 0.06
Nodes (47): read_capped(), apply(), confirm(), offer_info(), offer_respond(), vacancies(), add_candidate(), ai_interview() (+39 more)

### Community 15 - "test_report_jobs.py"
Cohesion: 0.11
Nodes (34): call(), ctx_of(), hdr(), job_row(), q(), queued(), sandbox(), test_a_job_that_lost_its_worker_reads_as_failed() (+26 more)

### Community 17 - "Invalid"
Cohesion: 0.04
Nodes (93): Rules, today(), Conflict, Invalid, NotAllowed, authorize(), _audit(), audit_log() (+85 more)

### Community 18 - "HrTable"
Cohesion: 0.10
Nodes (17): HrTable, FinalSettlement, PaymentDetail, PaymentFile, PayPolicy, PayrollAdjustment, PayrollRecord, PayrollRun (+9 more)

### Community 19 - "minio"
Cohesion: 0.22
Nodes (9): MINIO_ROOT_PASSWORD, MINIO_ROOT_USER, command, environment, image, ports, restart, volumes (+1 more)

### Community 20 - "HRIS plan: a traditional HRIS next to the HR agent"
Cohesion: 0.12
Nodes (15): 10. Delivery roadmap, 11. Decisions needed from you, 12. Risks, 13. Definition of done for a module, 14. First steps, 1. Goal, 6. Roles and permissions, 7. Security, resilience and operations (+7 more)

### Community 21 - "test_lifecycle_relations.py"
Cohesion: 0.16
Nodes (47): call(), ctx_in(), ctx_of(), decide(), _default_type(), finish_all_tasks(), hdr(), make_employee() (+39 more)

### Community 22 - "api.ts"
Cohesion: 0.02
Nodes (221): ackStatus(), activePips(), adjustments(), analyticsViews(), announcementDrafts(), announcements(), appraisals(), auditLog() (+213 more)

### Community 23 - "test_history.py"
Cohesion: 0.10
Nodes (8): DomainError, ImportRejected, _parse_dt(), _row_values(), _budget(), _describe(), _on_approved(), _on_closed()

### Community 24 - "scripted"
Cohesion: 0.06
Nodes (52): create_app(), scripted(), tool_call(), test_me_and_sysadmin_cannot_chat(), test_requires_token(), test_thread_ownership_is_enforced(), chat(), me() (+44 more)

### Community 25 - "test_proactive.py"
Cohesion: 0.07
Nodes (59): c(), call(), codes(), ctx_of(), _expire(), hdr(), keys(), q() (+51 more)

### Community 26 - "get_engine"
Cohesion: 0.10
Nodes (14): get_engine(), _cutoff(), preview(), _report_files_due(), run(), retention_task(), visible(), clean_test_tickets() (+6 more)

### Community 27 - "test_performance.py"
Cohesion: 0.13
Nodes (44): Forbidden, ask(), call(), code_of(), ctx_of(), decide(), hdr(), make_candidate() (+36 more)

### Community 28 - "can"
Cohesion: 0.06
Nodes (27): can(), announcements(), drafts(), list_drafts(), list_published(), apply_due(), as_of(), org_as_of() (+19 more)

### Community 29 - "test_leave_credits.py"
Cohesion: 0.09
Nodes (35): After, Do not open a ticket for, HR tickets, Open a ticket when, Writing it, call(), ctx_of(), eid() (+27 more)

### Community 30 - "grievances/router.py"
Cohesion: 0.22
Nodes (15): acknowledge(), add_note(), reassign(), register(), status(), CaseFile, CaseOut, CaseStep (+7 more)

### Community 31 - "pytest"
Cohesion: 0.08
Nodes (16): _no_real_email(), _no_real_tracing(), test_the_api_refuses_to_start_with_a_bad_key(), c(), code_of(), next_open_month_start(), target(), test_a_revision_cannot_reach_into_a_validated_payroll_month() (+8 more)

### Community 32 - "calculate"
Cohesion: 0.12
Nodes (21): Payroll and performance (Phase 6), net_pay(), _audit(), _bounds(), calculate(), compare(), _describe_run(), estimate_settlement() (+13 more)

### Community 33 - "Making the HR assistant voice-capable: full plan"
Cohesion: 0.10
Nodes (18): 3. How it fits what already exists, 0.1 Scope change (2026-11-29, after the first browser test), 0. Spike results (2026-11-29, fake data only), 10. Tests and evaluation, 11. Phases, 12. Risks, 13. Decisions needed from you, 14. Not verified (+10 more)

### Community 34 - "guarded"
Cohesion: 0.11
Nodes (22): Steps, Never, Performance improvement plans, Proposing a change (HR executive), Reading, spec(), tools_for(), guarded() (+14 more)

### Community 35 - "post"
Cohesion: 0.04
Nodes (64): acknowledgeGrievance(), acknowledgePolicy(), addCandidate(), assets(), assignAsset(), base64(), calculateBonus(), cancelLeave() (+56 more)

### Community 36 - "sql"
Cohesion: 0.10
Nodes (31): sql(), as_employee(), as_role(), c(), cycle(), drop_cycle(), emp(), sandbox() (+23 more)

### Community 37 - "charts.py"
Cohesion: 0.18
Nodes (11): _c(), _clip(), columns(), _css(), _finish(), fmt_int(), hbar(), line() (+3 more)

### Community 38 - "get"
Cohesion: 0.04
Nodes (46): budget_report(), catalogue(), given(), my_360_requests(), manager_goals(), team_reviews(), active_pips(), budget_report() (+38 more)

### Community 39 - "performance/router.py"
Cohesion: 0.06
Nodes (63): add_goal(), answer_360(), assign(), calibrate(), change_goal(), close_cycle(), create_cycle(), give_feedback() (+55 more)

### Community 40 - "test_statutory.py"
Cohesion: 0.21
Nodes (19): approve(), c(), call(), code_of(), ctx_of(), hdr(), paid_staff(), q() (+11 more)

### Community 41 - "relations/router.py"
Cohesion: 0.23
Nodes (14): comment(), create(), update(), Comment, Commented, CommentIn, QueueRow, TeamMember (+6 more)

### Community 42 - "errorText"
Cohesion: 0.05
Nodes (104): HRIS web app (phase H1 of `docs/HRIS_PLAN.md`), decide(), downloadProtected(), proposeAdjustment(), proposeRevision(), proposeSettlement(), salary(), saveTaxProfile() (+96 more)

### Community 43 - "deps.py"
Cohesion: 0.12
Nodes (7): rate_limited(), Card, mark_read(), MarkRead, NotificationOut, ReadOut, VoiceToken

### Community 44 - "test_payroll.py"
Cohesion: 0.06
Nodes (53): build_for_role(), test_the_assistant_tool_is_a_confirm_action_and_hidden_from_voice(), ask(), call(), ctx_of(), employee_in_run(), hdr(), prepared() (+45 more)

### Community 46 - "controller.py"
Cohesion: 0.19
Nodes (4): End, Flow, intro(), Say

### Community 47 - "policy.py"
Cohesion: 0.07
Nodes (19): counted(), FestivalBonus, FileColumn, Gratuity, GratuityTier, JournalAccounts, LeaveEncashment, Overtime (+11 more)

### Community 48 - "core/__init__.py"
Cohesion: 0.04
Nodes (21): run(), View, _enqueue(), _add_months(), collect(), _q(), variant_of(), _jsonable() (+13 more)

### Community 49 - "voice/worker.py"
Cohesion: 0.14
Nodes (9): 4. How the worker reaches the agent (two designs), build_agent(), build_backend(), tools_for(), identity_by_user_id(), build_voice_graph(), voice_style(), context_for() (+1 more)

### Community 50 - "Chat.tsx"
Cohesion: 0.10
Nodes (24): createThread(), myTaxCertificatePath(), openProtected(), payslipPdfPath(), resume(), sendMessage(), stream(), threadState() (+16 more)

### Community 51 - "test_interview_flow.py"
Cohesion: 0.09
Nodes (21): flow(), _Model, says(), test_a_dead_model_asks_for_a_repeat_a_few_times_and_then_stops_asking(), test_a_safe_lead_in_is_spoken_before_the_next_question(), test_an_unsafe_reply_is_not_spoken(), test_decide_returns_none_when_the_model_is_too_slow(), test_decide_sends_the_history_and_returns_the_decision() (+13 more)

### Community 52 - "offers.py"
Cohesion: 0.08
Nodes (23): add_months(), _by_code(), create_on_approval(), describe_terms(), for_application(), info(), link_for(), _mac() (+15 more)

### Community 53 - "employee_ops/agent.py"
Cohesion: 0.07
Nodes (30): Workflow B: Leave Request with Asynchronous Manager Approval, 3.5 Tools per subagent (thin adapters → services), Apply, Cancel, Check balances and status, Compensatory days, Explaining validation results, Leave application (+22 more)

### Community 54 - "session"
Cohesion: 0.04
Nodes (50): 16. Build log: deviations from this plan (as built), session(), list_users(), _finish(), recent(), run(), start(), status() (+42 more)

### Community 55 - "sqlalchemy_orm"
Cohesion: 0.09
Nodes (11): fk(), ReportJob, Announcement, Feedback, FeedbackReceipt, AiInterview, AiInterviewTurn, MonitorFinding (+3 more)

### Community 56 - "interviews/service.py"
Cohesion: 0.05
Nodes (35): local(), Unavailable, configured(), send(), decide(), add_turn(), build_questions(), _by_code() (+27 more)

### Community 57 - "test_skills.py"
Cohesion: 0.10
Nodes (14): ScriptedModel, Recording, tool_output(), parse(), Recording, run_delegation(), skill_files(), system_text() (+6 more)

### Community 58 - "test_analytics.py"
Cohesion: 0.10
Nodes (28): c(), call(), _clock(), ctx_of(), hdr(), q(), stream(), test_a_slow_query_is_cancelled_by_the_timeout() (+20 more)

### Community 59 - "typing"
Cohesion: 0.06
Nodes (13): upgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade() (+5 more)

### Community 60 - "Job description writing"
Cohesion: 0.29
Nodes (5): Job description layout, Content rules, Job description writing, Never, Steps

### Community 61 - "InterviewJoin.tsx"
Cohesion: 0.07
Nodes (42): ApiError, careersApply(), careersConfirm(), careersVacancies(), interviewInfo(), interviewJoin(), offerInfo(), offerRespond() (+34 more)

### Community 62 - "leave/router.py"
Cohesion: 0.16
Nodes (19): cancel(), check(), claim_comp_day(), credit_leave(), set_comp_rules(), submit(), Away, Balance (+11 more)

### Community 63 - "compilerOptions"
Cohesion: 0.12
Nodes (15): compilerOptions, isolatedModules, jsx, lib, module, moduleResolution, noEmit, noFallthroughCasesInSwitch (+7 more)

### Community 64 - "interview/selftest.py"
Cohesion: 0.10
Nodes (11): main(), converse(), agent_quiet(), _sub(), is_speech(), run(), _on_track(), quiet_for() (+3 more)

### Community 65 - "json"
Cohesion: 0.05
Nodes (18): include_name(), run_migrations_online(), downgrade(), upgrade(), upgrade(), create_schema(), get_admin_engine(), _admin_dsn() (+10 more)

### Community 66 - "lifecycle/router.py"
Cohesion: 0.15
Nodes (22): complete_task(), propose_offboarding(), propose_transfer(), request_termination(), review_termination(), start_onboarding(), withdraw_termination(), CompleteOut (+14 more)

### Community 67 - "Development.tsx"
Cohesion: 0.12
Nodes (26): appraisalSummary(), assignTraining(), certificatePath(), completeTraining(), mandatoryTraining(), pips(), proposePip(), proposePromotion() (+18 more)

### Community 68 - "guard_middleware"
Cohesion: 0.07
Nodes (23): 4. Memory & context engineering, Before you start, Never, Onboarding, Report progress, Start it, The checklist (tasks and owners), When it completes (+15 more)

### Community 69 - "get"
Cohesion: 0.05
Nodes (42): 5. Data model additions (outline), import_csv(), listing(), _audit(), download(), discrepancies(), download_payment_file(), export() (+34 more)

### Community 70 - "hr_agent/models.py"
Cohesion: 0.11
Nodes (16): LeaveBalance, LeaveCredit, LeavePolicy, LeaveRequest, ContinuousFeedback, DesignationSkill, EmployeeSkill, Goal (+8 more)

### Community 71 - "identity/router.py"
Cohesion: 0.10
Nodes (18): discovery(), exchange_code(), issue_token(), _issuer(), _jwks_client(), _signing_key(), TokenError, verify() (+10 more)

### Community 72 - "relations/service.py"
Cohesion: 0.11
Nodes (14): mine(), queue(), team(), ticket(), _audit(), comment(), create_ticket(), _due() (+6 more)

### Community 73 - "approve"
Cohesion: 0.11
Nodes (13): approve(), _month(), team(), _fmt(), mine(), scope(), shifts_on(), week() (+5 more)

### Community 74 - "payroll/router.py"
Cohesion: 0.06
Nodes (69): calculate_bonus(), change_payment_details(), hand_off(), prepare(), propose_adjustment(), propose_pf_return(), propose_revision(), propose_settlement() (+61 more)

### Community 75 - "package.json"
Cohesion: 0.06
Nodes (31): dependencies, livekit-client, react, react-dom, react-markdown, react-router-dom, remark-gfm, @tanstack/react-query (+23 more)

### Community 76 - "ApplicationPage.tsx"
Cohesion: 0.13
Nodes (21): application(), candidate(), cvPath(), hire(), inviteAiInterview(), offer(), proposeDecision(), scheduleInterview() (+13 more)

### Community 77 - "pydantic"
Cohesion: 0.21
Nodes (9): require_ack(), upload(), AckRequirement, AckStatus, IndexState, Letter, Pending, PolicyRow (+1 more)

### Community 78 - "observability.py"
Cohesion: 0.16
Nodes (8): 2. Where we start (how text chat works today), 5. Identity and access (the security core), chat_ctx(), _client(), mask(), run_config(), tracer(), test_off_by_default_and_no_trace_object()

### Community 79 - "subagents/__init__.py"
Cohesion: 0.07
Nodes (15): HR letters, Never, Other letters, Steps, What you can produce, Do not, Example, Method (+7 more)

### Community 80 - "server.py"
Cohesion: 0.06
Nodes (22): check_key(), health(), lifespan(), load(), ready(), transcribe(), transcriptions(), _is_white() (+14 more)

### Community 81 - "3. Scope: modules and capabilities"
Cohesion: 0.18
Nodes (11): 3.10 Portals (how people see it), 3.1 Core HR (employee master and organisation), 3.2 Recruitment and onboarding (applicant tracking), 3.3 Time, attendance and leave, 3.4 Payroll and compensation, 3.5 Performance, goals and development, 3.6 Benefits, claims, loans and assets, 3.7 Employee relations and compliance (+3 more)

### Community 82 - "execute_readonly_sql"
Cohesion: 0.16
Nodes (9): Choosing the view, Examples (these run as written), Reading the result, Rules the guard enforces, SQL on the analytics views, When a query is refused or fails, execute_readonly_sql(), list_analytics_views() (+1 more)

### Community 83 - "services"
Cohesion: 0.22
Nodes (8): image, ports, restart, services, redis, volumes, fastembed, miniodata

### Community 84 - "beat"
Cohesion: 0.22
Nodes (9): build, command, env_file, image, network_mode, restart, user, volumes (+1 more)

### Community 85 - "worker"
Cohesion: 0.22
Nodes (9): worker, build, command, env_file, image, network_mode, restart, user (+1 more)

### Community 86 - "Finding"
Cohesion: 0.07
Nodes (37): Never, Presenting, Reading monitor findings, Steps, What each check means, baseline(), duplicate_bank_account(), late_pattern() (+29 more)

### Community 87 - "ingest.py"
Cohesion: 0.16
Nodes (8): embed_passages(), chunk(), ingest(), read_lines(), index_document(), PolicyAck, RagChunk, RagDocument

### Community 88 - "KPI definitions"
Cohesion: 0.50
Nodes (3): Comparing numbers, KPI definitions, Never

### Community 89 - "AI interview agent: production plan"
Cohesion: 0.11
Nodes (18): 0. What is built (2026-11-30), 10. Data model (new tables, schema `hr`, one Alembic migration), 11. Security and privacy, 12. Capacity and performance, 13. Testing, 14. Observability and operations, 15. Phased plan, 16. Decisions needed (+10 more)

### Community 90 - "x-hr-agent"
Cohesion: 0.25
Nodes (8): x-hr-agent, build, env_file, image, network_mode, restart, user, volumes

### Community 92 - "interview/worker.py"
Cohesion: 0.13
Nodes (9): entrypoint(), left_for_good(), on_left(), load_for_agent(), build_interview_stt(), build_interview_tts(), build_session(), build_stt() (+1 more)

### Community 93 - "redis"
Cohesion: 0.29
Nodes (7): depends_on, redis, worker, condition, condition, depends_on, depends_on

### Community 94 - "healthcheck"
Cohesion: 0.43
Nodes (7): interval, retries, start_period, test, timeout, healthcheck, healthcheck

### Community 96 - "employees/router.py"
Cohesion: 0.11
Nodes (30): add_department(), add_designation(), add_holiday(), add_shift(), add_skill(), create(), edit(), edit_department() (+22 more)

### Community 97 - "assets/router.py"
Cohesion: 0.31
Nodes (9): assign(), register(), retire(), take_back(), AssetIn, AssetOut, AssignIn, Moved (+1 more)

### Community 98 - "sqlalchemy"
Cohesion: 0.10
Nodes (13): downgrade(), upgrade(), Expired, Handler, register(), _owners_of(), approved_for(), _approver() (+5 more)

### Community 99 - "announcements/router.py"
Cohesion: 0.32
Nodes (6): draft(), publish(), AnnouncementIn, AnnouncementOut, Drafted, DraftRow

### Community 100 - "threads/router.py"
Cohesion: 0.23
Nodes (11): create_thread(), ApproveDecision, ChatMessage, EditDecision, EditedAction, Message, RejectDecision, Resume (+3 more)

### Community 101 - "employee_relations/agent.py"
Cohesion: 0.06
Nodes (23): Announcements, Drafting (HR executives), Never, Reading, The HR manager, For HR officers, Grievance intake, If someone is in danger or being harmed now (+15 more)

### Community 102 - "isoDay"
Cohesion: 0.12
Nodes (26): approveOvertime(), attendanceMonth(), claimCompDay(), myRoster(), overtimeMonth(), rosterWeek(), saveRoster(), teamCalendar() (+18 more)

### Community 103 - "test_seed.py"
Cohesion: 0.26
Nodes (11): one(), q(), test_all_roles_have_a_user(), test_headcount(), test_leave_balances_sane(), test_no_attendance_after_exit_or_before_join(), test_org_tree_is_valid(), test_payroll_arithmetic_and_planted_errors() (+3 more)

### Community 104 - "3.2 Complete New & Expanded REST API Surface (`/api/v1`)"
Cohesion: 0.17
Nodes (12): 3.2 Complete New & Expanded REST API Surface (`/api/v1`), A. Identity, Admin & Governance, B. Core HR, Directory & Org Structure (`modules/employees/router.py`), C. Leave Management (`modules/leave/router.py`), D. Attendance & Shifts (`modules/attendance/router.py`), E. Approvals (`modules/approvals/router.py` — extensions), F. Recruitment / Full ATS (`modules/recruitment/router.py` — extensions), G. Payroll & Compensation (`modules/payroll/router.py` — extensions) (+4 more)

### Community 105 - "test_hris_desk.py"
Cohesion: 0.16
Nodes (17): a_policy(), c(), emp(), test_a_policy_can_ask_readers_to_confirm_and_hr_sees_who_has_not(), test_a_ticket_thread_with_internal_notes_sla_and_reopening(), test_an_uploaded_version_is_indexed_then_replaces_the_old_one(), fake_enqueue(), test_announcement_drafts_wait_for_the_hr_manager() (+9 more)

### Community 106 - "monitoring/router.py"
Cohesion: 0.33
Nodes (7): acknowledge(), run(), Acknowledge, Acknowledged, Finding, MonitorRow, RunResult

### Community 107 - "interviews/router.py"
Cohesion: 0.36
Nodes (8): info(), join(), CodeIn, InfoOut, JoinIn, JoinOut, TranscriptOut, TurnOut

### Community 108 - "MasterDataPage.tsx"
Cohesion: 0.21
Nodes (17): addHoliday(), addSkill(), save(), saveDepartment(), saveDesignation(), saveShift(), Departments(), Dept (+9 more)

### Community 109 - "workforce_intelligence/agent.py"
Cohesion: 0.24
Nodes (3): spec(), tools_for(), forecast_headcount()

### Community 110 - "check"
Cohesion: 0.36
Nodes (5): check(), _limit(), _apply_limit(), _ip(), _limit()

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

### Community 115 - "validate"
Cohesion: 0.08
Nodes (27): is_work_day(), allocate(), available_for(), _comp_state(), _day_off(), _describe(), _lock(), mine() (+19 more)

### Community 116 - "oidc.ts"
Cohesion: 0.17
Nodes (17): authConfig, devLogin(), getToken(), me(), oidcSignIn(), request(), setToken(), signOut() (+9 more)

### Community 117 - "Interview planning"
Cohesion: 0.25
Nodes (6): Question patterns by skill type, Book an interview, Interview planning, Never, Questions, Questions that must never be asked

### Community 118 - "payroll/rules.py"
Cohesion: 0.14
Nodes (11): _check(), _describe(), _latest(), _locked_until(), _on_approved(), _on_closed(), _pay(), absence_deduction() (+3 more)

### Community 119 - "current"
Cohesion: 0.06
Nodes (28): ensure(), ensure_now(), _on_approved(), balances(), check(), bonus_lines(), calculate(), note_for() (+20 more)

### Community 120 - "notify"
Cohesion: 0.06
Nodes (29): blind_index(), check_key(), decrypt(), encrypt(), encrypt_existing(), fernet(), _keys(), mask() (+21 more)

### Community 121 - "safe_say"
Cohesion: 0.14
Nodes (10): 1. What runs where, 2. Findings that shaped the design, 3. API contract (worker → GPU), 4. Configuration, 5. Operating it, 6. Verification, Bilingual AI interview (English / বাংলা), Decision (+2 more)

### Community 122 - "test_hris_admin.py"
Cohesion: 0.22
Nodes (11): c(), restore(), test_a_new_login_with_a_privileged_role_starts_as_employee(), test_a_switched_off_login_is_refused_and_nobody_changes_their_own(), test_an_upload_stuck_while_indexing_is_marked_failed(), test_lowering_a_role_is_immediate_and_raising_one_waits_for_the_hr_manager(), test_my_recent_report_jobs(), test_the_audit_log_is_for_the_hr_manager_and_the_sysadmin_and_reading_it_is_logged() (+3 more)

### Community 123 - "test_hris_recruitment.py"
Cohesion: 0.23
Nodes (12): a_cv(), add(), c(), code_of(), test_a_candidate_is_added_with_an_encrypted_cv_and_screened_from_it(), test_a_second_application_does_not_replace_the_first_ones_cv(), test_candidate_details_stay_out_of_the_url(), test_interview_feedback_only_after_it_happened_and_decisions_wait_for_approval() (+4 more)

### Community 124 - "recruitment/models.py"
Cohesion: 0.14
Nodes (8): Application, Candidate, CandidateMessage, CareerApplication, Interview, JobVacancy, Offer, ScreeningBatch

### Community 125 - "MyReviewPage.tsx"
Cohesion: 0.08
Nodes (34): calibrate(), cycleDetail(), cycleStep(), deleteCycle(), goalCheckin(), goalCheckins(), managerGoals(), myReview() (+26 more)

### Community 126 - "AppShell.tsx"
Cohesion: 0.05
Nodes (72): 7. Phased Implementation Roadmap, 9. Immediate First Step (Phase H1 Kickoff Checklist), commentTicket(), markAllRead(), notices(), ticket(), updateTicket(), Notifications() (+64 more)

### Community 127 - "embedder.py"
Cohesion: 0.25
Nodes (4): aembed_query(), embed_query(), _model(), search()

### Community 128 - "insights/router.py"
Cohesion: 0.26
Nodes (8): headcount(), policy_conflicts(), Backtest, Conflict, Conflicts, Forecast, MonthForecast, Statement

### Community 129 - "analytics/router.py"
Cohesion: 0.24
Nodes (10): make_monthly_report(), query(), start_monthly_report_job(), ColumnOut, MonthlyRequest, QueryOut, QueryRequest, ReportJobOut (+2 more)

### Community 130 - "build"
Cohesion: 0.14
Nodes (12): backfill(), build(), add_req(), end_for_days(), is_work(), new_emp(), pend(), work_days() (+4 more)

### Community 131 - "test_hris_lifecycle_assets.py"
Cohesion: 0.26
Nodes (11): c(), code_of(), files(), test_an_exit_cannot_complete_while_the_person_still_holds_assets(), test_asset_moves_from_stock_to_a_person_and_back(), test_bad_upload_headers_and_bad_phone_corrections_are_refused_cleanly(), test_document_is_encrypted_on_disk_and_only_the_person_and_hr_can_download_it(), test_only_pdf_jpeg_png_by_content_and_only_hr_uploads() (+3 more)

### Community 132 - "current_ctx"
Cohesion: 0.22
Nodes (7): current_ctx(), decide(), ApprovalView, DecideOut, DecideRequest, MyRequest, identity_by_email()

### Community 133 - "test_observability.py"
Cohesion: 0.20
Nodes (3): _enable(), test_run_config_uses_masking_client_and_no_duplicate_tracer(), trace_off()

### Community 135 - "main.py"
Cohesion: 0.05
Nodes (17): build_registry(), register_handlers(), lifespan(), c(), id_token(), idp(), token_endpoint(), c() (+9 more)

### Community 136 - "pathlib"
Cohesion: 0.07
Nodes (18): _clean_name(), check_cv(), stored_cv_key(), engine(), _j(), record_result(), screen_application(), _evidence_text() (+10 more)

### Community 137 - "Architecture"
Cohesion: 0.12
Nodes (15): 9.1 Observability, 9.2 Testing Strategy, 9.3 Deployment Topology, 9. Observability, Testing & Deployment, Add a background job, Add a new domain (example: payroll), Add a new specialist agent, Analytics and reports (`modules/analytics`) (+7 more)

### Community 138 - "audit"
Cohesion: 0.15
Nodes (10): 2. System architecture, 15. Reconciliation with `HRIS_EXTENSION_PLAN.md`, 2. Where we are today, Adopted as written, Changed, with the reason, Open items in both plans, What the extension plan adds that this plan lacked, What this plan adds that the extension plan does not cover (+2 more)

### Community 139 - "post_message"
Cohesion: 0.26
Nodes (9): agent_for(), list_threads(), post_message(), resume(), _sse(), thread_state(), get_owned(), list_for() (+1 more)

### Community 140 - "_guard_last"
Cohesion: 0.40
Nodes (3): _describe(), _guard_last(), _on_closed()

### Community 143 - "HR Agent: System Design & Build Plan"
Cohesion: 0.12
Nodes (17): 10. Reliability & cost, 11. Testing & evaluation, 12. Delivery roadmap, 13. Decisions needed before Phase 1, 14. Phase 0 checklist, 15. Changes vs `_antigravity_plan.md`, 1. Core principles, 6.1 RBAC matrix (spec §8) (+9 more)

### Community 144 - "attendance/router.py"
Cohesion: 0.15
Nodes (17): approve_overtime(), import_attendance(), OvertimeApproveIn, RosterIn, save_roster(), ImportOut, MonthSummary, MyRoster (+9 more)

### Community 145 - "AnalyticsPage.tsx"
Cohesion: 0.22
Nodes (11): analyticsQuery(), reportJob(), startMonthlyReport(), csvCell(), saveCsv(), AnalyticsPage(), Monthly(), Query() (+3 more)

### Community 146 - "admin/router.py"
Cohesion: 0.22
Nodes (11): change_user(), create_user(), AuditPage, AuditRow, RetentionRule, RetentionView, UserChange, UserIn (+3 more)

### Community 147 - "get_current_date"
Cohesion: 0.06
Nodes (29): Anomaly flags, How each flag is made, Never, Present it, Steps, Be careful with these points, Compliance findings, Never (+21 more)

### Community 148 - "PageParams"
Cohesion: 0.22
Nodes (7): 4.1 Backend, 4.2 Frontend, 4.3 How the agent and the HRIS fit together, 4. Architecture decisions, Page, page_params(), PageParams

### Community 149 - "list_my_notifications"
Cohesion: 0.20
Nodes (6): Helpdesk and notices, Holidays, Never, Notifications, Tickets, list_my_notifications()

### Community 150 - "trace.py"
Cohesion: 0.24
Nodes (4): _short(), event(), stream_events(), text_of()

### Community 151 - "test_hris_shell.py"
Cohesion: 0.18
Nodes (7): client(), keys(), test_dashboard_shows_each_card_only_to_roles_that_may_read_it(), test_me_lists_exactly_the_roles_permissions_and_who_the_person_is(), test_the_api_refuses_to_start_in_production_without_a_sign_in_provider(), test_the_api_refuses_to_start_with_dev_login_in_production(), test_the_dashboard_approval_count_matches_the_inbox()

### Community 152 - "my_projection"
Cohesion: 0.07
Nodes (26): balance(), _credits(), _describe(), _on_approved(), _on_closed(), propose_return(), _ready(), _year() (+18 more)

### Community 153 - "GrievancesPage.tsx"
Cohesion: 0.36
Nodes (8): grievanceCases(), raiseGrievance(), Cases(), CATEGORIES, GrievancesPage(), Mine(), Raise(), Table()

### Community 154 - "forecast.py"
Cohesion: 0.28
Nodes (4): _add_months(), backtest(), forecast_headcount(), project()

### Community 155 - "login"
Cohesion: 0.09
Nodes (35): login(), code_of(), test_360_view_shows_each_group_only_to_who_may_see_it(), test_directory_hides_hr_columns_and_former_staff_from_employees(), test_directory_search_and_paging(), test_holidays_change_only_in_the_future(), test_hr_creates_a_new_hire_with_encrypted_ids_and_cannot_change_department_by_edit(), test_master_data_reads_for_all_changes_for_the_hr_manager_only() (+27 more)

### Community 156 - "get_my_attendance_summary"
Cohesion: 0.20
Nodes (6): Attendance help, Get the data, Never, Rules to explain (cite the policy through the knowledge specialist if asked for the source), Statuses, get_my_attendance_summary()

### Community 157 - "get_report_status"
Cohesion: 0.20
Nodes (9): Caveats to state when relevant, Generate, Monthly HR report, Never, Present it in chat, What the report contains, Report jobs and the web UI, get_report_status() (+1 more)

### Community 158 - "list_pending_approvals"
Cohesion: 0.22
Nodes (6): Explaining and advising, Manager approvals, Never, Show the list, You cannot decide, list_pending_approvals()

### Community 159 - "feedback/router.py"
Cohesion: 0.33
Nodes (6): submit(), MonthSummary, Received, SubmitFeedback, Summary, TopicSummary

### Community 160 - "MonitoringPage.tsx"
Cohesion: 0.31
Nodes (9): acknowledgeFinding(), feedbackSummary(), findings(), Conflicts(), Feedback(), FindingCard(), ForecastSection(), MonitoringPage() (+1 more)

### Community 161 - "upload_document"
Cohesion: 0.25
Nodes (3): job_on(), org_on(), upload_document()

### Community 162 - "Transfers"
Cohesion: 0.25
Nodes (7): After approval, Never, Steps, Track, Transfers, What does not change, What you need

### Community 163 - "Base"
Cohesion: 0.16
Nodes (14): 2. Current-State Gap Audit (Module by Module), Base, AppUser, Assignment, Department, Designation, Employee, EmployeeDocument (+6 more)

### Community 164 - "sentiment.py"
Cohesion: 0.38
Nodes (3): common_words(), score(), words()

### Community 165 - "assets/service.py"
Cohesion: 0.21
Nodes (12): assets(), mine(), assign(), _audit(), count_held(), list_assets(), _locked(), mine() (+4 more)

### Community 166 - "PayPolicy.tsx"
Cohesion: 0.20
Nodes (9): ACCOUNTS, FIELDS, RATINGS, Section, SEPARATIONS, FileColumn, FileField, JournalAccount (+1 more)

### Community 167 - "grievances/service.py"
Cohesion: 0.10
Nodes (17): case_file(), cases(), mine(), officers(), acknowledge(), add_note(), _audit(), case_file() (+9 more)

### Community 168 - "get_feedback_summary"
Cohesion: 0.22
Nodes (5): Anonymous employee feedback, Never, Steps, Proactive operations (Phase 7), get_feedback_summary()

### Community 169 - "slip.py"
Cohesion: 0.27
Nodes (5): _html_to_pdf(), _money(), pdf(), render(), _rows()

### Community 170 - "ColleagueFeedbackPage.tsx"
Cohesion: 0.36
Nodes (7): answer360(), feedbackReceived(), giveFeedback(), Answer360(), ColleagueFeedbackPage(), Give(), Notes()

### Community 171 - "OrgChartPage.tsx"
Cohesion: 0.33
Nodes (6): orgAsOf(), buildTree(), OrgTree, Branch(), OrgChartPage(), OrgNode

### Community 172 - "Skill gaps and training"
Cohesion: 0.29
Nodes (6): Assigning (HR only), Mandatory training, Never, Recommendations, Skill gaps, Skill gaps and training

### Community 174 - "configure"
Cohesion: 0.19
Nodes (8): configure(), _decode(), _encode(), make_async_engine(), _timestamptz(), prewarm(), make_model(), prewarm()

### Community 175 - "0023_timestamps_with_time_zone.py"
Cohesion: 0.39
Nodes (5): _columns(), _convert(), _dependent_views(), downgrade(), upgrade()

### Community 176 - "CV screening review"
Cohesion: 0.29
Nodes (6): CV screening review, Flags, Limits to mention when it matters, Never, Presenting results, What the score means (rubric v1, advisory)

### Community 177 - "_context"
Cohesion: 0.36
Nodes (7): fmt_money(), fmt_pct(), _context(), _kpis(), _n(), _render_charts(), _short()

### Community 178 - "test_api.py"
Cohesion: 0.13
Nodes (15): BrokenModel, chat(), RateLimitedModel, RateLimitError, _system_text(), test_a_rate_limited_model_gives_a_clear_message_and_a_clean_end_of_stream(), test_company_context_is_read_only_for_the_agent(), test_execute_tool_is_not_offered_to_the_model() (+7 more)

### Community 179 - "lifecycle/models.py"
Cohesion: 0.29
Nodes (3): HrTask, Termination, Workflow

### Community 180 - "3. Multi-agent design"
Cohesion: 0.33
Nodes (6): 3.1 Department → agent mapping (spec §4), 3.2 Role-scoped agent builds, 3.3 Approval engine (the central control), 3.4 Implementation blueprint, 3.6 Model strategy, 3. Multi-agent design

### Community 181 - "Enterprise HR Agent — System Architecture & Implementation Plan"
Cohesion: 0.11
Nodes (19): 10. Phased Implementation Roadmap (MVP → Full Enterprise), 11. Recommended Immediate Next Steps, 1. Executive Summary & Core Engineering Principles, 2. High-Level System Architecture, 4. Memory, Context Engineering & Virtual Filesystem, 5.1 Tool-to-Service Pattern (Zero Business Logic in Prompts), 5.2 Permission-Aware HR Document RAG (`hr-knowledge`), 5.3 Safe Analytics Execution (`workforce-intelligence`) (+11 more)

### Community 182 - "Policy conflicts"
Cohesion: 0.33
Nodes (5): Caveats to state, Good answer shape, Never, Policy conflicts, Steps

### Community 183 - "CLAUDE.md"
Cohesion: 0.40
Nodes (4): frontend, graphify, langchain docs, obsidian

### Community 184 - "_on_approved"
Cohesion: 0.40
Nodes (4): _describe(), _on_approved(), _on_closed(), _run_status()

### Community 185 - "3. Multi-Agent Architecture (LangChain Deep Agents)"
Cohesion: 0.40
Nodes (5): 3.1 Department-to-Subagent Mapping, 3.2 Exact LangChain Deep Agents Implementation Blueprint, 3.3 Multi-Agent Workflow Examples, 3. Multi-Agent Architecture (LangChain Deep Agents), Workflow A: Cross-Department Onboarding (Parallel Delegation)

### Community 186 - "5. Data-heavy components"
Cohesion: 0.40
Nodes (5): 5.1 HR document RAG (`hr-knowledge`), 5.2 CV screening (`talent-acquisition`), 5.3 Analytics (`workforce-intelligence`), 5.4 Proactive operations (Celery Beat), 5. Data-heavy components

### Community 190 - "system/router.py"
Cohesion: 0.33
Nodes (4): healthz(), readyz(), StatusOut, ready()

### Community 192 - "applications"
Cohesion: 0.50
Nodes (4): 7. PostgreSQL Data Model & Entity Relationships, Core Tables & Key Fields, 8. Data model (schema `hr` unless noted), applications()

### Community 194 - "Appraisal summaries"
Cohesion: 0.50
Nodes (3): Appraisal summaries, Never, Who sees what

## Knowledge Gaps
- **343 isolated node(s):** `reference-langchain`, `name`, `private`, `version`, `type` (+338 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 1572 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **63 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `HRRequestContext` connect `HRRequestContext` to `context.py`, `test_pay_policy.py`, `test_hiring.py`, `talent/agent.py`, `test_interviews.py`, `test_knowledge.py`, `test_recruitment.py`, `NotFound`, `now`, `test_leave_approvals.py`, `recruitment/router.py`, `test_report_jobs.py`, `Invalid`, `test_lifecycle_relations.py`, `test_history.py`, `test_proactive.py`, `test_performance.py`, `can`, `test_leave_credits.py`, `grievances/router.py`, `calculate`, `guarded`, `get`, `performance/router.py`, `test_statutory.py`, `relations/router.py`, `deps.py`, `test_payroll.py`, `policy.py`, `core/__init__.py`, `voice/worker.py`, `offers.py`, `employee_ops/agent.py`, `session`, `interviews/service.py`, `test_analytics.py`, `leave/router.py`, `interview/selftest.py`, `json`, `lifecycle/router.py`, `guard_middleware`, `get`, `identity/router.py`, `relations/service.py`, `approve`, `payroll/router.py`, `pydantic`, `observability.py`, `subagents/__init__.py`, `execute_readonly_sql`, `interview/worker.py`, `employees/router.py`, `assets/router.py`, `sqlalchemy`, `announcements/router.py`, `threads/router.py`, `employee_relations/agent.py`, `monitoring/router.py`, `interviews/router.py`, `workforce_intelligence/agent.py`, `Complete HRIS + Agentic HR Platform — Extension Plan`, `validate`, `current`, `notify`, `embedder.py`, `insights/router.py`, `analytics/router.py`, `current_ctx`, `pathlib`, `Architecture`, `audit`, `post_message`, `HR Agent: System Design & Build Plan`, `attendance/router.py`, `admin/router.py`, `get_current_date`, `list_my_notifications`, `my_projection`, `forecast.py`, `get_my_attendance_summary`, `get_report_status`, `list_pending_approvals`, `feedback/router.py`, `upload_document`, `assets/service.py`, `grievances/service.py`, `get_feedback_summary`, `Enterprise HR Agent — System Architecture & Implementation Plan`, `applications`, `identity/service.py`?**
  _High betweenness centrality (0.326) - this node is a cross-community bridge._
- **Are the 616 inferred relationships involving `HRRequestContext` (e.g. with `11. Recommended Immediate Next Steps` and `5.1 Tool-to-Service Pattern (Zero Business Logic in Prompts)`) actually correct?**
  _`HRRequestContext` has 616 INFERRED edges - model-reasoned connections that need verification._
- **What connects `reference-langchain`, `name`, `private` to the rest of the system?**
  _343 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `context.py` be split into smaller, more focused modules?**
  _Cohesion score 0.053939714436805924 - nodes in this community are weakly interconnected._
- **Why does `HRIS web app (phase H1 of `docs/HRIS_PLAN.md`)` connect `errorText` to `HRRequestContext`, `NotFound`, `Architecture`, `now`, `pathlib`, `recruitment/router.py`, `AnalyticsPage.tsx`, `Invalid`, `PageParams`, `GrievancesPage.tsx`, `get_engine`, `MonitoringPage.tsx`, `post`, `performance/router.py`, `ColleagueFeedbackPage.tsx`, `OrgChartPage.tsx`, `configure`, `Chat.tsx`, `employee_ops/agent.py`, `session`, `interviews/service.py`, `json`, `lifecycle/router.py`, `Development.tsx`, `get`, `payroll/router.py`, `ApplicationPage.tsx`, `server.py`, `isoDay`, `MasterDataPage.tsx`, `validate`, `notify`, `MyReviewPage.tsx`, `AppShell.tsx`?**
  _High betweenness centrality (0.259) - this node is a cross-community bridge._
- **Are the 46 inferred relationships involving `Invalid` (e.g. with `Rules` and `change_user()`) actually correct?**
  _`Invalid` has 46 INFERRED edges - model-reasoned connections that need verification._
- **Should `HRRequestContext` be split into smaller, more focused modules?**
  _Cohesion score 0.026041666666666668 - nodes in this community are weakly interconnected._