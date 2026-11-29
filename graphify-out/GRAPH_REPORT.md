# Graph Report - HR_AGENT  (2026-11-29)

## Corpus Check
- 281 files · ~132,126 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 11 file(s) not represented in the graph (top: (none) 7, .ini 1, .css 1)

## Summary
- 2516 nodes · 7231 edges · 118 communities (109 shown, 9 thin omitted)
- Extraction: 91% EXTRACTED · 9% INFERRED · 0% AMBIGUOUS · INFERRED: 656 edges (avg confidence: 0.93)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- AgentTrace
- typing
- Enterprise HR Agent — System Architecture & Implementation Plan
- HR Agent: System Design & Build Plan
- recruitment/tools.py
- scripted
- documents.py
- test_recruitment.py
- test_leave_approvals.py
- test_knowledge.py
- package.json
- CLAUDE.md
- AGENTS.md
- .mcp.json
- hr-agent
- test_report_jobs.py
- supervisor.py
- hr_agent/models.py
- minio
- main.py
- grievances/service.py
- api.ts
- recruitment/router.py
- leave/service.py
- test_proactive.py
- test_skills.py
- test_performance.py
- parse.py
- 3. Multi-agent design
- test_lifecycle_relations.py
- 5. Data-heavy components
- payroll/service.py
- session
- guarded
- create_app
- payroll/router.py
- charts.py
- deps.py
- grievances/tools.py
- test_security_hitl.py
- get_engine
- Architecture
- Invalid
- performance/service.py
- 7. FastAPI backend
- payroll/tools.py
- leave/tools.py
- forecast.py
- grievances/router.py
- get_current_date
- HRRequestContext
- middleware.py
- create_hr_ticket
- tool_call
- list_pending_approvals
- test_analytics.py
- sqlalchemy
- Job description writing
- deps.py
- get_workflow_status
- compilerOptions
- get_my_attendance_summary
- get_report_status
- lifecycle/router.py
- types.ts
- lifecycle/tools.py
- lifecycle/service.py
- approvals/service.py
- employee_lifecycle/agent.py
- CV screening review
- 5. Tooling, Domain Services & Permission-Aware RAG
- analytics/router.py
- publish_direct
- draft_announcement
- notifications/router.py
- routers.py
- approvals/router.py
- post_message
- get_current_date
- compliance_monitoring/agent.py
- services
- beat
- worker
- Finding
- system/router.py
- KPI definitions
- Offboarding
- x-hr-agent
- config.py
- Transfers
- redis
- healthcheck
- Payroll
- ingest.py
- Chat.tsx
- monitoring/tasks.py
- Helpdesk and notices
- search_hr_documents
- performance/router.py
- 3. Multi-Agent Architecture (LangChain Deep Agents)
- 8. Security, RBAC, Compliance & Governance
- Performance improvement plans
- 6. Security, RBAC & compliance
- monitoring/rules.py
- db.py
- findings.py
- sql_guard.py
- Headcount forecast
- Markdown.tsx
- Skill gaps and training
- sentiment.py
- scripts
- Appraisal summaries
- 6. FastAPI Backend Architecture

## God Nodes (most connected - your core abstractions)
1. `HRRequestContext` - 322 edges
2. `session()` - 96 edges
3. `Invalid` - 77 edges
4. `authorize()` - 71 edges
5. `get_engine()` - 69 edges
6. `scripted()` - 67 edges
7. `Base` - 66 edges
8. `create_app()` - 63 edges
9. `guarded()` - 63 edges
10. `Conflict` - 59 edges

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

## Communities (118 total, 9 thin omitted)

### Community 0 - "AgentTrace"
Cohesion: 0.08
Nodes (12): _client(), mask(), tracer(), AgentTrace, _short(), event(), stream_events(), text_of() (+4 more)

### Community 1 - "typing"
Cohesion: 0.19
Nodes (4): SubmitFeedback, acknowledge(), run(), Acknowledge

### Community 2 - "Enterprise HR Agent — System Architecture & Implementation Plan"
Cohesion: 0.14
Nodes (14): 10. Phased Implementation Roadmap (MVP → Full Enterprise), 11. Recommended Immediate Next Steps, 1. Executive Summary & Core Engineering Principles, 2. High-Level System Architecture, 4. Memory, Context Engineering & Virtual Filesystem, 7. PostgreSQL Data Model & Entity Relationships, 9.1 Observability, 9.2 Testing Strategy (+6 more)

### Community 3 - "HR Agent: System Design & Build Plan"
Cohesion: 0.18
Nodes (11): 10. Reliability & cost, 11. Testing & evaluation, 12. Delivery roadmap, 13. Decisions needed before Phase 1, 14. Phase 0 checklist, 15. Changes vs `_antigravity_plan.md`, 1. Core principles, 2. System architecture (+3 more)

### Community 4 - "recruitment/tools.py"
Cohesion: 0.10
Nodes (17): Candidate decisions, Draft an email, Never, Propose a decision, Role limits, Run a screening batch, spec(), tools_for() (+9 more)

### Community 5 - "scripted"
Cohesion: 0.16
Nodes (14): create_app(), chat(), me(), oidc(), test_algorithm_confusion_is_rejected(), test_bad_oidc_tokens_are_rejected(), test_daily_limit(), test_dev_tokens_only_work_when_enabled() (+6 more)

### Community 6 - "documents.py"
Cohesion: 0.06
Nodes (24): create_schema(), build(), add_req(), end_for_days(), is_work(), new_emp(), pend(), work_days() (+16 more)

### Community 7 - "test_recruitment.py"
Cohesion: 0.10
Nodes (48): Controls and evidence, Known limits (reviewers must read), Recruitment screening: bias and fairness checklist (rubric v1), Sign-off, What the screening does, _app(), c(), call() (+40 more)

### Community 8 - "test_leave_approvals.py"
Cohesion: 0.10
Nodes (49): att_restore(), balance(), c(), call(), check(), ctx_of(), delegate_ops(), hdr() (+41 more)

### Community 9 - "test_knowledge.py"
Cohesion: 0.07
Nodes (30): main(), configure(), _no_real_tracing(), allowed_files(), clause_of(), conn(), ctx(), identities() (+22 more)

### Community 10 - "package.json"
Cohesion: 0.14
Nodes (17): devDependencies, @types/react@^19.3.3, @types/react-dom@^19.3.0, typescript@^7.0.2, vite@^8.4.0, @vitejs/plugin-react@^6.3.0, vitest@^5.1.2, name (+9 more)

### Community 11 - "CLAUDE.md"
Cohesion: 0.40
Nodes (4): frontend, graphify, langchain docs, obsidian

### Community 15 - "test_report_jobs.py"
Cohesion: 0.17
Nodes (23): report(), c(), call(), ctx_of(), hdr(), job_row(), q(), queued() (+15 more)

### Community 17 - "supervisor.py"
Cohesion: 0.11
Nodes (12): build_for_role(), build_agent(), build_backend(), tools_for(), get_my_profile(), list_holidays(), test_payroll_tools_by_role_and_nothing_that_runs_or_pays_payroll(), test_development_tools_by_role_and_nothing_that_decides() (+4 more)

### Community 18 - "hr_agent/models.py"
Cohesion: 0.08
Nodes (43): Base, fk(), HrTable, ReportJob, Announcement, AttendanceRecord, AppUser, Department (+35 more)

### Community 19 - "minio"
Cohesion: 0.22
Nodes (9): MINIO_ROOT_PASSWORD, MINIO_ROOT_USER, command, environment, image, ports, restart, volumes (+1 more)

### Community 20 - "main.py"
Cohesion: 0.11
Nodes (5): build_registry(), register_handlers(), _domain(), lifespan(), make_model()

### Community 21 - "grievances/service.py"
Cohesion: 0.17
Nodes (11): AuditEvent, acknowledge(), _add_working_days(), _audit(), list_cases(), my_cases(), _officer_case(), _pick_officer() (+3 more)

### Community 22 - "api.ts"
Cohesion: 0.20
Nodes (17): ApiError, createThread(), devLogin(), getToken(), json(), listThreads(), markAllRead(), me() (+9 more)

### Community 23 - "recruitment/router.py"
Cohesion: 0.26
Nodes (8): shortlist(), start_screening(), ApplicationDetail, ApplicationRow, BatchStatus, ScreeningStarted, Shortlist, ShortlistOut

### Community 24 - "leave/service.py"
Cohesion: 0.22
Nodes (11): is_work_day(), check(), counted_days(), _describe(), end_for_days(), _holidays(), _lock_request(), _on_approved() (+3 more)

### Community 25 - "test_proactive.py"
Cohesion: 0.07
Nodes (59): c(), call(), codes(), ctx_of(), _expire(), hdr(), keys(), q() (+51 more)

### Community 26 - "test_skills.py"
Cohesion: 0.09
Nodes (15): make_title(), ScriptedModel, Recording, Recording, parse(), Recording, run_delegation(), skill_files() (+7 more)

### Community 27 - "test_performance.py"
Cohesion: 0.13
Nodes (47): Forbidden, ask(), c(), call(), code_of(), ctx_of(), decide(), hdr() (+39 more)

### Community 28 - "parse.py"
Cohesion: 0.07
Nodes (27): _is_white(), _ocr(), parse_cv(), _parse_docx(), _parse_pdf(), ParsedCV, ParseError, _pdf_visible_and_hidden() (+19 more)

### Community 29 - "3. Multi-agent design"
Cohesion: 0.33
Nodes (6): 3.1 Department → agent mapping (spec §4), 3.2 Role-scoped agent builds, 3.3 Approval engine (the central control), 3.4 Implementation blueprint, 3.6 Model strategy, 3. Multi-agent design

### Community 30 - "test_lifecycle_relations.py"
Cohesion: 0.15
Nodes (45): c(), call(), ctx_in(), ctx_of(), decide(), finish_all_tasks(), hdr(), make_employee() (+37 more)

### Community 31 - "5. Data-heavy components"
Cohesion: 0.40
Nodes (5): 5.1 HR document RAG (`hr-knowledge`), 5.2 CV screening (`talent-acquisition`), 5.3 Analytics (`workforce-intelligence`), 5.4 Proactive operations (Celery Beat), 5. Data-heavy components

### Community 32 - "payroll/service.py"
Cohesion: 0.10
Nodes (28): Payroll and performance (Phase 6), absence_deduction(), monthly_tax(), net_pay(), overtime_pay(), split_gross(), _audit(), _bounds() (+20 more)

### Community 33 - "session"
Cohesion: 0.06
Nodes (29): architecture, session(), authorize(), list_published(), import_csv(), ImportRejected, _row_values(), summary() (+21 more)

### Community 34 - "guarded"
Cohesion: 0.13
Nodes (19): 3.5 Tools per subagent (thin adapters → services), Steps, spec(), tools_for(), guarded(), analyze_skill_gaps(), assign_training(), _day() (+11 more)

### Community 35 - "create_app"
Cohesion: 0.13
Nodes (21): BrokenModel, scripted(), chat(), login(), RateLimitedModel, RateLimitError, sql(), _system_text() (+13 more)

### Community 36 - "payroll/router.py"
Cohesion: 0.12
Nodes (18): _html_to_pdf(), hand_off(), prepare(), reopen(), submit(), validate(), Deductions, Discrepancy (+10 more)

### Community 37 - "charts.py"
Cohesion: 0.13
Nodes (18): _c(), _clip(), columns(), _css(), _finish(), fmt_int(), fmt_money(), fmt_pct() (+10 more)

### Community 38 - "deps.py"
Cohesion: 0.16
Nodes (10): issue_token(), _jwks_client(), _signing_key(), TokenError, verify(), dev_token(), me(), DevLogin (+2 more)

### Community 39 - "grievances/tools.py"
Cohesion: 0.11
Nodes (14): For HR officers, Grievance intake, If someone is in danger or being harmed now, If they start telling you what happened, Never, Opening, Status, Steps (+6 more)

### Community 40 - "test_security_hitl.py"
Cohesion: 0.15
Nodes (14): clean_test_artifacts(), wipe(), delegate(), login(), stream(), test_hitl_resume_persists_across_app_restart(), test_model_call_limit_caps_runaway_loop(), test_pii_guard_blocks_sensitive_writes_to_memory() (+6 more)

### Community 41 - "get_engine"
Cohesion: 0.16
Nodes (36): get_engine(), ask(), c(), call(), ctx_of(), employee_in_run(), hdr(), prepared() (+28 more)

### Community 42 - "Architecture"
Cohesion: 0.11
Nodes (14): Anonymous employee feedback, Never, Steps, Add a background job, Add a new domain (example: payroll), Add a new specialist agent, Analytics and reports (`modules/analytics`), Architecture (+6 more)

### Community 43 - "Invalid"
Cohesion: 0.13
Nodes (26): Rules, DomainError, Invalid, NotFound, Unavailable, acknowledge(), app_ref(), cand_ref() (+18 more)

### Community 46 - "performance/service.py"
Cohesion: 0.09
Nodes (26): today(), NotAllowed, appraisal_history(), appraisal_summary(), assign_training(), _audit(), _cycle_key(), _describe() (+18 more)

### Community 47 - "7. FastAPI backend"
Cohesion: 0.40
Nodes (5): 7.1 Endpoints (`/api/v1`), 7.2 SSE event contract, 7.3 Lifespan, 7.4 Project structure, 7. FastAPI backend

### Community 48 - "payroll/tools.py"
Cohesion: 0.16
Nodes (9): Payroll officer: checking a month, spec(), tools_for(), calculate_payroll_preview(), estimate_final_settlement(), find_payroll_discrepancies(), get_payroll_run_status(), get_salary_slip() (+1 more)

### Community 49 - "leave/tools.py"
Cohesion: 0.13
Nodes (16): 3.3 Multi-Agent Workflow Examples, Workflow A: Cross-Department Onboarding (Parallel Delegation), Workflow B: Leave Request with Asynchronous Manager Approval, Apply, Cancel, Check balances and status, Explaining validation results, Leave application (+8 more)

### Community 50 - "forecast.py"
Cohesion: 0.16
Nodes (7): clauses(), Topic, value_in(), _add_months(), backtest(), forecast_headcount(), project()

### Community 51 - "grievances/router.py"
Cohesion: 0.33
Nodes (7): acknowledge(), register(), status(), CaseOut, RegisteredOut, RegisterRequest, StatusRequest

### Community 52 - "get_current_date"
Cohesion: 0.25
Nodes (6): Question patterns by skill type, Book an interview, Interview planning, Never, Questions, Questions that must never be asked

### Community 53 - "HRRequestContext"
Cohesion: 0.05
Nodes (65): Report jobs and the web UI, HRRequestContext, allowed_views(), describe(), _finish(), run(), start(), status() (+57 more)

### Community 54 - "middleware.py"
Cohesion: 0.08
Nodes (11): 4. Memory & context engineering, AuditMiddleware, _contains_sensitive_data(), guard_middleware(), PIIGuardMiddleware, SubagentNameMiddleware, spec(), spec() (+3 more)

### Community 55 - "create_hr_ticket"
Cohesion: 0.18
Nodes (7): After, Do not open a ticket for, HR tickets, Open a ticket when, Writing it, create_hr_ticket(), list_my_tickets()

### Community 56 - "tool_call"
Cohesion: 0.17
Nodes (12): tool_call(), clean_test_tickets(), wipe(), delegate(), login(), stream(), test_policy_search_runs_as_the_callers_role_through_the_agent(), test_rejected_ticket_is_never_created() (+4 more)

### Community 57 - "list_pending_approvals"
Cohesion: 0.18
Nodes (6): Explaining and advising, Manager approvals, Never, Show the list, You cannot decide, list_pending_approvals()

### Community 58 - "test_analytics.py"
Cohesion: 0.10
Nodes (28): c(), call(), _clock(), ctx_of(), hdr(), q(), stream(), test_a_slow_query_is_cancelled_by_the_timeout() (+20 more)

### Community 59 - "sqlalchemy"
Cohesion: 0.08
Nodes (12): include_name(), run_migrations_online(), upgrade(), upgrade(), downgrade(), upgrade(), downgrade(), upgrade() (+4 more)

### Community 60 - "Job description writing"
Cohesion: 0.29
Nodes (5): Job description layout, Content rules, Job description writing, Never, Steps

### Community 61 - "deps.py"
Cohesion: 0.09
Nodes (7): chat_ctx(), current_ctx(), rate_limited(), check(), import_attendance(), ImportOut, identity_by_email()

### Community 62 - "get_workflow_status"
Cohesion: 0.22
Nodes (8): Before you start, Never, Onboarding, Report progress, Start it, The checklist (tasks and owners), When it completes, get_workflow_status()

### Community 63 - "compilerOptions"
Cohesion: 0.12
Nodes (15): compilerOptions, isolatedModules, jsx, lib, module, moduleResolution, noEmit, noFallthroughCasesInSwitch (+7 more)

### Community 64 - "get_my_attendance_summary"
Cohesion: 0.20
Nodes (6): Attendance help, Get the data, Never, Rules to explain (cite the policy through the knowledge specialist if asked for the source), Statuses, get_my_attendance_summary()

### Community 65 - "get_report_status"
Cohesion: 0.11
Nodes (17): 16. Build log: deviations from this plan (as built), Caveats to state when relevant, Generate, Monthly HR report, Never, Present it in chat, What the report contains, Choosing the view (+9 more)

### Community 66 - "lifecycle/router.py"
Cohesion: 0.30
Nodes (10): complete_task(), start_onboarding(), CompleteOut, CompleteTask, OffboardingPreview, OnboardingStarted, StartOnboarding, TaskOut (+2 more)

### Community 67 - "types.ts"
Cohesion: 0.24
Nodes (9): App(), Login(), ChatMessage, Me, Notice, Role, ThreadItem, ThreadState (+1 more)

### Community 68 - "lifecycle/tools.py"
Cohesion: 0.26
Nodes (6): _day(), _j(), list_workflows(), preview_offboarding(), propose_offboarding(), propose_transfer()

### Community 69 - "lifecycle/service.py"
Cohesion: 0.15
Nodes (20): Conflict, _audit(), complete_task(), _complete_workflow(), _create(), _describe(), _employee(), _my_dept_code() (+12 more)

### Community 70 - "approvals/service.py"
Cohesion: 0.18
Nodes (13): Expired, ApprovalRequest, close(), create(), decide(), _decide(), expire_overdue(), Handler (+5 more)

### Community 71 - "employee_lifecycle/agent.py"
Cohesion: 0.31
Nodes (3): spec(), tools_for(), start_onboarding()

### Community 72 - "CV screening review"
Cohesion: 0.29
Nodes (6): CV screening review, Flags, Limits to mention when it matters, Never, Presenting results, What the score means (rubric v1, advisory)

### Community 73 - "5. Tooling, Domain Services & Permission-Aware RAG"
Cohesion: 0.50
Nodes (4): 5.1 Tool-to-Service Pattern (Zero Business Logic in Prompts), 5.2 Permission-Aware HR Document RAG (`hr-knowledge`), 5.3 Safe Analytics Execution (`workforce-intelligence`), 5. Tooling, Domain Services & Permission-Aware RAG

### Community 74 - "analytics/router.py"
Cohesion: 0.27
Nodes (10): make_monthly_report(), query(), start_monthly_report_job(), ColumnOut, MonthlyRequest, QueryOut, QueryRequest, ReportJobOut (+2 more)

### Community 75 - "publish_direct"
Cohesion: 0.29
Nodes (8): _audience(), _check_audience(), _clean(), _describe(), draft(), _on_approved(), _on_closed(), publish_direct()

### Community 76 - "draft_announcement"
Cohesion: 0.20
Nodes (7): Announcements, Drafting (HR executives), Never, Reading, The HR manager, draft_announcement(), list_announcements()

### Community 77 - "notifications/router.py"
Cohesion: 0.50
Nodes (4): mark_read(), MarkRead, NotificationOut, ReadOut

### Community 78 - "routers.py"
Cohesion: 0.20
Nodes (3): publish(), AnnouncementIn, AnnouncementOut

### Community 79 - "approvals/router.py"
Cohesion: 0.36
Nodes (4): decide(), ApprovalView, DecideOut, DecideRequest

### Community 80 - "post_message"
Cohesion: 0.14
Nodes (20): agent_for(), run_config(), create_thread(), post_message(), resume(), _sse(), thread_state(), ApproveDecision (+12 more)

### Community 81 - "get_current_date"
Cohesion: 0.18
Nodes (8): Eligibility (checked by the system, not by you), Never, Privacy, Promotion proposals, Steps, Who can propose, What you need, get_current_date()

### Community 82 - "compliance_monitoring/agent.py"
Cohesion: 0.08
Nodes (20): Anomaly flags, How each flag is made, Never, Present it, Steps, Be careful with these points, Compliance findings, Never (+12 more)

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

### Community 87 - "system/router.py"
Cohesion: 0.36
Nodes (4): healthz(), readyz(), StatusOut, ready()

### Community 88 - "KPI definitions"
Cohesion: 0.50
Nodes (3): Comparing numbers, KPI definitions, Never

### Community 89 - "Offboarding"
Cohesion: 0.29
Nodes (6): After approval, Money, Never, Offboarding, Steps, Track

### Community 90 - "x-hr-agent"
Cohesion: 0.25
Nodes (8): x-hr-agent, build, env_file, image, network_mode, restart, user, volumes

### Community 92 - "Transfers"
Cohesion: 0.29
Nodes (6): After approval, Never, Steps, Track, Transfers, What does not change

### Community 93 - "redis"
Cohesion: 0.29
Nodes (7): depends_on, redis, worker, condition, condition, depends_on, depends_on

### Community 94 - "healthcheck"
Cohesion: 0.43
Nodes (7): interval, retries, start_period, test, timeout, healthcheck, healthcheck

### Community 95 - "Payroll"
Cohesion: 0.33
Nodes (5): HR manager, Never, Payroll, Salary slips (everyone), Settlement estimates (payroll officer)

### Community 96 - "ingest.py"
Cohesion: 0.13
Nodes (9): aembed_query(), embed_passages(), embed_query(), _model(), chunk(), ingest(), read_lines(), RagChunk (+1 more)

### Community 97 - "Chat.tsx"
Cohesion: 0.26
Nodes (10): Chat(), friendly(), Props, ConfirmCard(), Props, toChatMessages(), actionRequests(), parseSSE() (+2 more)

### Community 98 - "monitoring/tasks.py"
Cohesion: 0.11
Nodes (8): run(), generate_report_task(), expire_approvals(), monthly_digest(), purge_feedback(), run_anomalies(), run_compliance(), run_monitor()

### Community 99 - "Helpdesk and notices"
Cohesion: 0.20
Nodes (6): Helpdesk and notices, Holidays, Never, Notifications, Tickets, list_my_notifications()

### Community 100 - "search_hr_documents"
Cohesion: 0.11
Nodes (13): HR letters, Never, Other letters, Steps, What you can produce, Do not, Example, Method (+5 more)

### Community 101 - "performance/router.py"
Cohesion: 0.29
Nodes (8): assign(), propose_pip(), propose_promotion(), update_record(), AssignTraining, ProposePipUpdate, ProposePromotion, UpdateTraining

### Community 103 - "3. Multi-Agent Architecture (LangChain Deep Agents)"
Cohesion: 0.67
Nodes (3): 3.1 Department-to-Subagent Mapping, 3.2 Exact LangChain Deep Agents Implementation Blueprint, 3. Multi-Agent Architecture (LangChain Deep Agents)

### Community 104 - "8. Security, RBAC, Compliance & Governance"
Cohesion: 0.67
Nodes (3): 8.1 Role-Based Access Control (RBAC Matrix), 8.2 Defense-in-Depth Controls, 8. Security, RBAC, Compliance & Governance

### Community 105 - "Performance improvement plans"
Cohesion: 0.40
Nodes (4): Never, Performance improvement plans, Proposing a change (HR executive), Reading

### Community 106 - "6. Security, RBAC & compliance"
Cohesion: 0.67
Nodes (3): 6.1 RBAC matrix (spec §8), 6.2 Controls, 6. Security, RBAC & compliance

### Community 108 - "db.py"
Cohesion: 0.05
Nodes (13): View, _enqueue(), _add_months(), collect(), _q(), variant_of(), _jsonable(), _parse_dt() (+5 more)

### Community 110 - "findings.py"
Cohesion: 0.29
Nodes (3): apply_effects(), reconcile(), record()

### Community 113 - "sql_guard.py"
Cohesion: 0.21
Nodes (4): _force_limit(), GuardRejected, _table_name(), validate()

### Community 114 - "Headcount forecast"
Cohesion: 0.50
Nodes (3): Headcount forecast, Rules, Steps

### Community 116 - "Markdown.tsx"
Cohesion: 0.22
Nodes (10): dependencies, react@^19.3.1, react-dom@^19.3.1, react-markdown@^10.1.0, remark-gfm@^4.0.1, openProtected(), Markdown(), react-dom (+2 more)

### Community 120 - "Skill gaps and training"
Cohesion: 0.29
Nodes (6): Assigning (HR only), Mandatory training, Never, Recommendations, Skill gaps, Skill gaps and training

### Community 121 - "sentiment.py"
Cohesion: 0.38
Nodes (3): common_words(), score(), words()

### Community 126 - "scripts"
Cohesion: 0.33
Nodes (6): scripts, build, dev, preview, test, typecheck

### Community 131 - "Appraisal summaries"
Cohesion: 0.50
Nodes (3): Appraisal summaries, Never, Who sees what

### Community 136 - "6. FastAPI Backend Architecture"
Cohesion: 0.50
Nodes (4): 6.1 Repository & Module Structure, 6.2 FastAPI Lifespan & SSE Streaming Pattern, 6.3 Proactive HR Operations (Celery Beat), 6. FastAPI Backend Architecture

## Knowledge Gaps
- **1 isolated node(s):** `hr-agent`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 819 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **9 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `HRRequestContext` connect `HRRequestContext` to `typing`, `Enterprise HR Agent — System Architecture & Implementation Plan`, `HR Agent: System Design & Build Plan`, `recruitment/tools.py`, `test_recruitment.py`, `test_leave_approvals.py`, `test_knowledge.py`, `test_report_jobs.py`, `supervisor.py`, `grievances/service.py`, `recruitment/router.py`, `leave/service.py`, `test_proactive.py`, `test_performance.py`, `test_lifecycle_relations.py`, `payroll/service.py`, `session`, `guarded`, `payroll/router.py`, `deps.py`, `grievances/tools.py`, `get_engine`, `Architecture`, `Invalid`, `performance/service.py`, `payroll/tools.py`, `leave/tools.py`, `forecast.py`, `grievances/router.py`, `middleware.py`, `create_hr_ticket`, `list_pending_approvals`, `test_analytics.py`, `sqlalchemy`, `deps.py`, `get_workflow_status`, `get_my_attendance_summary`, `get_report_status`, `lifecycle/router.py`, `lifecycle/tools.py`, `lifecycle/service.py`, `approvals/service.py`, `employee_lifecycle/agent.py`, `5. Tooling, Domain Services & Permission-Aware RAG`, `analytics/router.py`, `publish_direct`, `draft_announcement`, `notifications/router.py`, `routers.py`, `approvals/router.py`, `post_message`, `compliance_monitoring/agent.py`, `ingest.py`, `Helpdesk and notices`, `search_hr_documents`, `performance/router.py`, `db.py`?**
  _High betweenness centrality (0.300) - this node is a cross-community bridge._
- **Are the 248 inferred relationships involving `HRRequestContext` (e.g. with `11. Recommended Immediate Next Steps` and `5.1 Tool-to-Service Pattern (Zero Business Logic in Prompts)`) actually correct?**
  _`HRRequestContext` has 248 INFERRED edges - model-reasoned connections that need verification._
- **What connects `hr-agent` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `AgentTrace` be split into smaller, more focused modules?**
  _Cohesion score 0.07653061224489796 - nodes in this community are weakly interconnected._
- **Why does `get_workflow_status()` connect `get_workflow_status` to `guarded`, `lifecycle/tools.py`, `employee_lifecycle/agent.py`, `HRRequestContext`, `Offboarding`, `Transfers`?**
  _High betweenness centrality (0.024) - this node is a cross-community bridge._
- **Are the 27 inferred relationships involving `Invalid` (e.g. with `Rules` and `test_a_slow_query_is_cancelled_by_the_timeout()`) actually correct?**
  _`Invalid` has 27 INFERRED edges - model-reasoned connections that need verification._
- **Should `Enterprise HR Agent — System Architecture & Implementation Plan` be split into smaller, more focused modules?**
  _Cohesion score 0.14285714285714285 - nodes in this community are weakly interconnected._