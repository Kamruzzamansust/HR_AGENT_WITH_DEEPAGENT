# Graph Report - HR_AGENT  (2026-12-04)

## Corpus Check
- 528 files · ~332,054 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 21 file(s) not represented in the graph (top: (none) 9, .j2 5, .ini 1)

## Summary
- 5892 nodes · 18586 edges · 244 communities (176 shown, 68 thin omitted)
- Extraction: 92% EXTRACTED · 8% INFERRED · 0% AMBIGUOUS · INFERRED: 1483 edges (avg confidence: 0.94)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `5115f08f`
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
- today
- NotFound
- get_engine
- recruitment/router.py
- AGENTS.md
- .mcp.json
- hr-agent
- test_report_jobs.py
- Conflict
- MyReviewPage.tsx
- minio
- HRIS plan: a traditional HRIS next to the HR agent
- test_lifecycle_relations.py
- api.ts
- _row_values
- tool_call
- test_proactive.py
- current
- test_performance.py
- now
- payroll/router.py
- grievances/router.py
- monthly
- payroll/service.py
- Making the HR assistant voice-capable: full plan
- guarded
- post
- test_development.py
- charts.py
- re
- performance/router.py
- can
- relations/router.py
- PayrollPage.tsx
- compliance.py
- test_payroll.py
- Flow
- policy.py
- jobs.py
- AuditEvent
- statutory.py
- test_interview_flow.py
- post
- employee_ops/agent.py
- hr_agent/models.py
- oidc.ts
- Base
- test_skills.py
- test_analytics.py
- typing
- Job description writing
- Chat.tsx
- attendance/router.py
- compilerOptions
- interview/worker.py
- interviews/service.py
- lifecycle/router.py
- leave/router.py
- employee_lifecycle/agent.py
- HRRequestContext
- payroll/models.py
- config.py
- Invalid
- import_csv
- payroll/schemas.py
- package.json
- anomalies.py
- pydantic
- run_config
- build_agent
- parse.py
- 3. Scope: modules and capabilities
- workforce_intelligence/agent.py
- services
- beat
- worker
- detectors.py
- library.py
- KPI definitions
- AI interview agent: production plan
- x-hr-agent
- Settings
- entrypoint
- redis
- healthcheck
- .clock
- employees/router.py
- sqlalchemy_orm
- sqlalchemy
- announcements/router.py
- threads/router.py
- employee_relations/agent.py
- RostersPage.tsx
- test_seed.py
- 3.2 Complete New & Expanded REST API Surface (`/api/v1`)
- HrTable
- monitoring/router.py
- public.py
- ingest.py
- main.py
- seed/documents.py
- livekit
- test_leave_credits.py
- sql_guard.py
- Headcount forecast
- validate
- Finding
- ApplicationPage.tsx
- test_absences.py
- claim
- NotAllowed
- submit
- server.py
- assets/service.py
- crypto.py
- humanize
- AppShell.tsx
- test_benefits.py
- insights/schemas.py
- report.py
- build
- post_message
- approvals/router.py
- test_observability.py
- AgentTrace
- test_voice.py
- errorText
- Architecture
- audit
- safe_say
- test_hris_admin.py
- subagents/__init__.py
- verification_letter
- HR Agent: System Design & Build Plan
- list_my_notifications
- save_profile
- admin/router.py
- guard_middleware
- PageParams
- feedback/schemas.py
- sse.py
- Attendance help
- counted
- pytest
- json
- login
- org.ts
- forecast_headcount
- update_user
- benefits/router.py
- Skill gaps and training
- 0002_knowledge_base.py
- attendance/models.py
- test_documents.py
- sentiment.py
- _on_approved
- 0023_timestamps_with_time_zone.py
- conftest.py
- lifecycle/models.py
- shifts_on
- CLAUDE.md
- conn
- GrievancesPage.tsx
- dbsetup.py
- read_capped
- get_current_date
- CV screening review
- _on_approved
- scripted
- grievances/models.py
- assets/models.py
- Enterprise HR Agent — System Architecture & Implementation Plan
- monitoring/models.py
- 0003_recruitment_screening.py
- submit_leave_request
- 0025_interview_language.py
- 0031_s1_assignments.py
- _encode
- svc.sh
- system/router.py
- test_hris_relations_console.py
- 0036_s3_dependants_claims_loans.py
- Reading monitor findings
- Appraisal summaries
- cv_path
- _describe
- 0034_half_days_absences.py
- 0006_payroll_lifecycle_and_performance.py
- expire_approvals
- _registry
- _describe
- test_history.py
- gratuity
- session
- 0017_policy_uploads_ticket_sla_and_comments.py
- 0035_home_office_payment_checks.py
- annual_prorata
- Entry
- _service_months
- _by_item

## God Nodes (most connected - your core abstractions)
1. `HRRequestContext` - 771 edges
2. `session()` - 282 edges
3. `authorize()` - 224 edges
4. `Invalid` - 223 edges
5. `errorText()` - 197 edges
6. `Conflict` - 196 edges
7. `NotFound` - 168 edges
8. `json()` - 145 edges
9. `AuditEvent` - 134 edges
10. `humanize()` - 133 edges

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

## Communities (244 total, 68 thin omitted)

### Community 1 - "upload_document"
Cohesion: 0.25
Nodes (3): job_on(), org_on(), upload_document()

### Community 2 - "test_pay_policy.py"
Cohesion: 0.18
Nodes (29): approve(), c(), call(), closed_leaver(), ctx_of(), hdr(), q(), record() (+21 more)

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

### Community 8 - "today"
Cohesion: 0.07
Nodes (30): today(), purge_comments(), appraisal_history(), appraisal_summary(), assign_training(), _audit(), _cycle_key(), _describe() (+22 more)

### Community 9 - "NotFound"
Cohesion: 0.06
Nodes (41): NotFound, delete(), get(), _path(), put(), remove_dependant(), download(), upload() (+33 more)

### Community 10 - "get_engine"
Cohesion: 0.11
Nodes (49): get_engine(), att_restore(), balance(), c(), call(), check(), ctx_of(), delegate_ops() (+41 more)

### Community 11 - "recruitment/router.py"
Cohesion: 0.09
Nodes (37): ai_interview(), change_vacancy(), feedback(), hire(), open_vacancy(), propose_decision(), schedule(), shortlist() (+29 more)

### Community 15 - "test_report_jobs.py"
Cohesion: 0.11
Nodes (34): call(), ctx_of(), hdr(), job_row(), q(), queued(), sandbox(), test_a_job_that_lost_its_worker_reads_as_failed() (+26 more)

### Community 17 - "Conflict"
Cohesion: 0.09
Nodes (28): Conflict, set_requires_ack(), require_ack(), _audit(), calibrate(), _check_dates(), close_cycle(), create_cycle() (+20 more)

### Community 18 - "MyReviewPage.tsx"
Cohesion: 0.07
Nodes (40): calibrate(), createCycle(), cycleDetail(), cycleStep(), deleteCycle(), goalCheckin(), goalCheckins(), managerGoals() (+32 more)

### Community 19 - "minio"
Cohesion: 0.22
Nodes (9): MINIO_ROOT_PASSWORD, MINIO_ROOT_USER, command, environment, image, ports, restart, volumes (+1 more)

### Community 20 - "HRIS plan: a traditional HRIS next to the HR agent"
Cohesion: 0.11
Nodes (18): 10. Delivery roadmap, 11. Decisions needed from you, 12. Risks, 13. Definition of done for a module, 14. First steps, 1. Goal, 5. Data model additions (outline), 6. Roles and permissions (+10 more)

### Community 21 - "test_lifecycle_relations.py"
Cohesion: 0.14
Nodes (49): c(), call(), ctx_in(), ctx_of(), decide(), _default_type(), finish_all_tasks(), hdr() (+41 more)

### Community 22 - "api.ts"
Cohesion: 0.02
Nodes (217): activePips(), analyticsViews(), announcementDrafts(), announcements(), appraisals(), appraisalSummary(), auditLog(), budgets() (+209 more)

### Community 24 - "tool_call"
Cohesion: 0.09
Nodes (31): tool_call(), clean_test_tickets(), wipe(), delegate(), login(), stream(), test_policy_search_runs_as_the_callers_role_through_the_agent(), test_rejected_ticket_is_never_created() (+23 more)

### Community 25 - "test_proactive.py"
Cohesion: 0.07
Nodes (59): c(), call(), codes(), ctx_of(), _expire(), hdr(), keys(), q() (+51 more)

### Community 26 - "current"
Cohesion: 0.04
Nodes (50): my_loans(), bonus_lines(), next_open_month(), _on_approved(), _on_closed(), propose(), _run_status(), _approver() (+42 more)

### Community 27 - "test_performance.py"
Cohesion: 0.08
Nodes (65): Forbidden, ask(), c(), call(), code_of(), ctx_of(), decide(), hdr() (+57 more)

### Community 28 - "now"
Cohesion: 0.04
Nodes (60): architecture, now(), _on_approved(), _on_closed(), _finish(), run(), start(), start_monthly_report_job() (+52 more)

### Community 29 - "payroll/router.py"
Cohesion: 0.12
Nodes (26): calculate_bonus(), discrepancies(), download_payment_file(), export(), _file(), journal(), leave_encashment(), list_adjustments() (+18 more)

### Community 30 - "grievances/router.py"
Cohesion: 0.22
Nodes (15): acknowledge(), add_note(), reassign(), register(), status(), CaseFile, CaseOut, CaseStep (+7 more)

### Community 31 - "monthly"
Cohesion: 0.11
Nodes (11): completed_years(), fiscal_year(), service_years(), annual(), category_of(), employed_months(), monthly(), Rebate (+3 more)

### Community 32 - "payroll/service.py"
Cohesion: 0.10
Nodes (29): Payroll and performance (Phase 6), approved_for(), absence_deduction(), monthly_tax(), net_pay(), _audit(), _bounds(), calculate() (+21 more)

### Community 33 - "Making the HR assistant voice-capable: full plan"
Cohesion: 0.10
Nodes (18): 3. How it fits what already exists, 0.1 Scope change (2026-11-29, after the first browser test), 0. Spike results (2026-11-29, fake data only), 10. Tests and evaluation, 11. Phases, 12. Risks, 13. Decisions needed from you, 14. Not verified (+10 more)

### Community 34 - "guarded"
Cohesion: 0.11
Nodes (23): 3.5 Tools per subagent (thin adapters → services), Steps, Never, Performance improvement plans, Proposing a change (HR executive), Reading, spec(), tools_for() (+15 more)

### Community 35 - "post"
Cohesion: 0.02
Nodes (106): HRIS web app (phase H1 of `docs/HRIS_PLAN.md`), acknowledgeGrievance(), acknowledgePolicy(), ackStatus(), addCandidate(), addDependant(), addHoliday(), addSkill() (+98 more)

### Community 36 - "test_development.py"
Cohesion: 0.23
Nodes (14): as_employee(), as_role(), c(), cycle(), drop_cycle(), emp(), sandbox(), test_360_answers_reach_the_person_without_names_and_only_from_three() (+6 more)

### Community 37 - "charts.py"
Cohesion: 0.13
Nodes (18): _c(), _clip(), columns(), _css(), _finish(), fmt_int(), fmt_money(), fmt_pct() (+10 more)

### Community 38 - "re"
Cohesion: 0.06
Nodes (23): blocked_by(), _clean_name(), stored_cv_key(), cv_on_disk(), engine(), _j(), record_result(), screen_application() (+15 more)

### Community 39 - "performance/router.py"
Cohesion: 0.06
Nodes (63): add_goal(), answer_360(), assign(), calibrate(), change_goal(), close_cycle(), create_cycle(), give_feedback() (+55 more)

### Community 40 - "can"
Cohesion: 0.06
Nodes (31): can(), announcements(), drafts(), list_drafts(), list_published(), _card(), directory(), insert() (+23 more)

### Community 41 - "relations/router.py"
Cohesion: 0.23
Nodes (14): comment(), create(), update(), Comment, Commented, CommentIn, QueueRow, TeamMember (+6 more)

### Community 42 - "PayrollPage.tsx"
Cohesion: 0.05
Nodes (53): downloadProtected(), journalPath(), leaveEncashment(), paymentFilePath(), paymentFiles(), payPolicyPreset(), payrollDiscrepancies(), payrollExportPath() (+45 more)

### Community 43 - "compliance.py"
Cohesion: 0.09
Nodes (8): clauses(), Topic, value_in(), TaskSpec, apply_effects(), reconcile(), record(), Rule

### Community 44 - "test_payroll.py"
Cohesion: 0.14
Nodes (35): ask(), call(), ctx_of(), employee_in_run(), hdr(), prepared(), q(), Recording (+27 more)

### Community 46 - "Flow"
Cohesion: 0.19
Nodes (5): 8. The interviewer agent, End, Flow, intro(), Say

### Community 47 - "policy.py"
Cohesion: 0.08
Nodes (19): Claims, FestivalBonus, FileColumn, Gratuity, GratuityTier, JournalAccounts, LeaveEncashment, Loans (+11 more)

### Community 48 - "jobs.py"
Cohesion: 0.05
Nodes (19): run(), _enqueue(), generate_report_task(), mark_absences_task(), apply_job_changes_task(), no_shows_task(), reminders_task(), send_invite_task() (+11 more)

### Community 49 - "AuditEvent"
Cohesion: 0.06
Nodes (30): set_policy(), AuditEvent, run(), case_file(), cases(), mine(), officers(), acknowledge() (+22 more)

### Community 50 - "statutory.py"
Cohesion: 0.10
Nodes (16): decrypt(), mask(), _describe_details(), at_version(), _money(), pdf(), render(), _rows() (+8 more)

### Community 51 - "test_interview_flow.py"
Cohesion: 0.09
Nodes (21): flow(), _Model, says(), test_a_dead_model_asks_for_a_repeat_a_few_times_and_then_stops_asking(), test_a_safe_lead_in_is_spoken_before_the_next_question(), test_an_unsafe_reply_is_not_spoken(), test_decide_returns_none_when_the_model_is_too_slow(), test_decide_sends_the_history_and_returns_the_decision() (+13 more)

### Community 52 - "post"
Cohesion: 0.07
Nodes (23): DetailsIn, change_payment_details(), hand_off(), prepare(), propose_adjustment(), propose_pf_return(), propose_revision(), propose_settlement() (+15 more)

### Community 53 - "employee_ops/agent.py"
Cohesion: 0.06
Nodes (26): Explaining and advising, Manager approvals, Never, Show the list, You cannot decide, Claims and loans, HR manager, Never (+18 more)

### Community 54 - "hr_agent/models.py"
Cohesion: 0.11
Nodes (15): AiInterview, AiInterviewTurn, ContinuousFeedback, DesignationSkill, EmployeeSkill, FeedbackRequest, Goal, PerformanceReview (+7 more)

### Community 55 - "oidc.ts"
Cohesion: 0.17
Nodes (17): authConfig, devLogin(), getToken(), me(), oidcSignIn(), request(), setToken(), signOut() (+9 more)

### Community 56 - "Base"
Cohesion: 0.12
Nodes (14): Base, LeaveBalance, LeaveCredit, LeavePolicy, LeaveRequest, GoalCheckin, Application, Candidate (+6 more)

### Community 57 - "test_skills.py"
Cohesion: 0.10
Nodes (14): ScriptedModel, Recording, tool_output(), parse(), Recording, run_delegation(), skill_files(), system_text() (+6 more)

### Community 58 - "test_analytics.py"
Cohesion: 0.10
Nodes (27): call(), _clock(), ctx_of(), hdr(), q(), stream(), test_a_slow_query_is_cancelled_by_the_timeout(), test_agent_runs_a_query_and_a_refused_query_does_not_crash_the_run() (+19 more)

### Community 59 - "typing"
Cohesion: 0.04
Nodes (21): upgrade(), downgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade() (+13 more)

### Community 60 - "Job description writing"
Cohesion: 0.29
Nodes (5): Job description layout, Content rules, Job description writing, Never, Steps

### Community 61 - "Chat.tsx"
Cohesion: 0.04
Nodes (68): ApiError, careersApply(), careersConfirm(), careersVacancies(), createThread(), interviewInfo(), interviewJoin(), listThreads() (+60 more)

### Community 62 - "attendance/router.py"
Cohesion: 0.16
Nodes (23): HomeOfficeIn, HomeOfficePolicyIn, OvertimeApproveIn, RosterIn, save_roster(), set_home_office_policy(), HomeOfficeCancelled, HomeOfficeMine (+15 more)

### Community 63 - "compilerOptions"
Cohesion: 0.12
Nodes (15): compilerOptions, isolatedModules, jsx, lib, module, moduleResolution, noEmit, noFallthroughCasesInSwitch (+7 more)

### Community 64 - "interview/worker.py"
Cohesion: 0.05
Nodes (23): main(), configure(), make_async_engine(), decide(), converse(), agent_quiet(), _sub(), main() (+15 more)

### Community 65 - "interviews/service.py"
Cohesion: 0.05
Nodes (43): local(), Unavailable, configured(), send(), add_turn(), build_questions(), _by_code(), _enqueue() (+35 more)

### Community 66 - "lifecycle/router.py"
Cohesion: 0.15
Nodes (22): complete_task(), propose_offboarding(), propose_transfer(), request_termination(), review_termination(), start_onboarding(), withdraw_termination(), CompleteOut (+14 more)

### Community 67 - "leave/router.py"
Cohesion: 0.16
Nodes (19): cancel(), check(), claim_comp_day(), credit_leave(), set_comp_rules(), submit(), Away, Balance (+11 more)

### Community 68 - "employee_lifecycle/agent.py"
Cohesion: 0.11
Nodes (18): Before you start, Never, Onboarding, Report progress, Start it, The checklist (tasks and owners), When it completes, spec() (+10 more)

### Community 69 - "HRRequestContext"
Cohesion: 0.02
Nodes (113): 16. Build log: deviations from this plan (as built), HRRequestContext, allowed_views(), describe(), View, recent(), status(), generate() (+105 more)

### Community 70 - "payroll/models.py"
Cohesion: 0.07
Nodes (16): FinalSettlement, Loan, PaymentDetail, PaymentFile, PayPolicy, PayrollAdjustment, PayrollRecord, PayrollRun (+8 more)

### Community 71 - "config.py"
Cohesion: 0.04
Nodes (36): current_ctx(), discovery(), exchange_code(), issue_token(), _issuer(), _jwks_client(), _signing_key(), TokenError (+28 more)

### Community 72 - "Invalid"
Cohesion: 0.07
Nodes (26): Invalid, add_holiday(), add_skill(), add_working_days(), _audit(), remove_holiday(), save_department(), save_designation() (+18 more)

### Community 73 - "import_csv"
Cohesion: 0.14
Nodes (9): holidays(), mark(), _mark(), recheck(), scheduled(), import_attendance(), import_csv(), ImportRejected (+1 more)

### Community 74 - "payroll/schemas.py"
Cohesion: 0.08
Nodes (45): AdjustmentLine, AdjustmentProposed, AdjustmentRow, BonusLine, BonusOut, Deductions, Discrepancy, DiscrepancyReport (+37 more)

### Community 75 - "package.json"
Cohesion: 0.06
Nodes (31): dependencies, livekit-client, react, react-dom, react-markdown, react-router-dom, remark-gfm, @tanstack/react-query (+23 more)

### Community 76 - "anomalies.py"
Cohesion: 0.19
Nodes (10): baseline(), duplicate_bank_account(), late_pattern(), _outliers(), overtime_outlier(), pay_jump(), payroll_after_exit(), _people() (+2 more)

### Community 77 - "pydantic"
Cohesion: 0.19
Nodes (9): upload(), AckRequirement, AckStatus, IndexState, Letter, Pending, PolicyRow, PolicyUpload (+1 more)

### Community 78 - "run_config"
Cohesion: 0.33
Nodes (5): 2. Where we start (how text chat works today), 5. Identity and access (the security core), chat_ctx(), run_config(), test_off_by_default_and_no_trace_object()

### Community 79 - "build_agent"
Cohesion: 0.15
Nodes (7): build_agent(), build_backend(), identity_by_user_id(), build_voice_graph(), voice_style(), context_for(), entrypoint()

### Community 80 - "parse.py"
Cohesion: 0.28
Nodes (9): _is_white(), _ocr(), parse_cv(), _parse_docx(), _parse_pdf(), ParsedCV, ParseError, _pdf_visible_and_hidden() (+1 more)

### Community 81 - "3. Scope: modules and capabilities"
Cohesion: 0.18
Nodes (11): 3.10 Portals (how people see it), 3.1 Core HR (employee master and organisation), 3.2 Recruitment and onboarding (applicant tracking), 3.3 Time, attendance and leave, 3.4 Payroll and compensation, 3.5 Performance, goals and development, 3.6 Benefits, claims, loans and assets, 3.7 Employee relations and compliance (+3 more)

### Community 82 - "workforce_intelligence/agent.py"
Cohesion: 0.06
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

### Community 87 - "library.py"
Cohesion: 0.10
Nodes (10): aembed_query(), embed_query(), _model(), _enqueue(), fail_stuck(), mark_failed(), _row(), search() (+2 more)

### Community 88 - "KPI definitions"
Cohesion: 0.50
Nodes (3): Comparing numbers, KPI definitions, Never

### Community 89 - "AI interview agent: production plan"
Cohesion: 0.08
Nodes (17): 0. What is built (2026-11-30), 10. Data model (new tables, schema `hr`, one Alembic migration), 11. Security and privacy, 12. Capacity and performance, 13. Testing, 14. Observability and operations, 15. Phased plan, 16. Decisions needed (+9 more)

### Community 90 - "x-hr-agent"
Cohesion: 0.25
Nodes (8): x-hr-agent, build, env_file, image, network_mode, restart, user, volumes

### Community 92 - "entrypoint"
Cohesion: 0.25
Nodes (4): entrypoint(), left_for_good(), on_left(), load_for_agent()

### Community 93 - "redis"
Cohesion: 0.29
Nodes (7): depends_on, redis, worker, condition, condition, depends_on, depends_on

### Community 94 - "healthcheck"
Cohesion: 0.43
Nodes (7): interval, retries, start_period, test, timeout, healthcheck, healthcheck

### Community 96 - "employees/router.py"
Cohesion: 0.11
Nodes (30): add_department(), add_designation(), add_holiday(), add_shift(), add_skill(), create(), edit(), edit_department() (+22 more)

### Community 97 - "sqlalchemy_orm"
Cohesion: 0.10
Nodes (9): fk(), ReportJob, Announcement, Claim, Dependant, Feedback, FeedbackReceipt, Notification (+1 more)

### Community 98 - "sqlalchemy"
Cohesion: 0.07
Nodes (16): downgrade(), upgrade(), DomainError, Expired, permissions_for(), _describe(), Handler, register() (+8 more)

### Community 99 - "announcements/router.py"
Cohesion: 0.32
Nodes (6): draft(), publish(), AnnouncementIn, AnnouncementOut, Drafted, DraftRow

### Community 100 - "threads/router.py"
Cohesion: 0.23
Nodes (11): create_thread(), ApproveDecision, ChatMessage, EditDecision, EditedAction, Message, RejectDecision, Resume (+3 more)

### Community 101 - "employee_relations/agent.py"
Cohesion: 0.08
Nodes (21): Announcements, Drafting (HR executives), Never, Reading, The HR manager, For HR officers, Grievance intake, If someone is in danger or being harmed now (+13 more)

### Community 102 - "RostersPage.tsx"
Cohesion: 0.14
Nodes (19): approveOvertime(), askHomeOffice(), attendanceMonth(), myRoster(), overtimeMonth(), rosterWeek(), saveRoster(), AttendancePage() (+11 more)

### Community 103 - "test_seed.py"
Cohesion: 0.26
Nodes (11): one(), q(), test_all_roles_have_a_user(), test_headcount(), test_leave_balances_sane(), test_no_attendance_after_exit_or_before_join(), test_org_tree_is_valid(), test_payroll_arithmetic_and_planted_errors() (+3 more)

### Community 104 - "3.2 Complete New & Expanded REST API Surface (`/api/v1`)"
Cohesion: 0.08
Nodes (24): 3.1 Follow Existing `docs/ARCHITECTURE.md` Rules Strictly, 3.2 Complete New & Expanded REST API Surface (`/api/v1`), 3. Backend Extension Architecture, 4. Database Schema Extensions (Migrations `0010`–`0013`), 5.1 Technology Choices (Minimal & Battle-Tested), 5.2 Unified App Shell Layout, 5.3 Frontend Folder Structure, 5.4 Role-Based Navigation Matrix (Driven by `GET /me -> permissions`) (+16 more)

### Community 105 - "HrTable"
Cohesion: 0.18
Nodes (13): 2. Current-State Gap Audit (Module by Module), HrTable, AppUser, Assignment, Department, Designation, Employee, EmployeeDocument (+5 more)

### Community 106 - "monitoring/router.py"
Cohesion: 0.33
Nodes (7): acknowledge(), run(), Acknowledge, Acknowledged, Finding, MonitorRow, RunResult

### Community 107 - "public.py"
Cohesion: 0.13
Nodes (14): 4. How the worker reaches the agent (two designs), check(), _limit(), apply(), _apply_limit(), confirm(), _ip(), _limit() (+6 more)

### Community 108 - "ingest.py"
Cohesion: 0.17
Nodes (8): embed_passages(), chunk(), ingest(), read_lines(), index_document(), PolicyAck, RagChunk, RagDocument

### Community 109 - "main.py"
Cohesion: 0.05
Nodes (15): register_handlers(), id_token(), idp(), token_endpoint(), old_records(), test_the_retention_page_is_for_the_audit_roles_and_shows_what_is_due(), test_with_removal_off_the_job_only_counts(), test_with_removal_on_expired_records_go_and_candidates_are_anonymised() (+7 more)

### Community 110 - "seed/documents.py"
Cohesion: 0.12
Nodes (11): cv_sections(), cvs(), employee_docs(), main(), pdf(), policies(), render_cv_docx(), render_cv_pdf() (+3 more)

### Community 111 - "livekit"
Cohesion: 0.33
Nodes (6): command, image, ports, profiles, restart, livekit

### Community 112 - "test_leave_credits.py"
Cohesion: 0.27
Nodes (14): approval_for(), boss(), c(), call(), comp_line(), ctx_of(), hdr(), q() (+6 more)

### Community 113 - "sql_guard.py"
Cohesion: 0.21
Nodes (4): _force_limit(), GuardRejected, _table_name(), validate()

### Community 114 - "Headcount forecast"
Cohesion: 0.50
Nodes (3): Headcount forecast, Rules, Steps

### Community 115 - "validate"
Cohesion: 0.19
Nodes (13): is_work_day(), check(), counted_days(), _describe(), end_for_days(), fmt(), _holidays(), _lock_request() (+5 more)

### Community 116 - "Finding"
Cohesion: 0.29
Nodes (11): contract_expired_active(), daily_overtime(), _f(), leave_entitlement(), minimum_wage(), missing_documents(), probation_length(), safety_training() (+3 more)

### Community 117 - "ApplicationPage.tsx"
Cohesion: 0.13
Nodes (21): application(), candidate(), cvPath(), hire(), inviteAiInterview(), offer(), proposeDecision(), scheduleInterview() (+13 more)

### Community 118 - "test_absences.py"
Cohesion: 0.32
Nodes (11): c(), call(), code(), ctx_of(), q(), sandbox(), status(), test_a_work_day_with_nothing_recorded_is_absent_and_unpaid() (+3 more)

### Community 119 - "claim"
Cohesion: 0.07
Nodes (25): ensure(), ensure_now(), allocate(), available_for(), claim(), _comp_state(), credit(), _day_off() (+17 more)

### Community 120 - "NotAllowed"
Cohesion: 0.09
Nodes (25): Rules, blind_index(), NotAllowed, approve(), _month(), team(), save(), scope() (+17 more)

### Community 121 - "submit"
Cohesion: 0.13
Nodes (21): claim_receipt(), dependants_to_verify(), list_claims(), list_loans(), my_benefits(), _ask(), _claim(), _dep() (+13 more)

### Community 122 - "server.py"
Cohesion: 0.16
Nodes (7): check_key(), health(), lifespan(), load(), ready(), transcribe(), transcriptions()

### Community 123 - "assets/service.py"
Cohesion: 0.25
Nodes (11): assets(), mine(), assign(), _audit(), list_assets(), _locked(), mine(), register() (+3 more)

### Community 124 - "crypto.py"
Cohesion: 0.22
Nodes (5): check_key(), encrypt(), encrypt_existing(), fernet(), _keys()

### Community 125 - "humanize"
Cohesion: 0.05
Nodes (63): acknowledgeFinding(), adjustments(), calculateBonus(), changeLogin(), claims(), createLogin(), decide(), feedbackSummary() (+55 more)

### Community 126 - "AppShell.tsx"
Cohesion: 0.05
Nodes (77): 7. Phased Implementation Roadmap, saveVacancy(), RECEIPT_TYPES, AnalyticsPage, AnnouncementsPage, ApplicationPage, ApprovalsPage, AppShell() (+69 more)

### Community 127 - "test_benefits.py"
Cohesion: 0.15
Nodes (31): assign(), register(), retire(), take_back(), AssetIn, AssetOut, AssignIn, Moved (+23 more)

### Community 128 - "insights/schemas.py"
Cohesion: 0.43
Nodes (6): Backtest, Conflict, Conflicts, Forecast, MonthForecast, Statement

### Community 129 - "report.py"
Cohesion: 0.13
Nodes (12): _add_months(), collect(), _q(), variant_of(), ColumnOut, MonthlyRequest, QueryOut, QueryRequest (+4 more)

### Community 130 - "build"
Cohesion: 0.14
Nodes (12): backfill(), build(), add_req(), end_for_days(), is_work(), new_emp(), pend(), work_days() (+4 more)

### Community 131 - "post_message"
Cohesion: 0.23
Nodes (9): agent_for(), rate_limited(), list_threads(), post_message(), resume(), _sse(), thread_state(), get_owned() (+1 more)

### Community 132 - "approvals/router.py"
Cohesion: 0.35
Nodes (5): decide(), ApprovalView, DecideOut, DecideRequest, MyRequest

### Community 133 - "test_observability.py"
Cohesion: 0.18
Nodes (3): _enable(), test_run_config_uses_masking_client_and_no_duplicate_tracer(), trace_off()

### Community 135 - "test_voice.py"
Cohesion: 0.07
Nodes (19): build_for_role(), test_the_assistant_tool_is_a_confirm_action_and_hidden_from_voice(), test_payroll_tools_by_role_and_nothing_that_runs_or_pays_payroll(), test_development_tools_by_role_and_nothing_that_decides(), test_compliance_monitoring_is_offered_to_hr_and_the_payroll_officer_only(), test_the_assistant_cannot_submit_feedback_or_change_a_finding(), test_every_subagent_has_a_skills_folder_with_skills(), test_specs_point_at_existing_skill_folders() (+11 more)

### Community 136 - "errorText"
Cohesion: 0.06
Nodes (69): assignTraining(), claimCompDay(), completeTraining(), creditLeave(), documentPath(), interviewFeedback(), mandatoryTraining(), proposePip() (+61 more)

### Community 137 - "Architecture"
Cohesion: 0.12
Nodes (17): 7. PostgreSQL Data Model & Entity Relationships, 9.1 Observability, 9.2 Testing Strategy, 9.3 Deployment Topology, 9. Observability, Testing & Deployment, Core Tables & Key Fields, 8. Data model (schema `hr` unless noted), Add a background job (+9 more)

### Community 138 - "audit"
Cohesion: 0.13
Nodes (12): 2. System architecture, 1. Strategic Architecture: One Core, Two Experiences, Core Principle: Zero Duplicated Business Logic, 15. Reconciliation with `HRIS_EXTENSION_PLAN.md`, 2. Where we are today, Adopted as written, Changed, with the reason, Open items in both plans (+4 more)

### Community 139 - "safe_say"
Cohesion: 0.16
Nodes (9): 1. What runs where, 2. Findings that shaped the design, 3. API contract (worker → GPU), 4. Configuration, 5. Operating it, 6. Verification, Bilingual AI interview (English / বাংলা), Decision (+1 more)

### Community 140 - "test_hris_admin.py"
Cohesion: 0.22
Nodes (11): c(), restore(), test_a_new_login_with_a_privileged_role_starts_as_employee(), test_a_switched_off_login_is_refused_and_nobody_changes_their_own(), test_an_upload_stuck_while_indexing_is_marked_failed(), test_lowering_a_role_is_immediate_and_raising_one_waits_for_the_hr_manager(), test_my_recent_report_jobs(), test_the_audit_log_is_for_the_hr_manager_and_the_sysadmin_and_reading_it_is_logged() (+3 more)

### Community 141 - "subagents/__init__.py"
Cohesion: 0.06
Nodes (20): HR letters, Never, Other letters, Steps, What you can produce, After, Do not open a ticket for, HR tickets (+12 more)

### Community 142 - "verification_letter"
Cohesion: 0.17
Nodes (7): employment_verification(), verification_letter(), list_documents(), acks(), document_file(), documents(), employment_verification()

### Community 143 - "HR Agent: System Design & Build Plan"
Cohesion: 0.07
Nodes (28): 10. Reliability & cost, 11. Testing & evaluation, 12. Delivery roadmap, 13. Decisions needed before Phase 1, 14. Phase 0 checklist, 15. Changes vs `_antigravity_plan.md`, 1. Core principles, 3.1 Department → agent mapping (spec §4) (+20 more)

### Community 144 - "list_my_notifications"
Cohesion: 0.20
Nodes (6): Helpdesk and notices, Holidays, Never, Notifications, Tickets, list_my_notifications()

### Community 145 - "save_profile"
Cohesion: 0.29
Nodes (8): save_tax_profile(), save_tax_year(), fiscal_months(), _audit(), ProfileIn, save_profile(), save_year(), TaxYearIn

### Community 146 - "admin/router.py"
Cohesion: 0.22
Nodes (11): change_user(), create_user(), AuditPage, AuditRow, RetentionRule, RetentionView, UserChange, UserIn (+3 more)

### Community 147 - "guard_middleware"
Cohesion: 0.05
Nodes (30): 4. Memory & context engineering, Anomaly flags, How each flag is made, Never, Present it, Steps, Be careful with these points, Compliance findings (+22 more)

### Community 148 - "PageParams"
Cohesion: 0.22
Nodes (7): 4.1 Backend, 4.2 Frontend, 4.3 How the agent and the HRIS fit together, 4. Architecture decisions, Page, page_params(), PageParams

### Community 149 - "feedback/schemas.py"
Cohesion: 0.48
Nodes (5): MonthSummary, Received, SubmitFeedback, Summary, TopicSummary

### Community 150 - "sse.py"
Cohesion: 0.47
Nodes (3): event(), stream_events(), text_of()

### Community 151 - "Attendance help"
Cohesion: 0.33
Nodes (5): Attendance help, Get the data, Never, Rules to explain (cite the policy through the knowledge specialist if asked for the source), Statuses

### Community 152 - "counted"
Cohesion: 0.22
Nodes (4): Analytics and reports (`modules/analytics`), counted(), pay(), Overtime

### Community 153 - "pytest"
Cohesion: 0.12
Nodes (13): test_the_app_login_can_still_append_to_the_audit_log_and_use_the_reader_roles(), test_the_app_login_is_not_a_superuser_and_cannot_bypass_row_level_security(), test_the_app_login_is_refused(), c(), call(), ctx_of(), hdr(), q() (+5 more)

### Community 154 - "json"
Cohesion: 0.07
Nodes (10): downgrade(), upgrade(), upgrade(), create_schema(), get_admin_engine(), book(), cleanup(), main() (+2 more)

### Community 155 - "login"
Cohesion: 0.04
Nodes (89): login(), sql(), c(), code_of(), next_open_month_start(), target(), test_a_revision_cannot_reach_into_a_validated_payroll_month(), test_a_revision_changes_pay_only_after_the_hr_manager_approves() (+81 more)

### Community 156 - "org.ts"
Cohesion: 0.28
Nodes (6): orgAsOf(), buildTree(), OrgTree, Branch(), OrgChartPage(), OrgNode

### Community 157 - "forecast_headcount"
Cohesion: 0.33
Nodes (4): _add_months(), backtest(), forecast_headcount(), project()

### Community 158 - "update_user"
Cohesion: 0.24
Nodes (7): _audit(), audit_log(), _check_role(), create_user(), _guard_last(), _propose_role(), update_user()

### Community 159 - "benefits/router.py"
Cohesion: 0.17
Nodes (18): add_dependant(), ask_loan(), cancel_claim(), cancel_loan(), submit_claim(), verify_dependant(), ClaimIn, ClaimOut (+10 more)

### Community 160 - "Skill gaps and training"
Cohesion: 0.29
Nodes (6): Assigning (HR only), Mandatory training, Never, Recommendations, Skill gaps, Skill gaps and training

### Community 162 - "attendance/models.py"
Cohesion: 0.22
Nodes (4): AttendanceRecord, HomeOfficePolicy, HomeOfficeRequest, Roster

### Community 163 - "test_documents.py"
Cohesion: 0.33
Nodes (4): pdf_text(), test_hidden_injection_is_extractable_only_for_planted_cvs(), test_policy_conflict_is_real(), test_scanned_cvs_have_no_text_layer()

### Community 164 - "sentiment.py"
Cohesion: 0.38
Nodes (3): common_words(), score(), words()

### Community 165 - "_on_approved"
Cohesion: 0.39
Nodes (6): _describe(), _lock(), _on_approved(), _on_closed(), policy(), _work_days()

### Community 166 - "0023_timestamps_with_time_zone.py"
Cohesion: 0.39
Nodes (5): _columns(), _convert(), _dependent_views(), downgrade(), upgrade()

### Community 168 - "lifecycle/models.py"
Cohesion: 0.29
Nodes (3): HrTask, Termination, Workflow

### Community 169 - "shifts_on"
Cohesion: 0.16
Nodes (8): _fmt(), mine(), shifts_on(), week(), my_roster(), roster_week(), closed_months(), is_closed()

### Community 170 - "CLAUDE.md"
Cohesion: 0.40
Nodes (4): frontend, graphify, langchain docs, obsidian

### Community 171 - "conn"
Cohesion: 0.40
Nodes (4): include_name(), run_migrations_online(), conn(), kb()

### Community 172 - "GrievancesPage.tsx"
Cohesion: 0.36
Nodes (8): grievanceCases(), raiseGrievance(), Cases(), CATEGORIES, GrievancesPage(), Mine(), Raise(), Table()

### Community 173 - "dbsetup.py"
Cohesion: 0.33
Nodes (3): _admin_dsn(), _langgraph_tables(), main()

### Community 175 - "get_current_date"
Cohesion: 0.06
Nodes (26): Eligibility (checked by the system, not by you), Never, Privacy, Promotion proposals, Steps, Who can propose, After approval, Money (+18 more)

### Community 176 - "CV screening review"
Cohesion: 0.29
Nodes (6): CV screening review, Flags, Limits to mention when it matters, Never, Presenting results, What the score means (rubric v1, advisory)

### Community 177 - "_on_approved"
Cohesion: 0.40
Nodes (4): _budget(), _describe(), _on_approved(), _on_closed()

### Community 178 - "scripted"
Cohesion: 0.05
Nodes (56): build_registry(), create_app(), lifespan(), BrokenModel, scripted(), c(), chat(), RateLimitedModel (+48 more)

### Community 181 - "Enterprise HR Agent — System Architecture & Implementation Plan"
Cohesion: 0.09
Nodes (22): 10. Phased Implementation Roadmap (MVP → Full Enterprise), 11. Recommended Immediate Next Steps, 1. Executive Summary & Core Engineering Principles, 2. High-Level System Architecture, 3.1 Department-to-Subagent Mapping, 3.2 Exact LangChain Deep Agents Implementation Blueprint, 3. Multi-Agent Architecture (LangChain Deep Agents), 4. Memory, Context Engineering & Virtual Filesystem (+14 more)

### Community 184 - "submit_leave_request"
Cohesion: 0.12
Nodes (16): 3.3 Multi-Agent Workflow Examples, Workflow A: Cross-Department Onboarding (Parallel Delegation), Workflow B: Leave Request with Asynchronous Manager Approval, Apply, Cancel, Check balances and status, Compensatory days, Explaining validation results (+8 more)

### Community 188 - "_encode"
Cohesion: 0.50
Nodes (3): _decode(), _encode(), _timestamptz()

### Community 190 - "system/router.py"
Cohesion: 0.33
Nodes (4): healthz(), readyz(), StatusOut, ready()

### Community 191 - "test_hris_relations_console.py"
Cohesion: 0.23
Nodes (11): case(), emp(), test_an_hr_managers_own_grievance_is_not_in_their_queue_and_they_cannot_open_it(), test_only_the_hr_manager_reassigns_and_the_new_officer_can_work_it(), test_reassignment_refuses_the_complainant_the_same_officer_and_resolved_cases(), test_the_analytics_page_default_query_runs(), test_the_case_file_is_for_its_officer_and_the_hr_manager_and_notes_are_encrypted(), test_the_database_hides_case_notes_from_everyone_but_the_officer_and_hr_manager() (+3 more)

### Community 193 - "Reading monitor findings"
Cohesion: 0.50
Nodes (3): Never, Presenting, Reading monitor findings

### Community 194 - "Appraisal summaries"
Cohesion: 0.50
Nodes (3): Appraisal summaries, Never, Who sees what

### Community 198 - "0034_half_days_absences.py"
Cohesion: 0.83
Nodes (3): downgrade(), _retype(), upgrade()

### Community 208 - "test_history.py"
Cohesion: 0.20
Nodes (16): c(), call(), ctx_of(), eid(), hdr(), in_tx(), q(), sandbox() (+8 more)

### Community 210 - "session"
Cohesion: 0.04
Nodes (66): session(), authorize(), retention_preview(), list_users(), ApprovalRequest, close(), count_mine_pending(), count_pending() (+58 more)

## Knowledge Gaps
- **347 isolated node(s):** `reference-langchain`, `name`, `private`, `version`, `type` (+342 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 1614 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **68 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `HRRequestContext` connect `HRRequestContext` to `toolkit.py`, `upload_document`, `test_pay_policy.py`, `test_hiring.py`, `talent/agent.py`, `test_interviews.py`, `test_knowledge.py`, `test_recruitment.py`, `today`, `NotFound`, `get_engine`, `recruitment/router.py`, `test_report_jobs.py`, `Conflict`, `HRIS plan: a traditional HRIS next to the HR agent`, `test_lifecycle_relations.py`, `test_proactive.py`, `current`, `test_performance.py`, `now`, `payroll/router.py`, `grievances/router.py`, `payroll/service.py`, `guarded`, `performance/router.py`, `can`, `relations/router.py`, `compliance.py`, `test_payroll.py`, `policy.py`, `jobs.py`, `AuditEvent`, `statutory.py`, `post`, `employee_ops/agent.py`, `test_analytics.py`, `attendance/router.py`, `interview/worker.py`, `interviews/service.py`, `lifecycle/router.py`, `leave/router.py`, `employee_lifecycle/agent.py`, `config.py`, `Invalid`, `import_csv`, `pydantic`, `run_config`, `build_agent`, `workforce_intelligence/agent.py`, `library.py`, `employees/router.py`, `sqlalchemy`, `announcements/router.py`, `threads/router.py`, `employee_relations/agent.py`, `3.2 Complete New & Expanded REST API Surface (`/api/v1`)`, `monitoring/router.py`, `test_leave_credits.py`, `validate`, `test_absences.py`, `claim`, `NotAllowed`, `submit`, `assets/service.py`, `test_benefits.py`, `report.py`, `post_message`, `approvals/router.py`, `Architecture`, `audit`, `subagents/__init__.py`, `verification_letter`, `HR Agent: System Design & Build Plan`, `list_my_notifications`, `save_profile`, `admin/router.py`, `guard_middleware`, `pytest`, `json`, `forecast_headcount`, `update_user`, `benefits/router.py`, `shifts_on`, `read_capped`, `Enterprise HR Agent — System Architecture & Implementation Plan`, `submit_leave_request`, `test_history.py`, `session`?**
  _High betweenness centrality (0.333) - this node is a cross-community bridge._
- **Are the 654 inferred relationships involving `HRRequestContext` (e.g. with `11. Recommended Immediate Next Steps` and `5.1 Tool-to-Service Pattern (Zero Business Logic in Prompts)`) actually correct?**
  _`HRRequestContext` has 654 INFERRED edges - model-reasoned connections that need verification._
- **What connects `reference-langchain`, `name`, `private` to the rest of the system?**
  _347 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `toolkit.py` be split into smaller, more focused modules?**
  _Cohesion score 0.11384615384615385 - nodes in this community are weakly interconnected._
- **Why does `HRIS web app (phase H1 of `docs/HRIS_PLAN.md`)` connect `post` to `errorText`, `Architecture`, `get_engine`, `NotFound`, `recruitment/router.py`, `MyReviewPage.tsx`, `PageParams`, `json`, `current`, `now`, `org.ts`, `payroll/router.py`, `re`, `performance/router.py`, `can`, `PayrollPage.tsx`, `GrievancesPage.tsx`, `post`, `employee_ops/agent.py`, `Chat.tsx`, `interview/worker.py`, `interviews/service.py`, `lifecycle/router.py`, `HRRequestContext`, `Invalid`, `session`, `RostersPage.tsx`, `ApplicationPage.tsx`, `claim`, `humanize`, `AppShell.tsx`?**
  _High betweenness centrality (0.206) - this node is a cross-community bridge._
- **Are the 5 inferred relationships involving `authorize()` (e.g. with `architecture` and `Rules`) actually correct?**
  _`authorize()` has 5 INFERRED edges - model-reasoned connections that need verification._
- **Should `talent/agent.py` be split into smaller, more focused modules?**
  _Cohesion score 0.08710801393728224 - nodes in this community are weakly interconnected._