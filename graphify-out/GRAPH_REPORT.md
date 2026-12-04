# Graph Report - HR_AGENT  (2026-12-04)

## Corpus Check
- 518 files · ~320,784 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 21 file(s) not represented in the graph (top: (none) 9, .j2 5, .ini 1)

## Summary
- 5728 nodes · 17898 edges · 246 communities (173 shown, 73 thin omitted)
- Extraction: 92% EXTRACTED · 8% INFERRED · 0% AMBIGUOUS · INFERRED: 1430 edges (avg confidence: 0.94)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `6a70b963`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- toolkit.py
- upload_document
- test_pay_policy.py
- test_hiring.py
- talent/agent.py
- test_interviews.py
- test_knowledge.py
- test_recruitment.py
- performance/service.py
- Invalid
- test_leave_approvals.py
- recruitment/router.py
- AGENTS.md
- .mcp.json
- hr-agent
- test_report_jobs.py
- authorize
- hr_agent/models.py
- minio
- HRIS plan: a traditional HRIS next to the HR agent
- test_lifecycle_relations.py
- api.ts
- _row_values
- tool_call
- test_proactive.py
- retention/service.py
- test_performance.py
- can
- test_statutory.py
- grievances/router.py
- session
- payroll/service.py
- Making the HR assistant voice-capable: full plan
- guarded
- post
- test_development.py
- charts.py
- save_profile
- performance/router.py
- AuditEvent
- relations/router.py
- PayrollPage.tsx
- core/__init__.py
- test_payroll.py
- controller.py
- policy.py
- emp
- build_agent
- Chat.tsx
- test_interview_flow.py
- interviews/service.py
- employee_ops/agent.py
- grievances/service.py
- Base
- offers.py
- test_skills.py
- test_analytics.py
- typing
- Job description writing
- InterviewJoin.tsx
- leave/router.py
- compilerOptions
- voice/selftest.py
- test_crypto.py
- lifecycle/router.py
- Development.tsx
- employee_lifecycle/agent.py
- HRRequestContext
- HrTable
- identity/router.py
- relations/service.py
- import_csv
- payroll/router.py
- package.json
- ApplicationPage.tsx
- pydantic
- run_config
- subagents/__init__.py
- parse.py
- 3. Scope: modules and capabilities
- Architecture
- services
- beat
- worker
- Finding
- library.py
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
- post
- monitoring/router.py
- interviews/router.py
- MasterDataPage.tsx
- forecast.py
- seed/documents.py
- livekit
- my_tasks
- sql_guard.py
- Headcount forecast
- ensure
- assets/service.py
- get_current_date
- test_absences.py
- compute
- payments.py
- safe_say
- server.py
- sqlalchemy_orm
- test_hris_recruitment.py
- errorText
- AppShell.tsx
- re
- insights/router.py
- analytics/router.py
- build
- test_hris_relations_console.py
- approvals/router.py
- test_observability.py
- AgentTrace
- main.py
- PersonPage
- routers.py
- audit
- test_hris_lifecycle_assets.py
- view
- knowledge/agent.py
- HR Agent: System Design & Build Plan
- attendance/router.py
- test_hris_reviews.py
- admin/router.py
- guard_middleware
- PageParams
- NotFound
- sse.py
- Attendance help
- tax.py
- test_home_office.py
- json
- login
- list_pending_approvals
- test_documents.py
- ColleagueFeedbackPage.tsx
- deps.py
- Skill gaps and training
- entrypoint
- interview_rules.py
- employees/models.py
- sentiment.py
- list_my_notifications
- 0002_knowledge_base.py
- conftest.py
- _encode
- io
- 0023_timestamps_with_time_zone.py
- org.ts
- LeaveAdjustmentsPage
- _describe
- test_db_role.py
- 3. Multi-Agent Architecture (LangChain Deep Agents)
- CV screening review
- _on_approved
- scripted
- config.py
- 0031_s1_assignments.py
- Enterprise HR Agent — System Architecture & Implementation Plan
- relations/models.py
- CLAUDE.md
- 0034_half_days_absences.py
- leave/tools.py
- feedback/models.py
- change_payment_details
- attendance/models.py
- svc.sh
- system/router.py
- get_engine
- annual_prorata
- Entry
- Appraisal summaries
- apply_job_changes_task
- _describe
- _service_months
- test_leave_credits.py
- 0006_payroll_lifecycle_and_performance.py
- 0009_ai_interviews.py
- 0010_ticket_details.py
- 0012_documents_and_assets.py
- 0015_cv_per_application.py
- 0016_review_cycles_forms_and_goals.py
- 0019_policy_acknowledgements.py
- 0020_grievance_case_notes.py
- 0024_leave_carry_forward.py
- 0026_offers_careers_reminders.py
- 0027_goals_feedback_training.py
- 0033_leave_credits.py
- ImportRejected
- _by_item

## God Nodes (most connected - your core abstractions)
1. `HRRequestContext` - 740 edges
2. `session()` - 269 edges
3. `Invalid` - 211 edges
4. `authorize()` - 211 edges
5. `errorText()` - 187 edges
6. `Conflict` - 180 edges
7. `NotFound` - 163 edges
8. `json()` - 139 edges
9. `AuditEvent` - 129 edges
10. `get_engine()` - 127 edges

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

## Communities (246 total, 73 thin omitted)

### Community 0 - "toolkit.py"
Cohesion: 0.08
Nodes (9): Anonymous employee feedback, Never, Steps, spec(), tools_for(), skills_for(), get_feedback_summary(), forecast_headcount() (+1 more)

### Community 1 - "upload_document"
Cohesion: 0.25
Nodes (3): job_on(), org_on(), upload_document()

### Community 2 - "test_pay_policy.py"
Cohesion: 0.18
Nodes (29): approve(), c(), call(), closed_leaver(), ctx_of(), hdr(), q(), record() (+21 more)

### Community 3 - "test_hiring.py"
Cohesion: 0.08
Nodes (47): After, Do not open a ticket for, HR tickets, Open a ticket when, Writing it, an_interview_application(), apply_body(), approved_offer() (+39 more)

### Community 4 - "talent/agent.py"
Cohesion: 0.05
Nodes (38): Candidate decisions, Draft an email, Never, Propose a decision, Role limits, Run a screening batch, _audit(), candidate() (+30 more)

### Community 5 - "test_interviews.py"
Cohesion: 0.06
Nodes (45): build_for_role(), at(), bangla_on(), call(), code_of(), ctx_of(), invite(), q() (+37 more)

### Community 6 - "test_knowledge.py"
Cohesion: 0.16
Nodes (19): include_name(), run_migrations_online(), allowed_files(), clause_of(), conn(), ctx(), identities(), kb() (+11 more)

### Community 7 - "test_recruitment.py"
Cohesion: 0.10
Nodes (48): Controls and evidence, Known limits (reviewers must read), Recruitment screening: bias and fairness checklist (rubric v1), Sign-off, What the screening does, _app(), c(), call() (+40 more)

### Community 8 - "performance/service.py"
Cohesion: 0.11
Nodes (19): pip(), recommendations(), reviews(), skill_gaps(), summary(), appraisal_history(), appraisal_summary(), _cycle_key() (+11 more)

### Community 9 - "Invalid"
Cohesion: 0.03
Nodes (109): Rules, now(), today(), Conflict, Invalid, NotAllowed, delete(), put() (+101 more)

### Community 10 - "test_leave_approvals.py"
Cohesion: 0.11
Nodes (48): att_restore(), balance(), c(), call(), check(), ctx_of(), delegate_ops(), hdr() (+40 more)

### Community 11 - "recruitment/router.py"
Cohesion: 0.06
Nodes (46): apply(), confirm(), offer_info(), offer_respond(), vacancies(), add_candidate(), ai_interview(), change_vacancy() (+38 more)

### Community 15 - "test_report_jobs.py"
Cohesion: 0.11
Nodes (34): call(), ctx_of(), hdr(), job_row(), q(), queued(), sandbox(), test_a_job_that_lost_its_worker_reads_as_failed() (+26 more)

### Community 17 - "authorize"
Cohesion: 0.10
Nodes (27): authorize(), retention_preview(), _audit(), calibrate(), _check_dates(), close_cycle(), create_cycle(), _cycle() (+19 more)

### Community 18 - "hr_agent/models.py"
Cohesion: 0.09
Nodes (19): LeaveBalance, LeaveCredit, LeavePolicy, LeaveRequest, FinalSettlement, PaymentDetail, PaymentFile, PayPolicy (+11 more)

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
Nodes (198): activePips(), analyticsViews(), announcementDrafts(), announcements(), appraisals(), auditLog(), budgets(), courseCatalogue() (+190 more)

### Community 24 - "tool_call"
Cohesion: 0.10
Nodes (28): tool_call(), delegate(), login(), stream(), test_policy_search_runs_as_the_callers_role_through_the_agent(), test_rejected_ticket_is_never_created(), test_ticket_creation_is_audited_with_the_callers_identity(), test_ticket_is_only_created_after_the_user_approves() (+20 more)

### Community 25 - "test_proactive.py"
Cohesion: 0.07
Nodes (57): call(), codes(), ctx_of(), hdr(), keys(), q(), run(), sandbox() (+49 more)

### Community 26 - "retention/service.py"
Cohesion: 0.18
Nodes (8): stored_cv_key(), _cutoff(), preview(), _purge(), _report_files_due(), Rule, run(), retention_task()

### Community 27 - "test_performance.py"
Cohesion: 0.12
Nodes (46): Forbidden, ask(), c(), call(), code_of(), ctx_of(), decide(), hdr() (+38 more)

### Community 28 - "can"
Cohesion: 0.09
Nodes (18): can(), announcements(), drafts(), list_drafts(), list_published(), apply_due(), as_of(), org_as_of() (+10 more)

### Community 29 - "test_statutory.py"
Cohesion: 0.21
Nodes (19): approve(), c(), call(), code_of(), ctx_of(), hdr(), paid_staff(), q() (+11 more)

### Community 30 - "grievances/router.py"
Cohesion: 0.24
Nodes (15): acknowledge(), add_note(), reassign(), register(), status(), CaseFile, CaseOut, CaseStep (+7 more)

### Community 31 - "session"
Cohesion: 0.03
Nodes (60): architecture, session(), audit_log(), list_users(), allowed_views(), describe(), _finish(), recent() (+52 more)

### Community 32 - "payroll/service.py"
Cohesion: 0.07
Nodes (37): Payroll and performance (Phase 6), approved_for(), bonus_lines(), _pay(), salary(), base_amount(), current(), absence_deduction() (+29 more)

### Community 33 - "Making the HR assistant voice-capable: full plan"
Cohesion: 0.10
Nodes (18): 3. How it fits what already exists, 0.1 Scope change (2026-11-29, after the first browser test), 0. Spike results (2026-11-29, fake data only), 10. Tests and evaluation, 11. Phases, 12. Risks, 13. Decisions needed from you, 14. Not verified (+10 more)

### Community 34 - "guarded"
Cohesion: 0.10
Nodes (23): 3.5 Tools per subagent (thin adapters → services), Steps, Never, Performance improvement plans, Proposing a change (HR executive), Reading, spec(), tools_for() (+15 more)

### Community 35 - "post"
Cohesion: 0.05
Nodes (63): acknowledgeFinding(), acknowledgeGrievance(), acknowledgePolicy(), ackStatus(), addCandidate(), assets(), assignAsset(), base64() (+55 more)

### Community 36 - "test_development.py"
Cohesion: 0.22
Nodes (14): as_employee(), as_role(), c(), cycle(), drop_cycle(), emp(), sandbox(), test_360_answers_reach_the_person_without_names_and_only_from_three() (+6 more)

### Community 37 - "charts.py"
Cohesion: 0.13
Nodes (18): _c(), _clip(), columns(), _css(), _finish(), fmt_int(), fmt_money(), fmt_pct() (+10 more)

### Community 38 - "save_profile"
Cohesion: 0.21
Nodes (11): save(), save_policy(), save_tax_profile(), save_tax_year(), fiscal_months(), _months(), _audit(), ProfileIn (+3 more)

### Community 39 - "performance/router.py"
Cohesion: 0.06
Nodes (63): add_goal(), answer_360(), assign(), calibrate(), change_goal(), close_cycle(), create_cycle(), give_feedback() (+55 more)

### Community 40 - "AuditEvent"
Cohesion: 0.05
Nodes (32): set_policy(), AuditEvent, _card(), create(), directory(), insert(), _iso(), _next_code() (+24 more)

### Community 41 - "relations/router.py"
Cohesion: 0.23
Nodes (14): comment(), create(), update(), Comment, Commented, CommentIn, QueueRow, TeamMember (+6 more)

### Community 42 - "PayrollPage.tsx"
Cohesion: 0.04
Nodes (77): adjustments(), calculateBonus(), changePaymentDetails(), downloadProtected(), journalPath(), leaveEncashment(), paymentDetails(), paymentFilePath() (+69 more)

### Community 43 - "core/__init__.py"
Cohesion: 0.05
Nodes (16): downgrade(), upgrade(), View, _add_months(), collect(), _q(), variant_of(), _jsonable() (+8 more)

### Community 44 - "test_payroll.py"
Cohesion: 0.18
Nodes (32): ask(), call(), ctx_of(), employee_in_run(), hdr(), prepared(), q(), Recording (+24 more)

### Community 46 - "controller.py"
Cohesion: 0.19
Nodes (4): End, Flow, intro(), Say

### Community 47 - "policy.py"
Cohesion: 0.06
Nodes (23): counted(), at_version(), FestivalBonus, FileColumn, Gratuity, GratuityTier, JournalAccounts, LeaveEncashment (+15 more)

### Community 48 - "emp"
Cohesion: 0.25
Nodes (6): emp(), test_carry_forward_counts_a_year_in_which_the_person_never_opened_leave(), scenario(), test_next_year_opens_in_december_without_carry_forward_and_adds_it_once_the_year_is_over(), scenario(), write()

### Community 49 - "build_agent"
Cohesion: 0.14
Nodes (8): build_agent(), build_backend(), tools_for(), identity_by_user_id(), build_voice_graph(), voice_style(), context_for(), entrypoint()

### Community 50 - "Chat.tsx"
Cohesion: 0.07
Nodes (38): authConfig, createThread(), devLogin(), getToken(), me(), myTaxCertificatePath(), oidcSignIn(), openProtected() (+30 more)

### Community 51 - "test_interview_flow.py"
Cohesion: 0.09
Nodes (21): flow(), _Model, says(), test_a_dead_model_asks_for_a_repeat_a_few_times_and_then_stops_asking(), test_a_safe_lead_in_is_spoken_before_the_next_question(), test_an_unsafe_reply_is_not_spoken(), test_decide_returns_none_when_the_model_is_too_slow(), test_decide_sends_the_history_and_returns_the_decision() (+13 more)

### Community 52 - "interviews/service.py"
Cohesion: 0.09
Nodes (22): local(), Unavailable, configured(), send(), add_turn(), build_questions(), _by_code(), _enqueue() (+14 more)

### Community 53 - "employee_ops/agent.py"
Cohesion: 0.10
Nodes (16): HR manager, Never, Payroll, Payroll officer: checking a month, Salary slips (everyone), Settlement estimates (payroll officer), 6. What the voice assistant may do (tool policy), spec() (+8 more)

### Community 54 - "grievances/service.py"
Cohesion: 0.08
Nodes (20): add_working_days(), case_file(), cases(), mine(), officers(), acknowledge(), add_note(), _audit() (+12 more)

### Community 55 - "Base"
Cohesion: 0.12
Nodes (16): Base, PolicyAck, ContinuousFeedback, DesignationSkill, EmployeeSkill, FeedbackRequest, Goal, GoalCheckin (+8 more)

### Community 56 - "offers.py"
Cohesion: 0.11
Nodes (16): create_on_approval(), describe_terms(), link_for(), _mac(), make_code(), _render(), send(), _subject() (+8 more)

### Community 57 - "test_skills.py"
Cohesion: 0.10
Nodes (14): ScriptedModel, Recording, tool_output(), parse(), Recording, run_delegation(), skill_files(), system_text() (+6 more)

### Community 58 - "test_analytics.py"
Cohesion: 0.10
Nodes (28): c(), call(), _clock(), ctx_of(), hdr(), q(), stream(), test_a_slow_query_is_cancelled_by_the_timeout() (+20 more)

### Community 59 - "typing"
Cohesion: 0.06
Nodes (14): upgrade(), downgrade(), upgrade(), downgrade(), upgrade(), upgrade(), upgrade(), upgrade() (+6 more)

### Community 60 - "Job description writing"
Cohesion: 0.29
Nodes (5): Job description layout, Content rules, Job description writing, Never, Steps

### Community 61 - "InterviewJoin.tsx"
Cohesion: 0.07
Nodes (42): ApiError, careersApply(), careersConfirm(), careersVacancies(), interviewInfo(), interviewJoin(), offerInfo(), offerRespond() (+34 more)

### Community 62 - "leave/router.py"
Cohesion: 0.06
Nodes (45): is_work_day(), holidays(), _mark(), recheck(), scheduled(), _describe(), _lock(), _on_approved() (+37 more)

### Community 63 - "compilerOptions"
Cohesion: 0.12
Nodes (15): compilerOptions, isolatedModules, jsx, lib, module, moduleResolution, noEmit, noFallthroughCasesInSwitch (+7 more)

### Community 64 - "voice/selftest.py"
Cohesion: 0.12
Nodes (11): decide(), converse(), agent_quiet(), _sub(), is_speech(), run(), _on_track(), quiet_for() (+3 more)

### Community 66 - "lifecycle/router.py"
Cohesion: 0.15
Nodes (22): complete_task(), propose_offboarding(), propose_transfer(), request_termination(), review_termination(), start_onboarding(), withdraw_termination(), CompleteOut (+14 more)

### Community 67 - "Development.tsx"
Cohesion: 0.12
Nodes (26): appraisalSummary(), assignTraining(), certificatePath(), completeTraining(), mandatoryTraining(), pips(), proposePip(), proposePromotion() (+18 more)

### Community 68 - "employee_lifecycle/agent.py"
Cohesion: 0.11
Nodes (17): Before you start, Never, Onboarding, Report progress, Start it, The checklist (tasks and owners), When it completes, spec() (+9 more)

### Community 69 - "HRRequestContext"
Cohesion: 0.03
Nodes (105): 5. Data model additions (outline), HRRequestContext, approve_overtime(), ask_home_office(), cancel_home_office(), org_chart(), download(), timeline() (+97 more)

### Community 70 - "HrTable"
Cohesion: 0.11
Nodes (15): HrTable, Asset, AssetAssignment, AiInterview, AiInterviewTurn, MonitorFinding, MonitorRun, Application (+7 more)

### Community 71 - "identity/router.py"
Cohesion: 0.10
Nodes (18): discovery(), exchange_code(), issue_token(), _issuer(), _jwks_client(), _signing_key(), TokenError, verify() (+10 more)

### Community 72 - "relations/service.py"
Cohesion: 0.11
Nodes (14): mine(), queue(), team(), ticket(), _audit(), comment(), create_ticket(), _due() (+6 more)

### Community 73 - "import_csv"
Cohesion: 0.09
Nodes (15): mark(), mine(), team(), _fmt(), mine(), scope(), shifts_on(), week() (+7 more)

### Community 74 - "payroll/router.py"
Cohesion: 0.09
Nodes (51): calculate_bonus(), propose_settlement(), request_payment_file(), AdjustmentLine, AdjustmentProposed, AdjustmentRow, BonusIn, BonusLine (+43 more)

### Community 75 - "package.json"
Cohesion: 0.06
Nodes (33): dependencies, livekit-client, react, react-dom, react-markdown, react-router-dom, remark-gfm, @tanstack/react-query (+25 more)

### Community 76 - "ApplicationPage.tsx"
Cohesion: 0.13
Nodes (21): application(), candidate(), cvPath(), hire(), inviteAiInterview(), offer(), proposeDecision(), scheduleInterview() (+13 more)

### Community 77 - "pydantic"
Cohesion: 0.15
Nodes (11): read_capped(), import_attendance(), require_ack(), upload(), AckRequirement, AckStatus, IndexState, Letter (+3 more)

### Community 78 - "run_config"
Cohesion: 0.17
Nodes (9): 9. After the interview, 2. Where we start (how text chat works today), 5. Identity and access (the security core), chat_ctx(), _client(), mask(), run_config(), tracer() (+1 more)

### Community 80 - "parse.py"
Cohesion: 0.28
Nodes (9): _is_white(), _ocr(), parse_cv(), _parse_docx(), _parse_pdf(), ParsedCV, ParseError, _pdf_visible_and_hidden() (+1 more)

### Community 81 - "3. Scope: modules and capabilities"
Cohesion: 0.18
Nodes (11): 3.10 Portals (how people see it), 3.1 Core HR (employee master and organisation), 3.2 Recruitment and onboarding (applicant tracking), 3.3 Time, attendance and leave, 3.4 Payroll and compensation, 3.5 Performance, goals and development, 3.6 Benefits, claims, loans and assets, 3.7 Employee relations and compliance (+3 more)

### Community 82 - "Architecture"
Cohesion: 0.07
Nodes (26): 16. Build log: deviations from this plan (as built), Caveats to state when relevant, Generate, Monthly HR report, Never, Present it in chat, What the report contains, Choosing the view (+18 more)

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
Nodes (39): Never, Presenting, Reading monitor findings, Steps, What each check means, 1. Strategic Architecture: One Core, Two Experiences, Core Principle: Zero Duplicated Business Logic, baseline() (+31 more)

### Community 87 - "library.py"
Cohesion: 0.06
Nodes (21): get(), _path(), aembed_query(), embed_passages(), embed_query(), _model(), chunk(), ingest() (+13 more)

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
Cohesion: 0.12
Nodes (11): configure(), make_async_engine(), prewarm(), make_model(), build_interview_stt(), build_interview_tts(), build_session(), build_stt() (+3 more)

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
Nodes (7): DomainError, Expired, permissions_for(), Handler, register(), me(), _owners_of()

### Community 99 - "announcements/router.py"
Cohesion: 0.28
Nodes (6): draft(), publish(), AnnouncementIn, AnnouncementOut, Drafted, DraftRow

### Community 100 - "threads/router.py"
Cohesion: 0.14
Nodes (20): agent_for(), create_thread(), list_threads(), post_message(), resume(), _sse(), thread_state(), ApproveDecision (+12 more)

### Community 101 - "employee_relations/agent.py"
Cohesion: 0.06
Nodes (23): Announcements, Drafting (HR executives), Never, Reading, The HR manager, For HR officers, Grievance intake, If someone is in danger or being harmed now (+15 more)

### Community 102 - "isoDay"
Cohesion: 0.10
Nodes (30): approveOvertime(), askHomeOffice(), attendanceMonth(), claimCompDay(), myRoster(), overtimeMonth(), rosterWeek(), saveRoster() (+22 more)

### Community 103 - "test_seed.py"
Cohesion: 0.26
Nodes (11): one(), q(), test_all_roles_have_a_user(), test_headcount(), test_leave_balances_sane(), test_no_attendance_after_exit_or_before_join(), test_org_tree_is_valid(), test_payroll_arithmetic_and_planted_errors() (+3 more)

### Community 104 - "3.2 Complete New & Expanded REST API Surface (`/api/v1`)"
Cohesion: 0.09
Nodes (23): 3.1 Follow Existing `docs/ARCHITECTURE.md` Rules Strictly, 3.2 Complete New & Expanded REST API Surface (`/api/v1`), 3. Backend Extension Architecture, 4. Database Schema Extensions (Migrations `0010`–`0013`), 5.1 Technology Choices (Minimal & Battle-Tested), 5.2 Unified App Shell Layout, 5.3 Frontend Folder Structure, 5.4 Role-Based Navigation Matrix (Driven by `GET /me -> permissions`) (+15 more)

### Community 105 - "post"
Cohesion: 0.10
Nodes (17): hand_off(), prepare(), propose_adjustment(), propose_pf_return(), propose_revision(), propose_wppf(), reconcile(), reopen() (+9 more)

### Community 106 - "monitoring/router.py"
Cohesion: 0.33
Nodes (7): acknowledge(), run(), Acknowledge, Acknowledged, Finding, MonitorRow, RunResult

### Community 107 - "interviews/router.py"
Cohesion: 0.16
Nodes (14): 4. How the worker reaches the agent (two designs), check(), info(), join(), _limit(), CodeIn, InfoOut, JoinIn (+6 more)

### Community 108 - "MasterDataPage.tsx"
Cohesion: 0.21
Nodes (17): addHoliday(), addSkill(), save(), saveDepartment(), saveDesignation(), saveShift(), Departments(), Dept (+9 more)

### Community 109 - "forecast.py"
Cohesion: 0.16
Nodes (8): clauses(), find_conflicts(), Topic, value_in(), _add_months(), backtest(), forecast_headcount(), project()

### Community 110 - "seed/documents.py"
Cohesion: 0.13
Nodes (11): cv_sections(), cvs(), employee_docs(), main(), pdf(), policies(), render_cv_docx(), render_cv_pdf() (+3 more)

### Community 111 - "livekit"
Cohesion: 0.33
Nodes (6): command, image, ports, profiles, restart, livekit

### Community 112 - "my_tasks"
Cohesion: 0.11
Nodes (13): list_terminations(), offboarding_preview(), tasks(), workflow(), workflows(), get_workflow(), list_workflows(), my_tasks() (+5 more)

### Community 113 - "sql_guard.py"
Cohesion: 0.21
Nodes (4): _force_limit(), GuardRejected, _table_name(), validate()

### Community 114 - "Headcount forecast"
Cohesion: 0.50
Nodes (3): Headcount forecast, Rules, Steps

### Community 115 - "ensure"
Cohesion: 0.07
Nodes (26): ensure(), ensure_now(), allocate(), available_for(), _comp_state(), _day_off(), _describe(), _lock() (+18 more)

### Community 116 - "assets/service.py"
Cohesion: 0.21
Nodes (12): assets(), mine(), assign(), _audit(), count_held(), list_assets(), _locked(), mine() (+4 more)

### Community 117 - "get_current_date"
Cohesion: 0.06
Nodes (26): Eligibility (checked by the system, not by you), Never, Privacy, Promotion proposals, Steps, Who can propose, After approval, Money (+18 more)

### Community 118 - "test_absences.py"
Cohesion: 0.32
Nodes (11): c(), call(), code(), ctx_of(), q(), sandbox(), status(), test_a_work_day_with_nothing_recorded_is_absent_and_unpaid() (+3 more)

### Community 119 - "compute"
Cohesion: 0.18
Nodes (9): balance(), compute(), default_separation(), _describe(), _employee(), estimate(), _on_approved(), _on_closed() (+1 more)

### Community 120 - "payments.py"
Cohesion: 0.10
Nodes (27): blind_index(), check_key(), decrypt(), encrypt(), encrypt_existing(), fernet(), _keys(), mask() (+19 more)

### Community 121 - "safe_say"
Cohesion: 0.14
Nodes (10): 1. What runs where, 2. Findings that shaped the design, 3. API contract (worker → GPU), 4. Configuration, 5. Operating it, 6. Verification, Bilingual AI interview (English / বাংলা), Decision (+2 more)

### Community 122 - "server.py"
Cohesion: 0.11
Nodes (7): check_key(), health(), lifespan(), load(), ready(), transcribe(), transcriptions()

### Community 123 - "sqlalchemy_orm"
Cohesion: 0.09
Nodes (10): fk(), ReportJob, Announcement, Grievance, GrievanceNote, HrTask, Termination, Workflow (+2 more)

### Community 124 - "test_hris_recruitment.py"
Cohesion: 0.23
Nodes (12): a_cv(), add(), c(), code_of(), test_a_candidate_is_added_with_an_encrypted_cv_and_screened_from_it(), test_a_second_application_does_not_replace_the_first_ones_cv(), test_candidate_details_stay_out_of_the_url(), test_interview_feedback_only_after_it_happened_and_decisions_wait_for_approval() (+4 more)

### Community 125 - "errorText"
Cohesion: 0.04
Nodes (109): HRIS web app (phase H1 of `docs/HRIS_PLAN.md`), analyticsQuery(), changeLogin(), commentTicket(), completeTask(), createCycle(), createEmployee(), createLogin() (+101 more)

### Community 126 - "AppShell.tsx"
Cohesion: 0.05
Nodes (73): 7. Phased Implementation Roadmap, 9. Immediate First Step (Phase H1 Kickoff Checklist), Notifications(), AnalyticsPage, AnnouncementsPage, ApplicationPage, ApprovalsPage, AppShell() (+65 more)

### Community 127 - "re"
Cohesion: 0.11
Nodes (11): _clean_name(), _j(), screen_application(), _evidence_text(), extract_facts(), Facts, injection_flags(), Score (+3 more)

### Community 128 - "insights/router.py"
Cohesion: 0.26
Nodes (8): headcount(), policy_conflicts(), Backtest, Conflict, Conflicts, Forecast, MonthForecast, Statement

### Community 129 - "analytics/router.py"
Cohesion: 0.24
Nodes (10): make_monthly_report(), query(), start_monthly_report_job(), ColumnOut, MonthlyRequest, QueryOut, QueryRequest, ReportJobOut (+2 more)

### Community 130 - "build"
Cohesion: 0.14
Nodes (12): backfill(), build(), add_req(), end_for_days(), is_work(), new_emp(), pend(), work_days() (+4 more)

### Community 131 - "test_hris_relations_console.py"
Cohesion: 0.22
Nodes (12): c(), case(), emp(), test_an_hr_managers_own_grievance_is_not_in_their_queue_and_they_cannot_open_it(), test_only_the_hr_manager_reassigns_and_the_new_officer_can_work_it(), test_reassignment_refuses_the_complainant_the_same_officer_and_resolved_cases(), test_the_analytics_page_default_query_runs(), test_the_case_file_is_for_its_officer_and_the_hr_manager_and_notes_are_encrypted() (+4 more)

### Community 132 - "approvals/router.py"
Cohesion: 0.24
Nodes (8): approval_detail(), decide(), mine(), pending(), ApprovalView, DecideOut, DecideRequest, MyRequest

### Community 133 - "test_observability.py"
Cohesion: 0.18
Nodes (3): _enable(), test_run_config_uses_masking_client_and_no_duplicate_tracer(), trace_off()

### Community 135 - "main.py"
Cohesion: 0.05
Nodes (18): build_registry(), register_handlers(), lifespan(), c(), id_token(), idp(), token_endpoint(), c() (+10 more)

### Community 136 - "PersonPage"
Cohesion: 0.15
Nodes (14): documentPath(), editEmployee(), jobAsOf(), jobHistory(), person(), proposeRevision(), salary(), JobHistorySection() (+6 more)

### Community 137 - "routers.py"
Cohesion: 0.19
Nodes (9): 8. Data model (schema `hr` unless noted), Layout, Lifecycle, relations and notifications, mark_read(), notifications(), MarkRead, NotificationOut, ReadOut (+1 more)

### Community 138 - "audit"
Cohesion: 0.15
Nodes (10): 2. System architecture, 15. Reconciliation with `HRIS_EXTENSION_PLAN.md`, 2. Where we are today, Adopted as written, Changed, with the reason, Open items in both plans, What the extension plan adds that this plan lacked, What this plan adds that the extension plan does not cover (+2 more)

### Community 139 - "test_hris_lifecycle_assets.py"
Cohesion: 0.26
Nodes (11): c(), code_of(), files(), test_an_exit_cannot_complete_while_the_person_still_holds_assets(), test_asset_moves_from_stock_to_a_person_and_back(), test_bad_upload_headers_and_bad_phone_corrections_are_refused_cleanly(), test_document_is_encrypted_on_disk_and_only_the_person_and_hr_can_download_it(), test_only_pdf_jpeg_png_by_content_and_only_hr_uploads() (+3 more)

### Community 140 - "view"
Cohesion: 0.14
Nodes (7): add_months(), _by_code(), for_application(), info(), _state(), view(), offer()

### Community 141 - "knowledge/agent.py"
Cohesion: 0.07
Nodes (15): HR letters, Never, Other letters, Steps, What you can produce, Do not, Example, Method (+7 more)

### Community 143 - "HR Agent: System Design & Build Plan"
Cohesion: 0.07
Nodes (28): 10. Reliability & cost, 11. Testing & evaluation, 12. Delivery roadmap, 13. Decisions needed before Phase 1, 14. Phase 0 checklist, 15. Changes vs `_antigravity_plan.md`, 1. Core principles, 3.1 Department → agent mapping (spec §4) (+20 more)

### Community 144 - "attendance/router.py"
Cohesion: 0.16
Nodes (23): HomeOfficeIn, HomeOfficePolicyIn, OvertimeApproveIn, RosterIn, save_roster(), set_home_office_policy(), HomeOfficeCancelled, HomeOfficeMine (+15 more)

### Community 145 - "test_hris_reviews.py"
Cohesion: 0.26
Nodes (10): c(), cleanup(), cycle(), emp(), test_a_draft_can_be_corrected_or_deleted_and_past_deadlines_are_refused(), test_a_review_goes_from_self_to_manager_to_calibration_to_history(), test_a_review_moves_to_another_reviewer_until_it_is_written(), test_goals_are_the_persons_or_their_reviewers_and_weigh_at_most_100() (+2 more)

### Community 146 - "admin/router.py"
Cohesion: 0.22
Nodes (11): change_user(), create_user(), AuditPage, AuditRow, RetentionRule, RetentionView, UserChange, UserIn (+3 more)

### Community 147 - "guard_middleware"
Cohesion: 0.05
Nodes (26): 4. Memory & context engineering, Anomaly flags, How each flag is made, Never, Present it, Steps, Be careful with these points, Compliance findings (+18 more)

### Community 148 - "PageParams"
Cohesion: 0.22
Nodes (7): 4.1 Backend, 4.2 Frontend, 4.3 How the agent and the HRIS fit together, 4. Architecture decisions, Page, page_params(), PageParams

### Community 149 - "NotFound"
Cohesion: 0.13
Nodes (17): NotFound, add_holiday(), add_skill(), _audit(), remove_holiday(), save_department(), save_designation(), save_shift() (+9 more)

### Community 150 - "sse.py"
Cohesion: 0.47
Nodes (3): event(), stream_events(), text_of()

### Community 151 - "Attendance help"
Cohesion: 0.33
Nodes (5): Attendance help, Get the data, Never, Rules to explain (cite the policy through the knowledge specialist if asked for the source), Statuses

### Community 152 - "tax.py"
Cohesion: 0.08
Nodes (20): _credits(), _describe(), _on_approved(), _on_closed(), _ready(), _year(), completed_years(), fiscal_year() (+12 more)

### Community 153 - "test_home_office.py"
Cohesion: 0.39
Nodes (9): call(), ctx_of(), hdr(), q(), sandbox(), status(), test_ask_in_advance_capped_per_month_and_the_manager_approves(), test_cancel_and_absences_skip_home_office_days() (+1 more)

### Community 154 - "json"
Cohesion: 0.07
Nodes (12): downgrade(), upgrade(), upgrade(), create_schema(), get_admin_engine(), _admin_dsn(), _langgraph_tables(), main() (+4 more)

### Community 155 - "login"
Cohesion: 0.06
Nodes (61): login(), sql(), restore(), test_a_new_login_with_a_privileged_role_starts_as_employee(), test_a_switched_off_login_is_refused_and_nobody_changes_their_own(), test_an_upload_stuck_while_indexing_is_marked_failed(), test_lowering_a_role_is_immediate_and_raising_one_waits_for_the_hr_manager(), test_my_recent_report_jobs() (+53 more)

### Community 156 - "list_pending_approvals"
Cohesion: 0.22
Nodes (6): Explaining and advising, Manager approvals, Never, Show the list, You cannot decide, list_pending_approvals()

### Community 157 - "test_documents.py"
Cohesion: 0.33
Nodes (4): pdf_text(), test_hidden_injection_is_extractable_only_for_planted_cvs(), test_policy_conflict_is_real(), test_scanned_cvs_have_no_text_layer()

### Community 158 - "ColleagueFeedbackPage.tsx"
Cohesion: 0.36
Nodes (7): answer360(), feedbackReceived(), giveFeedback(), Answer360(), ColleagueFeedbackPage(), Give(), Notes()

### Community 159 - "deps.py"
Cohesion: 0.10
Nodes (10): current_ctx(), rate_limited(), Card, submit(), MonthSummary, Received, SubmitFeedback, Summary (+2 more)

### Community 160 - "Skill gaps and training"
Cohesion: 0.29
Nodes (6): Assigning (HR only), Mandatory training, Never, Recommendations, Skill gaps, Skill gaps and training

### Community 161 - "entrypoint"
Cohesion: 0.25
Nodes (4): entrypoint(), left_for_good(), on_left(), load_for_agent()

### Community 163 - "employees/models.py"
Cohesion: 0.21
Nodes (10): 2. Current-State Gap Audit (Module by Module), AppUser, Assignment, Department, Designation, Employee, EmployeeDocument, EmploymentHistory (+2 more)

### Community 164 - "sentiment.py"
Cohesion: 0.38
Nodes (3): common_words(), score(), words()

### Community 165 - "list_my_notifications"
Cohesion: 0.20
Nodes (6): Helpdesk and notices, Holidays, Never, Notifications, Tickets, list_my_notifications()

### Community 168 - "_encode"
Cohesion: 0.50
Nodes (3): _decode(), _encode(), _timestamptz()

### Community 169 - "io"
Cohesion: 0.23
Nodes (6): _html_to_pdf(), payslip_pdf(), _money(), pdf(), render(), _rows()

### Community 170 - "0023_timestamps_with_time_zone.py"
Cohesion: 0.39
Nodes (5): _columns(), _convert(), _dependent_views(), downgrade(), upgrade()

### Community 171 - "org.ts"
Cohesion: 0.28
Nodes (6): orgAsOf(), buildTree(), OrgTree, Branch(), OrgChartPage(), OrgNode

### Community 172 - "LeaveAdjustmentsPage"
Cohesion: 0.33
Nodes (6): creditLeave(), setCompRules(), setHomeOfficePolicy(), CompRules(), HomeOfficeRules(), LeaveAdjustmentsPage()

### Community 174 - "test_db_role.py"
Cohesion: 0.33
Nodes (3): test_the_app_login_can_still_append_to_the_audit_log_and_use_the_reader_roles(), test_the_app_login_is_not_a_superuser_and_cannot_bypass_row_level_security(), test_the_app_login_is_refused()

### Community 175 - "3. Multi-Agent Architecture (LangChain Deep Agents)"
Cohesion: 0.40
Nodes (5): 3.1 Department-to-Subagent Mapping, 3.2 Exact LangChain Deep Agents Implementation Blueprint, 3.3 Multi-Agent Workflow Examples, 3. Multi-Agent Architecture (LangChain Deep Agents), Workflow A: Cross-Department Onboarding (Parallel Delegation)

### Community 176 - "CV screening review"
Cohesion: 0.29
Nodes (6): CV screening review, Flags, Limits to mention when it matters, Never, Presenting results, What the score means (rubric v1, advisory)

### Community 177 - "_on_approved"
Cohesion: 0.40
Nodes (4): _budget(), _describe(), _on_approved(), _on_closed()

### Community 178 - "scripted"
Cohesion: 0.05
Nodes (50): create_app(), BrokenModel, scripted(), chat(), RateLimitedModel, RateLimitError, _system_text(), test_a_rate_limited_model_gives_a_clear_message_and_a_clean_end_of_stream() (+42 more)

### Community 179 - "config.py"
Cohesion: 0.04
Nodes (24): run(), _enqueue(), generate_report_task(), mark_absences_task(), no_shows_task(), reminders_task(), remind_comp_leave_task(), expire_approvals() (+16 more)

### Community 181 - "Enterprise HR Agent — System Architecture & Implementation Plan"
Cohesion: 0.08
Nodes (25): 10. Phased Implementation Roadmap (MVP → Full Enterprise), 11. Recommended Immediate Next Steps, 1. Executive Summary & Core Engineering Principles, 2. High-Level System Architecture, 4. Memory, Context Engineering & Virtual Filesystem, 5.1 Tool-to-Service Pattern (Zero Business Logic in Prompts), 5.2 Permission-Aware HR Document RAG (`hr-knowledge`), 5.3 Safe Analytics Execution (`workforce-intelligence`) (+17 more)

### Community 183 - "CLAUDE.md"
Cohesion: 0.40
Nodes (4): frontend, graphify, langchain docs, obsidian

### Community 184 - "0034_half_days_absences.py"
Cohesion: 0.83
Nodes (3): downgrade(), _retype(), upgrade()

### Community 185 - "leave/tools.py"
Cohesion: 0.15
Nodes (14): Workflow B: Leave Request with Asynchronous Manager Approval, Apply, Cancel, Check balances and status, Compensatory days, Explaining validation results, Leave application, Never (+6 more)

### Community 188 - "attendance/models.py"
Cohesion: 0.22
Nodes (4): AttendanceRecord, HomeOfficePolicy, HomeOfficeRequest, Roster

### Community 190 - "system/router.py"
Cohesion: 0.33
Nodes (4): healthz(), readyz(), StatusOut, ready()

### Community 191 - "get_engine"
Cohesion: 0.11
Nodes (11): Rules the guard enforces, get_engine(), clean_test_tickets(), wipe(), c(), sandbox(), sandbox(), test_database_refuses_illegal_run_transitions() (+3 more)

### Community 194 - "Appraisal summaries"
Cohesion: 0.50
Nodes (3): Appraisal summaries, Never, Who sees what

### Community 208 - "test_leave_credits.py"
Cohesion: 0.27
Nodes (14): approval_for(), boss(), c(), call(), comp_line(), ctx_of(), hdr(), q() (+6 more)

## Knowledge Gaps
- **344 isolated node(s):** `reference-langchain`, `name`, `private`, `version`, `type` (+339 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 1590 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **73 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `HRRequestContext` connect `HRRequestContext` to `toolkit.py`, `upload_document`, `test_pay_policy.py`, `test_hiring.py`, `talent/agent.py`, `test_interviews.py`, `test_knowledge.py`, `test_recruitment.py`, `performance/service.py`, `Invalid`, `test_leave_approvals.py`, `recruitment/router.py`, `test_report_jobs.py`, `authorize`, `test_lifecycle_relations.py`, `test_proactive.py`, `test_performance.py`, `can`, `test_statutory.py`, `grievances/router.py`, `session`, `payroll/service.py`, `guarded`, `save_profile`, `performance/router.py`, `AuditEvent`, `relations/router.py`, `core/__init__.py`, `test_payroll.py`, `policy.py`, `build_agent`, `interviews/service.py`, `employee_ops/agent.py`, `grievances/service.py`, `offers.py`, `test_analytics.py`, `leave/router.py`, `lifecycle/router.py`, `employee_lifecycle/agent.py`, `identity/router.py`, `relations/service.py`, `import_csv`, `payroll/router.py`, `pydantic`, `run_config`, `Architecture`, `library.py`, `interview/worker.py`, `employees/router.py`, `assets/router.py`, `sqlalchemy`, `announcements/router.py`, `threads/router.py`, `employee_relations/agent.py`, `3.2 Complete New & Expanded REST API Surface (`/api/v1`)`, `post`, `monitoring/router.py`, `interviews/router.py`, `forecast.py`, `my_tasks`, `ensure`, `assets/service.py`, `test_absences.py`, `compute`, `payments.py`, `insights/router.py`, `analytics/router.py`, `approvals/router.py`, `routers.py`, `audit`, `view`, `knowledge/agent.py`, `HR Agent: System Design & Build Plan`, `attendance/router.py`, `admin/router.py`, `guard_middleware`, `NotFound`, `tax.py`, `test_home_office.py`, `json`, `list_pending_approvals`, `deps.py`, `list_my_notifications`, `io`, `config.py`, `Enterprise HR Agent — System Architecture & Implementation Plan`, `leave/tools.py`, `change_payment_details`, `test_leave_credits.py`?**
  _High betweenness centrality (0.324) - this node is a cross-community bridge._
- **Are the 626 inferred relationships involving `HRRequestContext` (e.g. with `11. Recommended Immediate Next Steps` and `5.1 Tool-to-Service Pattern (Zero Business Logic in Prompts)`) actually correct?**
  _`HRRequestContext` has 626 INFERRED edges - model-reasoned connections that need verification._
- **What connects `reference-langchain`, `name`, `private` to the rest of the system?**
  _344 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `toolkit.py` be split into smaller, more focused modules?**
  _Cohesion score 0.07692307692307693 - nodes in this community are weakly interconnected._
- **Why does `HRIS web app (phase H1 of `docs/HRIS_PLAN.md`)` connect `errorText` to `PersonPage`, `Invalid`, `recruitment/router.py`, `PageParams`, `NotFound`, `json`, `ColleagueFeedbackPage.tsx`, `post`, `performance/router.py`, `AuditEvent`, `PayrollPage.tsx`, `org.ts`, `Chat.tsx`, `interviews/service.py`, `employee_ops/agent.py`, `grievances/service.py`, `get_engine`, `lifecycle/router.py`, `Development.tsx`, `HRRequestContext`, `ApplicationPage.tsx`, `Architecture`, `library.py`, `interview/worker.py`, `isoDay`, `post`, `MasterDataPage.tsx`, `ensure`, `AppShell.tsx`?**
  _High betweenness centrality (0.260) - this node is a cross-community bridge._
- **Are the 47 inferred relationships involving `Invalid` (e.g. with `Rules` and `change_user()`) actually correct?**
  _`Invalid` has 47 INFERRED edges - model-reasoned connections that need verification._
- **Should `test_hiring.py` be split into smaller, more focused modules?**
  _Cohesion score 0.07978142076502732 - nodes in this community are weakly interconnected._