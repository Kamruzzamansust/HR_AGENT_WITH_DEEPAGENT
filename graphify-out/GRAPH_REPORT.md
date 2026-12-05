# Graph Report - HR_AGENT  (2026-12-05)

## Corpus Check
- 600 files · ~393,633 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 21 file(s) not represented in the graph (top: (none) 9, .j2 5, .ini 1)

## Summary
- 6838 nodes · 22194 edges · 243 communities (186 shown, 57 thin omitted)
- Extraction: 92% EXTRACTED · 8% INFERRED · 0% AMBIGUOUS · INFERRED: 1790 edges (avg confidence: 0.94)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `bf0dd260`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- middleware.py
- MyReviewPage.tsx
- test_pay_policy.py
- test_hiring.py
- toolkit.py
- test_interviews.py
- test_knowledge.py
- test_recruitment.py
- propose_offboarding
- get
- test_leave_approvals.py
- recruitment/router.py
- AGENTS.md
- .mcp.json
- hr-agent
- test_report_jobs.py
- Invalid
- send
- minio
- HRIS plan: a traditional HRIS next to the HR agent
- test_lifecycle_relations.py
- api.ts
- current
- scripted
- test_proactive.py
- discipline/router.py
- seed/documents.py
- analytics/router.py
- authorize
- grievances/router.py
- post
- payroll/service.py
- Making the HR assistant voice-capable: full plan
- guarded
- post
- Chat.tsx
- charts.py
- slip.py
- performance/router.py
- Runner.tsx
- relations/router.py
- downloadProtected
- test_payroll.py
- close_plan
- safe_say
- policy.py
- monitoring/tasks.py
- SurveysPage.tsx
- db.py
- test_interview_flow.py
- session
- employee_ops/agent.py
- monthly
- test_discipline.py
- compute
- test_skills.py
- test_analytics.py
- sqlalchemy
- Job description writing
- InterviewJoin.tsx
- attendance/router.py
- compilerOptions
- asyncio
- hr_agent/worker.py
- lifecycle/router.py
- leave/router.py
- employee_lifecycle/agent.py
- HRRequestContext
- Base
- identity/router.py
- reports/service.py
- anomalies.py
- payroll/router.py
- package.json
- MasterDataPage.tsx
- pydantic
- interviews/service.py
- surveys/router.py
- retention/service.py
- test_benefits.py
- workforce_intelligence/agent.py
- services
- beat
- worker
- detectors.py
- threads/service.py
- KPI definitions
- AI interview agent: production plan
- x-hr-agent
- Settings
- config.py
- redis
- healthcheck
- Finding
- can
- AsyncSession
- get_engine
- grievances/service.py
- deps.py
- employee_relations/agent.py
- BenefitsPage.tsx
- pipeline.py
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
- 3. Multi-Agent Architecture (LangChain Deep Agents)
- employees/router.py
- test_hris_desk.py
- test_absences.py
- supervisor.py
- test_leave_credits.py
- benefits/service.py
- Flow
- knowledge/library.py
- CLAUDE.md
- now
- AppShell.tsx
- validate
- insights/router.py
- signatures/router.py
- build.py
- threads/router.py
- employees/schemas.py
- 3.2 Complete New & Expanded REST API Surface (`/api/v1`)
- AgentTrace
- current_ctx
- isoDay
- Architecture
- test_hris_relations_console.py
- observability.py
- DisciplinePage.tsx
- json
- NotAllowed
- HR Agent: System Design & Build Plan
- test_history.py
- Attendance help
- admin/router.py
- get_current_date
- test_benefit_plans.py
- mine
- list_my_notifications
- _mark
- update_user
- test_home_office.py
- re
- sql
- Reading monitor findings
- feedback.py
- shifts_on
- benefits/router.py
- list_pending_approvals
- test_hris_retention.py
- _describe
- sentiment.py
- test_documents.py
- edit
- test_hris_oidc.py
- conftest.py
- test_observability.py
- announcements/router.py
- interviews/router.py
- Interview planning
- Skill gaps and training
- _encode
- _on_approved
- Appraisal summaries
- collect
- assets/router.py
- test_hris_lifecycle_assets.py
- upload_document
- Card
- Enterprise HR Agent — System Architecture & Implementation Plan
- ImportRejected
- test_seed.py
- .clock
- annual_prorata
- templates.py
- forecast.py
- findings.py
- svc.sh
- login
- Entry
- expire_approvals
- 3. Scope: modules and capabilities
- _registry
- _describe
- _service_months
- _on_approved
- Complete HRIS + Agentic HR Platform — Extension Plan
- today
- test_surveys.py
- closed_months
- Transfers
- _row_values
- sse.py
- test_letters_signatures.py
- tool_output
- signatures/service.py

## God Nodes (most connected - your core abstractions)
1. `HRRequestContext` - 962 edges
2. `session()` - 352 edges
3. `authorize()` - 290 edges
4. `Invalid` - 286 edges
5. `errorText()` - 248 edges
6. `Conflict` - 246 edges
7. `NotFound` - 211 edges
8. `json()` - 173 edges
9. `humanize()` - 159 edges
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

## Communities (243 total, 57 thin omitted)

### Community 0 - "middleware.py"
Cohesion: 0.06
Nodes (19): 4. Memory & context engineering, HR letters, Never, Other letters, Steps, What you can produce, Do not, Example (+11 more)

### Community 1 - "MyReviewPage.tsx"
Cohesion: 0.17
Nodes (17): goalCheckin(), request360(), results360(), Answers(), Manage360(), My360(), Checkins(), EMPTY (+9 more)

### Community 2 - "test_pay_policy.py"
Cohesion: 0.18
Nodes (29): approve(), c(), call(), closed_leaver(), ctx_of(), hdr(), q(), record() (+21 more)

### Community 3 - "test_hiring.py"
Cohesion: 0.18
Nodes (25): an_interview_application(), apply_body(), approved_offer(), booked_interview(), c(), call(), code_of(), ctx_of() (+17 more)

### Community 4 - "toolkit.py"
Cohesion: 0.05
Nodes (24): Candidate decisions, Draft an email, Never, Propose a decision, Role limits, CV screening review, Flags, Limits to mention when it matters (+16 more)

### Community 5 - "test_interviews.py"
Cohesion: 0.17
Nodes (26): at(), bangla_on(), call(), code_of(), ctx_of(), invite(), q(), queued() (+18 more)

### Community 6 - "test_knowledge.py"
Cohesion: 0.16
Nodes (19): include_name(), run_migrations_online(), allowed_files(), clause_of(), conn(), ctx(), identities(), kb() (+11 more)

### Community 7 - "test_recruitment.py"
Cohesion: 0.10
Nodes (48): Controls and evidence, Known limits (reviewers must read), Recruitment screening: bias and fairness checklist (rubric v1), Sign-off, What the screening does, _app(), c(), call() (+40 more)

### Community 8 - "propose_offboarding"
Cohesion: 0.06
Nodes (34): count_held(), list_terminations(), offboarding_preview(), tasks(), workflow(), workflows(), _audit(), complete_task() (+26 more)

### Community 9 - "get"
Cohesion: 0.09
Nodes (25): 5. Data model additions (outline), loans(), discrepancies(), download_payment_file(), _file(), journal(), leave_encashment(), list_adjustments() (+17 more)

### Community 10 - "test_leave_approvals.py"
Cohesion: 0.11
Nodes (48): att_restore(), balance(), c(), call(), check(), ctx_of(), delegate_ops(), hdr() (+40 more)

### Community 11 - "recruitment/router.py"
Cohesion: 0.05
Nodes (54): read_capped(), apply(), confirm(), offer_info(), offer_respond(), add_candidate(), ai_interview(), application_detail() (+46 more)

### Community 15 - "test_report_jobs.py"
Cohesion: 0.11
Nodes (34): call(), ctx_of(), hdr(), job_row(), q(), queued(), sandbox(), test_a_job_that_lost_its_worker_reads_as_failed() (+26 more)

### Community 17 - "Invalid"
Cohesion: 0.04
Nodes (63): Conflict, Invalid, mine(), assign(), _audit(), list_assets(), _locked(), mine() (+55 more)

### Community 18 - "send"
Cohesion: 0.20
Nodes (7): link_for(), _mac(), make_code(), _render(), send(), _subject(), _template()

### Community 19 - "minio"
Cohesion: 0.22
Nodes (9): MINIO_ROOT_PASSWORD, MINIO_ROOT_USER, command, environment, image, ports, restart, volumes (+1 more)

### Community 20 - "HRIS plan: a traditional HRIS next to the HR agent"
Cohesion: 0.08
Nodes (25): 10. Delivery roadmap, 11. Decisions needed from you, 12. Risks, 13. Definition of done for a module, 14. First steps, 15. Reconciliation with `HRIS_EXTENSION_PLAN.md`, 1. Goal, 4.1 Backend (+17 more)

### Community 21 - "test_lifecycle_relations.py"
Cohesion: 0.05
Nodes (111): Forbidden, c(), call(), ctx_in(), ctx_of(), decide(), _default_type(), finish_all_tasks() (+103 more)

### Community 22 - "api.ts"
Cohesion: 0.01
Nodes (321): ackStatus(), activePips(), adjustments(), analyticsViews(), announcementDrafts(), announcements(), ApiError, application() (+313 more)

### Community 23 - "current"
Cohesion: 0.05
Nodes (31): withheld_until(), bonus_lines(), _check(), _latest(), _locked_until(), _on_approved(), _on_closed(), _pay() (+23 more)

### Community 24 - "scripted"
Cohesion: 0.04
Nodes (62): build_registry(), register_handlers(), create_app(), lifespan(), scripted(), tool_call(), c(), test_requires_token() (+54 more)

### Community 25 - "test_proactive.py"
Cohesion: 0.07
Nodes (59): c(), call(), codes(), ctx_of(), _expire(), hdr(), keys(), q() (+51 more)

### Community 26 - "discipline/router.py"
Cohesion: 0.14
Nodes (31): appeal(), assign(), charge(), close(), decide(), decide_appeal(), file_report(), hearing() (+23 more)

### Community 27 - "seed/documents.py"
Cohesion: 0.12
Nodes (11): cv_sections(), cvs(), employee_docs(), main(), pdf(), policies(), render_cv_docx(), render_cv_pdf() (+3 more)

### Community 28 - "analytics/router.py"
Cohesion: 0.24
Nodes (10): make_monthly_report(), query(), start_monthly_report_job(), ColumnOut, MonthlyRequest, QueryOut, QueryRequest, ReportJobOut (+2 more)

### Community 29 - "authorize"
Cohesion: 0.03
Nodes (99): Rules, NotFound, authorize(), delete(), get(), _path(), put(), retention_preview() (+91 more)

### Community 30 - "grievances/router.py"
Cohesion: 0.22
Nodes (15): acknowledge(), add_note(), reassign(), register(), status(), CaseFile, CaseOut, CaseStep (+7 more)

### Community 31 - "post"
Cohesion: 0.10
Nodes (15): calculate_bonus(), hand_off(), prepare(), propose_adjustment(), propose_pf_return(), propose_revision(), propose_settlement(), propose_wppf() (+7 more)

### Community 32 - "payroll/service.py"
Cohesion: 0.11
Nodes (27): Payroll and performance (Phase 6), approved_for(), absence_deduction(), monthly_tax(), net_pay(), _audit(), _bounds(), calculate() (+19 more)

### Community 33 - "Making the HR assistant voice-capable: full plan"
Cohesion: 0.10
Nodes (18): 3. How it fits what already exists, 0.1 Scope change (2026-11-29, after the first browser test), 0. Spike results (2026-11-29, fake data only), 10. Tests and evaluation, 11. Phases, 12. Risks, 13. Decisions needed from you, 14. Not verified (+10 more)

### Community 34 - "guarded"
Cohesion: 0.11
Nodes (23): 3.5 Tools per subagent (thin adapters → services), Steps, Never, Performance improvement plans, Proposing a change (HR executive), Reading, spec(), tools_for() (+15 more)

### Community 35 - "post"
Cohesion: 0.03
Nodes (82): acknowledgeGrievance(), acknowledgePolicy(), addCandidate(), answer360(), appealCase(), askLoan(), assignAsset(), base64() (+74 more)

### Community 36 - "Chat.tsx"
Cohesion: 0.13
Nodes (20): myTaxCertificatePath(), openProtected(), payslipPdfPath(), Chat(), friendly(), Props, Voice, ConfirmCard() (+12 more)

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
Cohesion: 0.06
Nodes (74): runReport(), Column, DataTable(), Drawer(), EmptyState(), PageHeader(), StatusBadge(), Tone (+66 more)

### Community 41 - "relations/router.py"
Cohesion: 0.23
Nodes (14): comment(), create(), update(), Comment, Commented, CommentIn, QueueRow, TeamMember (+6 more)

### Community 42 - "downloadProtected"
Cohesion: 0.14
Nodes (19): certificatePath(), downloadExport(), downloadProtected(), journalPath(), paymentFilePath(), payrollExportPath(), payrollStep(), requestPaymentFile() (+11 more)

### Community 43 - "test_payroll.py"
Cohesion: 0.15
Nodes (34): ask(), c(), call(), ctx_of(), employee_in_run(), hdr(), prepared(), q() (+26 more)

### Community 44 - "close_plan"
Cohesion: 0.10
Nodes (23): _activate(), close_plan(), _from_ym(), _lock(), month_lines(), _on_approved(), _on_closed(), _ym() (+15 more)

### Community 46 - "safe_say"
Cohesion: 0.14
Nodes (10): 1. What runs where, 2. Findings that shaped the design, 3. API contract (worker → GPU), 4. Configuration, 5. Operating it, 6. Verification, Bilingual AI interview (English / বাংলা), Decision (+2 more)

### Community 47 - "policy.py"
Cohesion: 0.06
Nodes (24): Analytics and reports (`modules/analytics`), counted(), pay(), at_version(), Claims, FestivalBonus, FileColumn, Gratuity (+16 more)

### Community 48 - "monitoring/tasks.py"
Cohesion: 0.10
Nodes (14): run(), mark_absences_task(), no_shows_task(), reminders_task(), send_invite_task(), policy_ack_reminders_task(), remind_comp_leave_task(), expire_approvals() (+6 more)

### Community 49 - "SurveysPage.tsx"
Cohesion: 0.14
Nodes (21): respondSurvey(), setSurveyState(), AllSurveys(), AnswerForm(), Answers, answersProblem(), buildAnswers(), KIND_LABEL (+13 more)

### Community 50 - "db.py"
Cohesion: 0.06
Nodes (13): DomainError, Expired, permissions_for(), View, _enqueue(), variant_of(), Handler, register() (+5 more)

### Community 51 - "test_interview_flow.py"
Cohesion: 0.09
Nodes (21): flow(), _Model, says(), test_a_dead_model_asks_for_a_repeat_a_few_times_and_then_stops_asking(), test_a_safe_lead_in_is_spoken_before_the_next_question(), test_an_unsafe_reply_is_not_spoken(), test_decide_returns_none_when_the_model_is_too_slow(), test_decide_sends_the_history_and_returns_the_decision() (+13 more)

### Community 52 - "session"
Cohesion: 0.05
Nodes (45): session(), ApprovalRequest, approval_detail(), mine(), pending(), close(), count_mine_pending(), count_pending() (+37 more)

### Community 53 - "employee_ops/agent.py"
Cohesion: 0.06
Nodes (31): Workflow B: Leave Request with Asynchronous Manager Approval, Apply, Cancel, Check balances and status, Compensatory days, Explaining validation results, Leave application, Never (+23 more)

### Community 54 - "monthly"
Cohesion: 0.12
Nodes (12): save_policy(), save_tax_profile(), save_tax_year(), fiscal_year(), annual(), monthly(), ProfileIn, Rebate (+4 more)

### Community 55 - "test_discipline.py"
Cohesion: 0.25
Nodes (22): c(), call(), charged_case(), code_of(), ctx_of(), hdr(), heard_case(), q() (+14 more)

### Community 56 - "compute"
Cohesion: 0.06
Nodes (27): balance(), _credits(), _describe(), _on_approved(), _on_closed(), _ready(), _year(), liability() (+19 more)

### Community 57 - "test_skills.py"
Cohesion: 0.10
Nodes (19): build_for_role(), test_the_assistant_tool_is_a_confirm_action_and_hidden_from_voice(), test_payroll_tools_by_role_and_nothing_that_runs_or_pays_payroll(), test_development_tools_by_role_and_nothing_that_decides(), test_compliance_monitoring_is_offered_to_hr_and_the_payroll_officer_only(), test_the_assistant_cannot_submit_feedback_or_change_a_finding(), parse(), Recording (+11 more)

### Community 58 - "test_analytics.py"
Cohesion: 0.07
Nodes (31): _force_limit(), GuardRejected, _table_name(), validate(), call(), _clock(), ctx_of(), hdr() (+23 more)

### Community 59 - "sqlalchemy"
Cohesion: 0.03
Nodes (53): upgrade(), upgrade(), downgrade(), upgrade(), downgrade(), upgrade(), upgrade(), upgrade() (+45 more)

### Community 60 - "Job description writing"
Cohesion: 0.29
Nodes (5): Job description layout, Content rules, Job description writing, Never, Steps

### Community 61 - "InterviewJoin.tsx"
Cohesion: 0.06
Nodes (50): careersApply(), careersConfirm(), interviewInfo(), interviewJoin(), offerInfo(), offerRespond(), publicPost(), Apply() (+42 more)

### Community 62 - "attendance/router.py"
Cohesion: 0.15
Nodes (22): HomeOfficeIn, HomeOfficePolicyIn, import_attendance(), OvertimeApproveIn, RosterIn, HomeOfficeCancelled, HomeOfficeMine, HomeOfficePolicyOut (+14 more)

### Community 63 - "compilerOptions"
Cohesion: 0.12
Nodes (15): compilerOptions, isolatedModules, jsx, lib, module, moduleResolution, noEmit, noFallthroughCasesInSwitch (+7 more)

### Community 64 - "asyncio"
Cohesion: 0.13
Nodes (11): decide(), converse(), agent_quiet(), _sub(), is_speech(), run(), _on_track(), quiet_for() (+3 more)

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
Nodes (139): HRRequestContext, allowed_views(), describe(), recent(), run(), status(), generate(), open_file() (+131 more)

### Community 70 - "Base"
Cohesion: 0.03
Nodes (98): 2. Current-State Gap Audit (Module by Module), Base, fk(), HrTable, ReportJob, Announcement, Asset, AssetAssignment (+90 more)

### Community 71 - "identity/router.py"
Cohesion: 0.18
Nodes (11): issue_token(), auth_config(), dev_token(), me(), oidc_token(), AuthConfig, DevLogin, MeOut (+3 more)

### Community 72 - "reports/service.py"
Cohesion: 0.06
Nodes (34): balances_report(), _leave_balances(), Report, delete(), download(), library(), my_exports(), saved() (+26 more)

### Community 73 - "anomalies.py"
Cohesion: 0.19
Nodes (10): baseline(), duplicate_bank_account(), late_pattern(), _outliers(), overtime_outlier(), pay_jump(), payroll_after_exit(), _people() (+2 more)

### Community 74 - "payroll/router.py"
Cohesion: 0.09
Nodes (53): AdjustmentIn, AdjustmentLine, AdjustmentProposed, AdjustmentRow, BonusIn, BonusLine, BonusOut, Deductions (+45 more)

### Community 75 - "package.json"
Cohesion: 0.06
Nodes (33): dependencies, livekit-client, react, react-dom, react-markdown, react-router-dom, remark-gfm, @tanstack/react-query (+25 more)

### Community 76 - "MasterDataPage.tsx"
Cohesion: 0.19
Nodes (18): addHoliday(), addSkill(), save(), saveDepartment(), saveDesignation(), saveShift(), Departments(), Dept (+10 more)

### Community 77 - "pydantic"
Cohesion: 0.21
Nodes (9): require_ack(), upload(), AckRequirement, AckStatus, IndexState, Letter, Pending, PolicyRow (+1 more)

### Community 78 - "interviews/service.py"
Cohesion: 0.06
Nodes (33): local(), Unavailable, configured(), send(), main(), add_turn(), build_questions(), _by_code() (+25 more)

### Community 79 - "surveys/router.py"
Cohesion: 0.27
Nodes (9): close_survey(), create(), open_survey(), respond(), AnswersIn, Question, QuestionIn, SurveyIn (+1 more)

### Community 80 - "retention/service.py"
Cohesion: 0.16
Nodes (7): _cutoff(), preview(), _purge(), _report_files_due(), Rule, run(), retention_task()

### Community 81 - "test_benefits.py"
Cohesion: 0.26
Nodes (23): boss(), c(), call(), ctx_of(), hdr(), pdf(), q(), run_line() (+15 more)

### Community 82 - "workforce_intelligence/agent.py"
Cohesion: 0.06
Nodes (25): 16. Build log: deviations from this plan (as built), Anonymous employee feedback, Never, Steps, Caveats to state when relevant, Generate, Monthly HR report, Never (+17 more)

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

### Community 87 - "threads/service.py"
Cohesion: 0.29
Nodes (4): Thread, list_for(), make_title(), record_message()

### Community 88 - "KPI definitions"
Cohesion: 0.50
Nodes (3): Comparing numbers, KPI definitions, Never

### Community 89 - "AI interview agent: production plan"
Cohesion: 0.11
Nodes (19): 0. What is built (2026-11-30), 10. Data model (new tables, schema `hr`, one Alembic migration), 11. Security and privacy, 12. Capacity and performance, 13. Testing, 14. Observability and operations, 15. Phased plan, 16. Decisions needed (+11 more)

### Community 90 - "x-hr-agent"
Cohesion: 0.25
Nodes (8): x-hr-agent, build, env_file, image, network_mode, restart, user, volumes

### Community 92 - "config.py"
Cohesion: 0.06
Nodes (19): configure(), make_async_engine(), entrypoint(), left_for_good(), on_left(), prewarm(), make_model(), identity_by_user_id() (+11 more)

### Community 93 - "redis"
Cohesion: 0.29
Nodes (7): depends_on, redis, worker, condition, condition, depends_on, depends_on

### Community 94 - "healthcheck"
Cohesion: 0.43
Nodes (7): interval, retries, start_period, test, timeout, healthcheck, healthcheck

### Community 95 - "Finding"
Cohesion: 0.23
Nodes (12): contract_expired_active(), daily_overtime(), _f(), leave_entitlement(), minimum_wage(), missing_documents(), probation_length(), safety_training() (+4 more)

### Community 96 - "can"
Cohesion: 0.10
Nodes (18): can(), announcements(), drafts(), list_drafts(), list_published(), _manager(), create(), insert() (+10 more)

### Community 97 - "AsyncSession"
Cohesion: 0.28
Nodes (8): _describe(), _fill(), _lock(), _on_closed(), _render(), _signed(), _tpl(), _values()

### Community 98 - "get_engine"
Cohesion: 0.10
Nodes (30): get_engine(), test_the_app_login_can_still_append_to_the_audit_log_and_use_the_reader_roles(), test_the_app_login_is_not_a_superuser_and_cannot_bypass_row_level_security(), test_the_app_login_is_refused(), test_a_revision_cannot_reach_into_a_validated_payroll_month(), clean_test_tickets(), wipe(), test_database_refuses_illegal_run_transitions() (+22 more)

### Community 99 - "grievances/service.py"
Cohesion: 0.08
Nodes (20): add_working_days(), case_file(), cases(), mine(), officers(), acknowledge(), add_note(), _audit() (+12 more)

### Community 100 - "deps.py"
Cohesion: 0.12
Nodes (9): rate_limited(), discovery(), exchange_code(), _issuer(), _jwks_client(), _signing_key(), TokenError, verify() (+1 more)

### Community 101 - "employee_relations/agent.py"
Cohesion: 0.05
Nodes (28): Announcements, Drafting (HR executives), Never, Reading, The HR manager, For HR officers, Grievance intake, If someone is in danger or being harmed now (+20 more)

### Community 102 - "BenefitsPage.tsx"
Cohesion: 0.05
Nodes (61): addDependant(), addPlan(), calculateBonus(), leavePlan(), proposeAdjustment(), proposeSettlement(), receiptPath(), verifyDependant() (+53 more)

### Community 103 - "pipeline.py"
Cohesion: 0.13
Nodes (17): _is_white(), _ocr(), parse_cv(), _parse_docx(), _parse_pdf(), ParsedCV, ParseError, _pdf_visible_and_hidden() (+9 more)

### Community 104 - "reports/router.py"
Cohesion: 0.20
Nodes (16): change_schedule(), export(), run(), save(), schedule(), update(), ExportIn, ExportOut (+8 more)

### Community 105 - "test_voice.py"
Cohesion: 0.11
Nodes (11): row(), test_a_person_who_left_cannot_start_a_voice_session(), test_identity_comes_from_the_database_not_from_the_caller(), test_session_never_guesses_ahead_and_cuts_turns_with_the_vad(), test_the_voice_graph_is_the_real_supervisor_and_answers(), test_the_voice_style_carries_today_and_the_rules(), test_tool_results_are_not_spoken(), test_voice_keeps_the_lookups_the_text_chat_has() (+3 more)

### Community 106 - "monitoring/router.py"
Cohesion: 0.25
Nodes (9): acknowledge(), findings(), overview(), run(), Acknowledge, Acknowledged, Finding, MonitorRow (+1 more)

### Community 107 - "errorText"
Cohesion: 0.04
Nodes (139): HRIS web app (phase H1 of `docs/HRIS_PLAN.md`), acknowledgeFinding(), commentTicket(), creditLeave(), policyPath(), raiseGrievance(), reindexPolicy(), retirePolicy() (+131 more)

### Community 108 - "Charts.tsx"
Cohesion: 0.27
Nodes (18): barPath(), chartValue(), clip(), labelIndices(), lineSegments(), nearestIndex(), niceTicks(), scaleLinear() (+10 more)

### Community 109 - "letters/router.py"
Cohesion: 0.21
Nodes (14): cancel(), draft(), file(), preview(), retire(), save_template(), starters(), LetterIn (+6 more)

### Community 110 - "LettersPage.tsx"
Cohesion: 0.15
Nodes (19): draftLetter(), letterPath(), previewLetter(), saveTemplate(), AllLetters(), blank, BUILT_IN, DraftLetter() (+11 more)

### Community 111 - "livekit"
Cohesion: 0.33
Nodes (6): command, image, ports, profiles, restart, livekit

### Community 112 - "approvals/router.py"
Cohesion: 0.35
Nodes (5): decide(), ApprovalView, DecideOut, DecideRequest, MyRequest

### Community 113 - "routers.py"
Cohesion: 0.14
Nodes (8): dashboard(), widgets(), Card, Widget, healthz(), readyz(), StatusOut, ready()

### Community 114 - "Headcount forecast"
Cohesion: 0.50
Nodes (3): Headcount forecast, Rules, Steps

### Community 115 - "3. Multi-Agent Architecture (LangChain Deep Agents)"
Cohesion: 0.40
Nodes (5): 3.1 Department-to-Subagent Mapping, 3.2 Exact LangChain Deep Agents Implementation Blueprint, 3.3 Multi-Agent Workflow Examples, 3. Multi-Agent Architecture (LangChain Deep Agents), Workflow A: Cross-Department Onboarding (Parallel Delegation)

### Community 116 - "employees/router.py"
Cohesion: 0.23
Nodes (12): add_department(), add_designation(), add_holiday(), add_shift(), add_skill(), create(), edit_department(), edit_designation() (+4 more)

### Community 117 - "test_hris_desk.py"
Cohesion: 0.16
Nodes (17): a_policy(), c(), emp(), test_a_policy_can_ask_readers_to_confirm_and_hr_sees_who_has_not(), test_a_ticket_thread_with_internal_notes_sla_and_reopening(), test_an_uploaded_version_is_indexed_then_replaces_the_old_one(), fake_enqueue(), test_announcement_drafts_wait_for_the_hr_manager() (+9 more)

### Community 118 - "test_absences.py"
Cohesion: 0.32
Nodes (11): c(), call(), code(), ctx_of(), q(), sandbox(), status(), test_a_work_day_with_nothing_recorded_is_absent_and_unpaid() (+3 more)

### Community 119 - "supervisor.py"
Cohesion: 0.16
Nodes (5): build_agent(), build_backend(), tools_for(), get_my_profile(), list_holidays()

### Community 120 - "test_leave_credits.py"
Cohesion: 0.27
Nodes (14): approval_for(), boss(), c(), call(), comp_line(), ctx_of(), hdr(), q() (+6 more)

### Community 121 - "benefits/service.py"
Cohesion: 0.07
Nodes (38): _describe(), _enrolment(), listing(), mine(), _plan(), plans(), windows(), all_plans() (+30 more)

### Community 122 - "Flow"
Cohesion: 0.23
Nodes (3): End, Flow, Say

### Community 123 - "knowledge/library.py"
Cohesion: 0.10
Nodes (16): aembed_query(), embed_passages(), embed_query(), _model(), chunk(), ingest(), read_lines(), _enqueue() (+8 more)

### Community 124 - "CLAUDE.md"
Cohesion: 0.40
Nodes (4): frontend, graphify, langchain docs, obsidian

### Community 125 - "now"
Cohesion: 0.05
Nodes (70): now(), encrypt(), _finish(), start(), _audience(), _check_audience(), _clean(), _describe() (+62 more)

### Community 126 - "AppShell.tsx"
Cohesion: 0.04
Nodes (77): 7. Phased Implementation Roadmap, 9. Immediate First Step (Phase H1 Kickoff Checklist), analyticsQuery(), startMonthlyReport(), Notifications(), csvCell(), saveCsv(), AnalyticsPage (+69 more)

### Community 127 - "validate"
Cohesion: 0.19
Nodes (13): is_work_day(), check(), counted_days(), _describe(), end_for_days(), fmt(), _holidays(), _lock_request() (+5 more)

### Community 128 - "insights/router.py"
Cohesion: 0.26
Nodes (8): headcount(), policy_conflicts(), Backtest, Conflict, Conflicts, Forecast, MonthForecast, Statement

### Community 129 - "signatures/router.py"
Cohesion: 0.27
Nodes (7): sign(), CodeSent, Evidence, SignatureOut, SignatureRow, Signed, SignIn

### Community 130 - "build.py"
Cohesion: 0.12
Nodes (12): backfill(), build(), add_req(), end_for_days(), is_work(), new_emp(), pend(), work_days() (+4 more)

### Community 131 - "threads/router.py"
Cohesion: 0.15
Nodes (19): agent_for(), create_thread(), list_threads(), post_message(), resume(), _sse(), thread_state(), ApproveDecision (+11 more)

### Community 132 - "employees/schemas.py"
Cohesion: 0.23
Nodes (13): Created, HolidayIn, JobOn, JobRecord, MasterData, MyRecord, NewEmployee, OrgNode (+5 more)

### Community 133 - "3.2 Complete New & Expanded REST API Surface (`/api/v1`)"
Cohesion: 0.17
Nodes (12): 3.2 Complete New & Expanded REST API Surface (`/api/v1`), A. Identity, Admin & Governance, B. Core HR, Directory & Org Structure (`modules/employees/router.py`), C. Leave Management (`modules/leave/router.py`), D. Attendance & Shifts (`modules/attendance/router.py`), E. Approvals (`modules/approvals/router.py` — extensions), F. Recruitment / Full ATS (`modules/recruitment/router.py` — extensions), G. Payroll & Compensation (`modules/payroll/router.py` — extensions) (+4 more)

### Community 135 - "current_ctx"
Cohesion: 0.19
Nodes (8): current_ctx(), identity_by_email(), submit(), MonthSummary, Received, SubmitFeedback, Summary, TopicSummary

### Community 136 - "isoDay"
Cohesion: 0.07
Nodes (47): approveOvertime(), askHomeOffice(), assignTraining(), calibrate(), claimCompDay(), createSurvey(), proposePip(), proposePromotion() (+39 more)

### Community 137 - "Architecture"
Cohesion: 0.13
Nodes (17): 8. Data model (schema `hr` unless noted), Add a background job, Add a new domain (example: payroll), Add a new specialist agent, Architecture, Commands, Layout, Lifecycle, relations and notifications (+9 more)

### Community 138 - "test_hris_relations_console.py"
Cohesion: 0.22
Nodes (12): c(), case(), emp(), test_an_hr_managers_own_grievance_is_not_in_their_queue_and_they_cannot_open_it(), test_only_the_hr_manager_reassigns_and_the_new_officer_can_work_it(), test_reassignment_refuses_the_complainant_the_same_officer_and_resolved_cases(), test_the_analytics_page_default_query_runs(), test_the_case_file_is_for_its_officer_and_the_hr_manager_and_notes_are_encrypted() (+4 more)

### Community 139 - "observability.py"
Cohesion: 0.16
Nodes (9): 9. After the interview, 2. Where we start (how text chat works today), 5. Identity and access (the security core), chat_ctx(), _client(), mask(), run_config(), tracer() (+1 more)

### Community 140 - "DisciplinePage.tsx"
Cohesion: 0.06
Nodes (41): caseStep(), noticePath(), openCase(), sendSignCode(), sign(), signaturePath(), kindLabel(), when() (+33 more)

### Community 141 - "json"
Cohesion: 0.12
Nodes (9): create_schema(), get_admin_engine(), _admin_dsn(), _langgraph_tables(), main(), book(), cleanup(), main() (+1 more)

### Community 142 - "NotAllowed"
Cohesion: 0.06
Nodes (48): blind_index(), check_key(), decrypt(), encrypt_existing(), fernet(), _keys(), mask(), NotAllowed (+40 more)

### Community 143 - "HR Agent: System Design & Build Plan"
Cohesion: 0.07
Nodes (28): 10. Reliability & cost, 11. Testing & evaluation, 12. Delivery roadmap, 13. Decisions needed before Phase 1, 14. Phase 0 checklist, 15. Changes vs `_antigravity_plan.md`, 1. Core principles, 3.1 Department → agent mapping (spec §4) (+20 more)

### Community 144 - "test_history.py"
Cohesion: 0.19
Nodes (17): c(), call(), ctx_of(), eid(), hdr(), in_tx(), q(), sandbox() (+9 more)

### Community 145 - "Attendance help"
Cohesion: 0.33
Nodes (5): Attendance help, Get the data, Never, Rules to explain (cite the policy through the knowledge specialist if asked for the source), Statuses

### Community 146 - "admin/router.py"
Cohesion: 0.11
Nodes (18): 2. System architecture, 2. Where we are today, Page, page_params(), PageParams, audit(), change_user(), create_user() (+10 more)

### Community 147 - "get_current_date"
Cohesion: 0.05
Nodes (34): Anomaly flags, How each flag is made, Never, Present it, Steps, Be careful with these points, Compliance findings, Never (+26 more)

### Community 148 - "test_benefit_plans.py"
Cohesion: 0.08
Nodes (31): check_key(), health(), lifespan(), load(), ready(), transcribe(), transcriptions(), _cell() (+23 more)

### Community 149 - "mine"
Cohesion: 0.16
Nodes (12): allocate(), available_for(), _comp_state(), _day_off(), _describe(), _lock(), mine(), _on_closed() (+4 more)

### Community 150 - "list_my_notifications"
Cohesion: 0.20
Nodes (6): Helpdesk and notices, Holidays, Never, Notifications, Tickets, list_my_notifications()

### Community 151 - "_mark"
Cohesion: 0.18
Nodes (11): holidays(), mark(), _mark(), recheck(), scheduled(), _describe(), _lock(), _on_approved() (+3 more)

### Community 152 - "update_user"
Cohesion: 0.19
Nodes (9): _audit(), audit_log(), _check_role(), create_user(), _describe(), _guard_last(), _on_closed(), _propose_role() (+1 more)

### Community 153 - "test_home_office.py"
Cohesion: 0.36
Nodes (10): c(), call(), ctx_of(), hdr(), q(), sandbox(), status(), test_ask_in_advance_capped_per_month_and_the_manager_approves() (+2 more)

### Community 154 - "re"
Cohesion: 0.12
Nodes (8): main(), _clean_name(), _evidence_text(), extract_facts(), Facts, Score, _skill_pattern(), summary()

### Community 155 - "sql"
Cohesion: 0.07
Nodes (43): sql(), as_employee(), as_role(), c(), cycle(), drop_cycle(), emp(), sandbox() (+35 more)

### Community 156 - "Reading monitor findings"
Cohesion: 0.50
Nodes (3): Never, Presenting, Reading monitor findings

### Community 157 - "feedback.py"
Cohesion: 0.27
Nodes (7): answer_360(), _audit(), _current(), _form(), give(), request_360(), results_360()

### Community 158 - "shifts_on"
Cohesion: 0.23
Nodes (6): _fmt(), mine(), shifts_on(), week(), my_roster(), roster_week()

### Community 159 - "benefits/router.py"
Cohesion: 0.11
Nodes (37): add_dependant(), add_plan(), ask_loan(), cancel_claim(), cancel_enrolment(), cancel_loan(), close_plan(), close_window() (+29 more)

### Community 160 - "list_pending_approvals"
Cohesion: 0.22
Nodes (6): Explaining and advising, Manager approvals, Never, Show the list, You cannot decide, list_pending_approvals()

### Community 161 - "test_hris_retention.py"
Cohesion: 0.24
Nodes (6): c(), old_records(), test_the_retention_page_is_for_the_audit_roles_and_shows_what_is_due(), test_with_removal_off_the_job_only_counts(), test_with_removal_on_expired_records_go_and_candidates_are_anonymised(), write()

### Community 162 - "_describe"
Cohesion: 0.28
Nodes (6): describe_terms(), _describe(), _lock_app(), _on_approved(), _on_closed(), _render()

### Community 163 - "sentiment.py"
Cohesion: 0.36
Nodes (4): common_words(), score(), words(), _block()

### Community 164 - "test_documents.py"
Cohesion: 0.33
Nodes (4): pdf_text(), test_hidden_injection_is_extractable_only_for_planted_cvs(), test_policy_conflict_is_real(), test_scanned_cvs_have_no_text_layer()

### Community 165 - "edit"
Cohesion: 0.25
Nodes (6): 8.1 Role-Based Access Control (RBAC Matrix), 8.2 Defense-in-Depth Controls, 8. Security, RBAC, Compliance & Governance, edit(), update_phone(), EmployeeChanges

### Community 166 - "test_hris_oidc.py"
Cohesion: 0.16
Nodes (4): c(), id_token(), idp(), token_endpoint()

### Community 168 - "test_observability.py"
Cohesion: 0.18
Nodes (3): _enable(), test_run_config_uses_masking_client_and_no_duplicate_tracer(), trace_off()

### Community 169 - "announcements/router.py"
Cohesion: 0.28
Nodes (6): draft(), publish(), AnnouncementIn, AnnouncementOut, Drafted, DraftRow

### Community 170 - "interviews/router.py"
Cohesion: 0.16
Nodes (14): 4. How the worker reaches the agent (two designs), check(), info(), join(), _limit(), CodeIn, InfoOut, JoinIn (+6 more)

### Community 171 - "Interview planning"
Cohesion: 0.25
Nodes (6): Question patterns by skill type, Book an interview, Interview planning, Never, Questions, Questions that must never be asked

### Community 172 - "Skill gaps and training"
Cohesion: 0.29
Nodes (6): Assigning (HR only), Mandatory training, Never, Recommendations, Skill gaps, Skill gaps and training

### Community 173 - "_encode"
Cohesion: 0.50
Nodes (3): _decode(), _encode(), _timestamptz()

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

### Community 181 - "Enterprise HR Agent — System Architecture & Implementation Plan"
Cohesion: 0.09
Nodes (22): 10. Phased Implementation Roadmap (MVP → Full Enterprise), 11. Recommended Immediate Next Steps, 1. Executive Summary & Core Engineering Principles, 2. High-Level System Architecture, 4. Memory, Context Engineering & Virtual Filesystem, 5.1 Tool-to-Service Pattern (Zero Business Logic in Prompts), 5.2 Permission-Aware HR Document RAG (`hr-knowledge`), 5.3 Safe Analytics Execution (`workforce-intelligence`) (+14 more)

### Community 183 - "test_seed.py"
Cohesion: 0.26
Nodes (11): one(), q(), test_all_roles_have_a_user(), test_headcount(), test_leave_balances_sane(), test_no_attendance_after_exit_or_before_join(), test_org_tree_is_valid(), test_payroll_arithmetic_and_planted_errors() (+3 more)

### Community 187 - "forecast.py"
Cohesion: 0.28
Nodes (4): _add_months(), backtest(), forecast_headcount(), project()

### Community 188 - "findings.py"
Cohesion: 0.16
Nodes (5): clauses(), Topic, value_in(), reconcile(), record()

### Community 191 - "login"
Cohesion: 0.04
Nodes (67): BrokenModel, ScriptedModel, chat(), login(), RateLimitedModel, RateLimitError, _system_text(), test_a_rate_limited_model_gives_a_clear_message_and_a_clean_end_of_stream() (+59 more)

### Community 194 - "3. Scope: modules and capabilities"
Cohesion: 0.18
Nodes (11): 3.10 Portals (how people see it), 3.1 Core HR (employee master and organisation), 3.2 Recruitment and onboarding (applicant tracking), 3.3 Time, attendance and leave, 3.4 Payroll and compensation, 3.5 Performance, goals and development, 3.6 Benefits, claims, loans and assets, 3.7 Employee relations and compliance (+3 more)

### Community 199 - "_on_approved"
Cohesion: 0.31
Nodes (6): _describe(), _members(), months_served(), _on_approved(), _on_closed(), _year()

### Community 202 - "Complete HRIS + Agentic HR Platform — Extension Plan"
Cohesion: 0.10
Nodes (13): 1. Strategic Architecture: One Core, Two Experiences, 3.1 Follow Existing `docs/ARCHITECTURE.md` Rules Strictly, 3. Backend Extension Architecture, 4. Database Schema Extensions (Migrations `0010`–`0013`), 5.1 Technology Choices (Minimal & Battle-Tested), 5.2 Unified App Shell Layout, 5.3 Frontend Folder Structure, 5.4 Role-Based Navigation Matrix (Driven by `GET /me -> permissions`) (+5 more)

### Community 207 - "today"
Cohesion: 0.04
Nodes (43): architecture, today(), parse_month(), list_holidays(), run(), _names(), purge_comments(), _screen() (+35 more)

### Community 208 - "test_surveys.py"
Cohesion: 0.28
Nodes (16): answer(), c(), call(), ctx_of(), ctx_row(), opened(), q(), sandbox() (+8 more)

### Community 209 - "closed_months"
Cohesion: 0.47
Nodes (3): closed_months(), closed_set(), is_closed()

### Community 210 - "Transfers"
Cohesion: 0.25
Nodes (7): After approval, Never, Steps, Track, Transfers, What does not change, What you need

### Community 212 - "sse.py"
Cohesion: 0.47
Nodes (3): event(), stream_events(), text_of()

### Community 213 - "test_letters_signatures.py"
Cohesion: 0.27
Nodes (22): c(), call(), code_of(), ctx_of(), hdr(), issue_warning(), latest_code(), name_of() (+14 more)

### Community 257 - "signatures/service.py"
Cohesion: 0.09
Nodes (22): set_requires_ack(), render(), _on_approved(), evidence(), file(), listing(), mine(), send_code() (+14 more)

## Knowledge Gaps
- **381 isolated node(s):** `reference-langchain`, `name`, `private`, `version`, `type` (+376 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 1786 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **57 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `HRRequestContext` connect `HRRequestContext` to `middleware.py`, `test_pay_policy.py`, `test_hiring.py`, `toolkit.py`, `test_interviews.py`, `test_knowledge.py`, `test_recruitment.py`, `propose_offboarding`, `get`, `test_leave_approvals.py`, `recruitment/router.py`, `test_report_jobs.py`, `Invalid`, `test_lifecycle_relations.py`, `current`, `test_proactive.py`, `discipline/router.py`, `analytics/router.py`, `authorize`, `grievances/router.py`, `post`, `payroll/service.py`, `guarded`, `slip.py`, `performance/router.py`, `relations/router.py`, `test_payroll.py`, `close_plan`, `policy.py`, `db.py`, `session`, `employee_ops/agent.py`, `monthly`, `test_discipline.py`, `compute`, `test_analytics.py`, `attendance/router.py`, `asyncio`, `lifecycle/router.py`, `leave/router.py`, `employee_lifecycle/agent.py`, `identity/router.py`, `reports/service.py`, `payroll/router.py`, `pydantic`, `interviews/service.py`, `surveys/router.py`, `test_benefits.py`, `workforce_intelligence/agent.py`, `threads/service.py`, `config.py`, `can`, `get_engine`, `grievances/service.py`, `deps.py`, `employee_relations/agent.py`, `reports/router.py`, `monitoring/router.py`, `letters/router.py`, `approvals/router.py`, `routers.py`, `employees/router.py`, `test_absences.py`, `supervisor.py`, `test_leave_credits.py`, `benefits/service.py`, `knowledge/library.py`, `now`, `validate`, `insights/router.py`, `signatures/router.py`, `threads/router.py`, `current_ctx`, `Architecture`, `observability.py`, `json`, `NotAllowed`, `HR Agent: System Design & Build Plan`, `test_history.py`, `admin/router.py`, `get_current_date`, `test_benefit_plans.py`, `mine`, `list_my_notifications`, `update_user`, `test_home_office.py`, `feedback.py`, `shifts_on`, `benefits/router.py`, `list_pending_approvals`, `edit`, `announcements/router.py`, `interviews/router.py`, `collect`, `assets/router.py`, `upload_document`, `Enterprise HR Agent — System Architecture & Implementation Plan`, `forecast.py`, `findings.py`, `Complete HRIS + Agentic HR Platform — Extension Plan`, `today`, `test_surveys.py`, `test_letters_signatures.py`, `signatures/service.py`?**
  _High betweenness centrality (0.305) - this node is a cross-community bridge._
- **Are the 829 inferred relationships involving `HRRequestContext` (e.g. with `11. Recommended Immediate Next Steps` and `5.1 Tool-to-Service Pattern (Zero Business Logic in Prompts)`) actually correct?**
  _`HRRequestContext` has 829 INFERRED edges - model-reasoned connections that need verification._
- **What connects `reference-langchain`, `name`, `private` to the rest of the system?**
  _381 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `middleware.py` be split into smaller, more focused modules?**
  _Cohesion score 0.06341463414634146 - nodes in this community are weakly interconnected._
- **Why does `HRIS web app (phase H1 of `docs/HRIS_PLAN.md`)` connect `errorText` to `MyReviewPage.tsx`, `signatures/service.py`, `isoDay`, `Architecture`, `get`, `recruitment/router.py`, `json`, `NotAllowed`, `admin/router.py`, `mine`, `api.ts`, `current`, `analytics/router.py`, `authorize`, `feedback.py`, `post`, `Chat.tsx`, `performance/router.py`, `close_plan`, `session`, `employee_ops/agent.py`, `lifecycle/router.py`, `HRRequestContext`, `reports/service.py`, `MasterDataPage.tsx`, `interviews/service.py`, `today`, `config.py`, `can`, `get_engine`, `grievances/service.py`, `pipeline.py`, `LettersPage.tsx`, `now`, `AppShell.tsx`?**
  _High betweenness centrality (0.264) - this node is a cross-community bridge._
- **Are the 5 inferred relationships involving `authorize()` (e.g. with `architecture` and `Rules`) actually correct?**
  _`authorize()` has 5 INFERRED edges - model-reasoned connections that need verification._
- **Should `toolkit.py` be split into smaller, more focused modules?**
  _Cohesion score 0.05478750640040963 - nodes in this community are weakly interconnected._