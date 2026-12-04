# HRIS plan: a traditional HRIS next to the HR agent

Status: plan only. Nothing in this document is built yet. Written for the product owner and the engineers who will build the HRIS.

**How this file relates to `docs/HRIS_EXTENSION_PLAN.md`.** That file is the engineering blueprint for the first stage: the REST endpoint list per module, migrations `0010` to `0013`, the frontend folder structure, the navigation matrix and phases H1 to H7. This file is the product-level plan: scope, principles, security, privacy, Bangladesh compliance, the later stage, risks and decisions. Section 15 records what was adopted from the extension plan, what was changed and why, and what each plan adds that the other lacks. Where the two disagree, section 15 says which one wins.

**Progress (2026-12-02).** Built: H1 (shell, `/me`, home page), H2 (leave, attendance, approvals inbox, profile, help desk), H3a (directory, 360 view, HR create and edit, org chart, master data, restricted-field encryption), H3b (documents, assets, lifecycle screens), and the least-privilege `hr_app` database login. The actual migrations are `0010` ticket details, `0011` field encryption, `0012` document files and assets, `0013` one document per type, `0014` the `hr_app` role; they do not follow the numbering in the extension plan's table. Still open from H3: effective-dated employee events, bulk import, changing ID or bank details through an approval, the biometric webhook, row-level security on salary tables, and the timestamp conversion. H4 (recruitment screens) and H5a (payroll console, payslips, salary revisions) built on 2026-12-02; H5b (review cycles, goals, self and manager review, calibration) built after them (migrations `0015` CV per application, `0016` review cycles). Still open from H5: 360 feedback, continuous feedback and goal check-ins, course enrolment and certificates, payroll adjustments and loans (stage 2 with statutory payroll). H6a (policy library with background indexing, help desk queue with SLAs and comments, letters, announcement drafts; migrations `0017`, `0018`) built next. H6a+ added policy acknowledgements (migration `0019`) and the development screens (skills, training, PIP and promotion proposals). Still open: retention rules for tickets and grievances (H7, periods from legal), more letter templates (as named), the timestamp conversion (H7 or stage 2). H6b (grievance console with encrypted case notes, migration `0020`; anonymous feedback form; analytics studio; monitoring and insights dashboard) built after. H7a (audit log viewer, login and role administration with approval for privileged roles, migration `0022`, stuck-indexing timeout, recent reports, menu sections, code-splitting) built after. H7b (company sign-in with OIDC and PKCE, retention rules with placeholder periods and removal off by default, every timestamp converted to timestamptz in migration `0023`) built after. Stage 1 (H1 to H7) is complete. Next: stage 2 (S1 to S6), starting with what HR and legal must decide: retention periods, statutory payroll rules, the identity provider.

Every legal, tax and regulatory statement below is a starting point for HR, Finance and legal to confirm. None of it is legal advice, and no number in it should reach code until a named person has signed it off (see section 9).

## 1. Goal

Build a complete, traditional HRIS: a web application where employees, managers, HR, payroll staff and administrators do their daily HR work with forms, tables, inboxes and dashboards. It is the **system of record** for every employee fact.

The HR agent already built becomes one more way into the same system. The two doors share one set of business rules.

```
   People  ->  HRIS web app (new)  ----\
                                         >  services (rules + rbac)  ->  PostgreSQL
   People  ->  HR agent: chat/voice  ---/        ^
                                                 |
   Scheduled jobs, AI interviewer, imports ------+
```

What "complete" means here: an HR team could stop using spreadsheets and email for hiring, employee records, leave, attendance, payroll, performance, learning, claims, employee relations, documents and reporting, and an auditor could trace every change to a person, a time and a reason.

### Principles

1. **One service layer.** The HRIS routers and the agent tools call the same `service.py` functions. A rule exists once. The UI never contains a business rule, it only shows what the API says and sends what the person typed.
2. **The agent stays a helper.** New HRIS write features do not automatically become agent tools. The rules in `docs/ARCHITECTURE.md` stay: payroll is read, preview and check only for the assistant; it never changes a rating, a salary or an employment status; feedback stays anonymous; humans decide. Every new write capability gets an explicit decision: "agent tool: yes (with confirm card), read-only, or never".
3. **Humans decide, systems record.** Sensitive changes (pay, status, termination, promotion) use maker-checker through the existing approval engine, with the approver seeing what changes before deciding.
4. **Effective dating.** Anything that changes over time and matters later (salary, grade, manager, department, employment status, leave policy) is stored with a start and end date, so "who reported to whom on 1 March" and "what was this person paid in June" always have an answer.
5. **Personal data is minimised, protected and audited.** Section 8.
6. **Bangladesh first, rules as data.** Statutory and policy numbers live in versioned rule tables (the pattern `payroll/rules.py` and `monitoring/rules.py` already use), never inside code paths, so a law change is a data change that is reviewed and versioned.

## 2. Where we are today

Honest inventory, from the repository at the time of writing.

**Backend:** 23 domain modules, 45 tables in `hr`, `rag` and `audit`, a permission matrix of six roles (`employee`, `manager`, `hr_executive`, `hr_manager`, `payroll_officer`, `sysadmin`), an approval engine, audit trail, notifications, Celery jobs and Beat schedules, analytics views with a guarded SQL layer, monthly PDF reports, an AI interview flow, voice, SMTP mail, Postgres row-level security and triggers on payroll and grievances.

**What the HR agent covers:** read access to leave, attendance, profile, policy search, payroll preview and checks, performance data, recruitment screening, compliance and anomaly flags, workforce analytics. Writes go through confirm cards and approvals.

**The gaps that make it not yet an HRIS:**

| Area | Today | Missing for an HRIS |
|---|---|---|
| Employee master | `employees` has read helpers (`my_profile`, holidays) only | Create, edit, transfer, terminate, rehire, effective-dated history, documents UI, emergency contacts, bank details, org chart, directory |
| Leave | Tools and rules, no router | Request and approval screens, policy admin, accrual engine, balances adjustments, team calendar |
| Attendance | CSV import endpoint, summary | Regularisation requests, shift rosters, overtime, late and early rules, device integration, manager view |
| Recruitment | Screening, shortlist, AI interview, application API | Vacancy management, pipeline board, offers and letters, hire to employee conversion, source tracking |
| Payroll | Rules, run lifecycle API, slips, bank export file | Salary structure admin, components, UI for officer and approver, statutory deductions, loans, bonuses, final settlement, bank advice, statutory returns |
| Performance | Reads, PIP and promotion proposals | Goals, review cycles, forms, calibration, 360 feedback |
| Learning | Training records, assignment | Catalogue, enrolment, certificates, expiry tracking |
| Benefits and claims | None | Expense and medical claims, loans and advances, benefit plans, insurance |
| Assets | None | Asset register, allocation on onboarding, return on offboarding |
| Employee relations | Grievances, tickets, announcements | Disciplinary cases, policy publishing with acknowledgement, e-signature |
| Reporting | Guarded analytics, one monthly report | Report library, saved filters, scheduled exports, dashboards |
| Administration | Roles in code, seed script | Admin console for users, roles, org structure, calendars, policies, settings; production bootstrap and data import |
| Frontend | Chat, confirm card, notifications, interview and voice pages | Everything else: shell, navigation, routing, forms, tables, dashboards |
| Identity | Dev login only | SSO (OIDC), MFA, session handling for production |

The endpoint-by-endpoint list for closing these gaps is in `HRIS_EXTENSION_PLAN.md` sections 2 and 3 (checked against the repository: `employees`, `leave`, `knowledge`, `relations` and `audit` have no `router.py` today). This plan does not repeat it.

Three structural points to settle before building:

- **Seeding is destructive.** `python -m hr_agent.seed --yes` drops every table. Production needs a separate bootstrap and import path, and the fake seed must be impossible to run against a production database (a hard refusal keyed on an environment flag, not on trust).
- **Restricted data is plaintext today.** `hr.employees` holds `nid_number`, `tin_number` and `bank_account` as ordinary varchar columns. That is acceptable for fake seed data and not for real people. Field encryption and a least-privilege application database role (extension plan migration `0013`) must be finished **before any real employee record is loaded**, not at the end of the project (see section 15).
- **Reads versus writes.** The existing modules are shaped around the agent's needs (closed vocabularies, references instead of names). The HRIS needs fuller read and write APIs for people who are allowed to see names and pay. These are new service functions with their own permission checks, not loosened agent tools.

## 3. Scope: modules and capabilities

Each module lists what it must do. "Exists" means a backend foundation already exists and needs screens and gaps filled.

### 3.1 Core HR (employee master and organisation)
- Employee record: personal details, employment details, contact and emergency contacts, address, education and prior experience, skills (exists: `employee_skills`), dependants (for benefits), documents (exists: `employee_documents`), bank and mobile-wallet details, national ID and tax identifier (sensitive, section 8).
- Employee ID rules and format, probation and confirmation workflow, contract types and renewals, rehire.
- Employment history: every hire, transfer, promotion, grade change, manager change, status change as dated events (exists: `employment_history`, to extend).
- Organisation: legal entities and branches, departments (exists), designations and grades (exists), positions and headcount budget, cost centres, reporting lines, org chart view, vacancy-to-position link.
- Self-service profile edit: low-risk fields direct, sensitive fields (bank, name, ID) go through HR approval.
- Directory with field-level visibility (a colleague sees name, role, work phone; not birth date or pay).
- Bulk import and export (CSV and XLSX) with a dry-run and an error report.

### 3.2 Recruitment and onboarding (applicant tracking)
- Vacancy lifecycle (request, approval, publish, close), requisition tied to a position.
- Applicant pipeline board: applied, screened, shortlisted, interview, offer, hired, rejected. Candidate profile, CV storage, notes, source, duplicate detection.
- Screening (exists), shortlist (exists), interviews (exists: human scheduling and the AI interviewer), AI interview review screen with the transcript and a human-written decision (the AI never scores or decides).
- Offers: offer letter templates, approval, send, accept or decline, hire converts the candidate to an employee record in one reviewed step.
- Bias and fairness controls (exists: `docs/recruitment_bias_checklist.md`): blind review option, structured scorecards, decision reasons recorded.
- Onboarding and offboarding (exists: `lifecycle`): task templates, checklists per department, new-joiner portal, document collection with e-sign, asset handover, exit interview, final settlement trigger.

### 3.3 Time, attendance and leave
- Shifts and rosters (exists: `shifts`), weekly off, holiday calendar (exists: `holidays`), multiple calendars per location if needed.
- Attendance capture: device import (exists as CSV), web or mobile check-in where policy allows, manual regularisation requests with manager approval, late, early-leave and absence rules as data.
- Overtime: request, approval, calculation rules as data.
- Leave: policy admin (exists: `leave_policies`), accrual and carry-forward engine run as a scheduled job, request and approval screens, balances and adjustments with reason, half-day and hourly if the policy allows, team calendar, leave encashment where policy allows, leave without pay flows into payroll.
- Statutory minimums for leave and working hours are rule data to confirm against current law (section 9).

### 3.4 Payroll and compensation
- Salary structure admin (exists: `salary_structures`): components (basic, house rent, medical, conveyance, allowances), grades and bands, effective-dated salary history (exists).
- Monthly run (exists as an API with state-machine triggers): UI for the payroll officer (prepare, validate, see discrepancies), the HR manager (approve with a real diff), Finance (hand-off). People-only throughout; the assistant stays read-only.
- Components still to build: overtime pay, bonuses (festival and performance), arrears, advances and loans with instalments, reimbursements, leave without pay, mid-month joiners and leavers (pro-rating), final settlement (exists as an estimate).
- Statutory and company deductions as versioned rule data: income tax at source, provident fund (employee and employer shares), gratuity provision, workers' profit participation and welfare fund where the company is covered, other deductions.
- Outputs: payslips (exists, PDF in memory), bank advice file for disbursement (BEFTN or the bank's own format, plus mobile-wallet bulk files if used), journal export for accounting, tax deduction certificates per employee per year, statutory return files, payroll register and variance report.
- Parallel run: at least two months of running the old process and the HRIS side by side with a variance report before the first live month.
- Disbursement stays in Finance's banking system. The HRIS produces a verified file and a hash; it does not hold bank credentials or move money. See section 9 for the Bangladesh Bank angle.

### 3.5 Performance, goals and development
- Review cycles (annual, mid-year), templates, self-review, manager review, calibration by HR, final rating entered by a human (never by the assistant). Appraisal history exists.
- Goals and OKRs with cascading and check-ins; continuous feedback; optional 360.
- Skills matrix (exists: `skills`, `designation_skills`) and gap analysis (exists).
- PIP management (exists as proposals) with documents, milestones and review dates.
- Learning: course catalogue (exists: `training_programs`), enrolment, mandatory training tracking (exists), certificates with expiry, training budget.
- Succession and talent pools are a later option.

### 3.6 Benefits, claims, loans and assets
- Benefit plans (medical, insurance, allowance schemes), enrolment windows, dependants.
- Expense and reimbursement claims with receipts, policy limits as rule data, approval chain, payment through payroll or Finance.
- Medical claims.
- Staff loans and advances with a schedule that payroll deducts.
- Asset register: laptops, phones, ID cards, access cards, licences; allocate on onboarding, track, recover on offboarding; damage and loss records.

### 3.7 Employee relations and compliance
- Grievances (exists, with row-level security) and tickets (exists): keep the strict access model, add case management screens for officers.
- Disciplinary cases: show-cause, hearing, outcome, warnings, with strict access and a full audit trail.
- Policies: publish, version, require acknowledgement, track who has not acknowledged; e-signature for letters and policies (internal, hash-based; a certified e-signature service is a separate decision).
- Announcements (exists), anonymous feedback (exists, stays anonymous), engagement surveys with a minimum group size of 5 (existing rule).
- Compliance dashboard on top of the monitoring and anomaly findings (exists): probation, contract and document expiry, statutory checks, with acknowledge and assign actions for people.
- Employment letters (exists for verification letters): appointment, confirmation, increment, experience, with templates and approval.

### 3.8 Reporting and analytics
- Standard report library: headcount, joiners and leavers, attrition, absence, overtime, leave liability, payroll register, cost by department, diversity (groups under 5 hidden), training compliance, recruitment funnel, time to hire.
- Dashboards per role (employee, manager, HR, payroll, executive).
- Self-service report builder over the existing guarded analytics views only: no free SQL for end users.
- Scheduled exports by email or in-app, CSV and XLSX and PDF, with permission checks at generation time.
- Forecasting (exists: headcount) shown in dashboards.

### 3.9 Administration and platform
- Admin console: users and roles, permission sets, organisation structure, calendars, leave and attendance policies, rule tables with version history, notification templates, letter templates, custom fields (limited and typed), numbering sequences.
- Audit viewer with filters and export (exists: `audit.events`), including reads of sensitive data.
- Data import tools with validation, dry-run and rollback for the first migration from spreadsheets or the old system.
- Integrations: SSO, email (exists), SMS, biometric devices, accounting export, bank files, job boards, calendar invites, the interview LiveKit stack (exists).
- Multi-company or multi-entity support if the group has more than one legal entity (decision in section 11).

### 3.10 Portals (how people see it)
- **Employee self-service:** my profile, my leave, my attendance, my payslips, my documents, my goals and reviews, my claims, my requests and approvals status, policies to acknowledge, announcements, ask the assistant.
- **Manager self-service:** team calendar, approvals inbox, team attendance and leave, team goals and reviews, hiring requests, onboarding tasks, team report cards (groups under 5 hidden where the rules say so).
- **HR console:** everything in 3.1 to 3.7 and 3.9 that HR owns.
- **Payroll console:** runs, discrepancies, statutory outputs, bank files, loans, final settlements.
- **Admin console:** section 3.9.

## 4. Architecture decisions

### 4.1 Backend
- Keep the modular monolith. Do not split into microservices: one team, one database, strong transactions across modules.
- Complete each domain with `router.py` and `schemas.py` where missing (`employees`, `leave`, and several others have no router today). The agent keeps using `tools.py` over the same service functions.
- **Service functions for people with full visibility** are separate from the agent-safe ones. Example: `employees.service.get_record(ctx, id)` returns names and pay-adjacent fields only if the role permits; `employees.service.agent_view(...)` stays reference-based.
- **Effective-dated tables** use `valid_from` and `valid_to` with exclusion constraints (PostgreSQL `EXCLUDE USING gist` on a date range) so overlapping rows are impossible by construction.
- **Maker-checker** for salary, status, bank details and role changes through `approvals` handlers. The handler re-checks the data hash at approval time (existing pattern in payroll).
- **Shared utilities in `core/`** (from the extension plan, adopted): `pagination.py` (one `PageParams` and `Page[T]` for every table endpoint; cursor paging later for the largest tables), `storage.py` (object storage client with size, type and content checks, tenant-prefixed keys, short-lived signed URLs only after an RBAC check and an audit record), `export.py` (streamed CSV with formula-injection escaping for cells starting `=`, `+`, `-`, `@`), `security.py` (application-level encryption for restricted fields, with a key version stored in each value so keys can rotate).
- **Idempotency keys** on write endpoints that create money-related or notification side effects.
- **Files:** documents, CVs, letters, receipts. Use S3-compatible object storage (MinIO for on-premises) with server-side encryption, private buckets, short-lived signed URLs through the API only, antivirus scan on upload, size and type limits. The database stores metadata and a content hash.
- **Background jobs** continue on Celery with Beat. Add: leave accrual, document and contract expiry, birthday and anniversary notices only with consent, scheduled exports, bank file generation, retention purges.
- **Notifications:** in-app (exists) plus email (SMTP exists) plus optional SMS; templates stored as data, bodies never carry sensitive detail.
- **Search:** Postgres full text for the directory and documents first; a dedicated search engine only if measured need appears.
- **Internationalisation:** English first, Bangla second (labels, letters, payslip). Dates, BDT currency formatting, Bangladesh time zone. Bangla text in PDFs needs a verified font and shaping check.
- **API contract:** FastAPI already publishes OpenAPI. Generate the TypeScript client from it in CI so the frontend and backend cannot drift. Version the API (`/api/v1` exists).

### 4.2 Frontend
- Keep React, TypeScript and Vite, and keep the existing chat, confirm card, voice, notification and interview components. Stack for the new screens (the extension plan's recommendation, adopted): React Router, TanStack Query and TanStack Table, React Hook Form with zod, Tailwind CSS with headless accessible primitives (Radix or shadcn-style), and a charting library themed with our validated chart palette (the project's data-visualisation rules still apply: one hue for magnitude, a table beside every chart, light and dark variants). Tailwind is a build-time dependency only: nothing is loaded from a CDN. Frontend folder layout: `lib/` (api client, auth, formatting), `layout/` (shell, sidebar, command palette, copilot drawer), `components/ui/` and `pages/<portal>/`, as in `HRIS_EXTENSION_PLAN.md` section 5.3.
- Rules that stay: no third-party scripts at runtime, no raw HTML from the assistant or from users, no secrets or real employee data in code, tests or fixtures, `npm run typecheck && npm test` before finishing.
- **Token handling:** the dev login keeps the token in `sessionStorage`. For production sign-in use OIDC with an authorisation-code flow and PKCE; decide between short-lived tokens in memory plus a refresh cookie, or a backend-for-frontend that holds the session in an `HttpOnly` `SameSite` cookie. The cookie approach is the safer default for an HR system and needs CSRF protection.
- **Information architecture:** one shell with role-aware navigation. Routes grouped by portal (`/me`, `/team`, `/hr`, `/payroll`, `/admin`), each page code-split. Every page has loading, empty, error and permission-denied states.
- **Assistant panel (copilot drawer):** the existing chat and voice dock into a slide-over available on every page, as in the extension plan. A page may pass a small `ui_context` (page, entity type, entity reference such as `VAC-101` or `2026-11`). The backend validates it against an allow-list of entity types and reference formats, treats it as untrusted data in the prompt (never as an instruction), never lets it change the caller's identity or permissions, and checks the caller's rights on that entity again in the service layer. It carries references only: no names, pay or free text from the page. Assistant answers can carry deep links into the UI (for example an approval or an application) so the person moves from chat to the record.
- **Mobile:** responsive web first (employees mostly apply for leave, see payslips and approve from phones); installable PWA second; native apps only if device features demand them.
- **Accessibility:** WCAG 2.2 AA target, keyboard paths for every task, screen-reader labels, colour contrast checks, Bangla and English font support.
- **Frontend tests:** vitest for logic and components, Playwright for end-to-end flows per portal with fake data only.

### 4.3 How the agent and the HRIS fit together
| Question | Decision |
|---|---|
| Which code decides rules? | The service layer, for both. |
| Can the agent write? | Only through an existing confirm-card tool or an approval proposal. Each new write is decided individually and listed in this document's roadmap. |
| Never for the agent | Prepare, approve, release or pay payroll. Change ratings, salaries or employment status. Acknowledge or resolve grievances and findings. Submit feedback. |
| What does the agent add to the HRIS? | Natural-language lookup, policy answers with citations, drafting (letters, announcements, job posts), summaries (a person's own leave and attendance, a manager's team view within permissions), proactive nudges from monitoring, voice for simple self-service questions, and the AI interviewer. |
| Does the UI use the agent? | The UI never needs the agent to function. The agent is optional on every page. If the model server is down, the HRIS keeps working. |
| Data to the model | The existing rule holds: references and closed vocabularies, no names or pay, personal data stays out of the model. A new tool that wants more must be reviewed against the privacy section. |

## 5. Data model additions (outline)

New or extended tables, grouped by area. Each lives in its module with a migration; none is created through the seed script.

**Already planned in `HRIS_EXTENSION_PLAN.md` section 4 (do not duplicate):** `0010` attendance corrections, employee assets, company settings, extra employee fields and a storage key on documents; `0011` payroll adjustments, appraisal cycles, employee goals, self-assessment; `0012` ticket comments, ticket assignment and SLA fields, notification preferences and deliveries, storage keys on policy documents and CVs; `0013` the `hr_app` role and grants, row-level security on salary tables, encryption of restricted fields, timestamp conversion. The list below is what this plan adds on top of those; names may change when the migrations are written, and anything already in `0010` to `0013` stays there.

- **Core HR:** `legal_entities`, `branches`, `positions`, `grades`, `cost_centres`, `employee_contacts`, `employee_bank_accounts`, `employee_dependants`, `employee_identifiers` (national ID, tax ID; encrypted), `contracts`, `employee_events` (effective-dated hire, transfer, promotion, status), `custom_fields` (typed, limited), `file_objects` (metadata, hash, owner, retention class).
- **Time off and attendance:** `leave_types`, `leave_policy_assignments`, `leave_accrual_runs`, `leave_ledger` (every balance change with a reason), `roster_assignments`, `attendance_regularisations`, `overtime_requests`, `attendance_devices`.
- **Recruitment:** `requisitions`, `offers`, `offer_templates`, `candidate_notes`, `scorecards`, `pipeline_events`.
- **Payroll:** `pay_components`, `pay_structure_components`, `payroll_inputs` (variable pay, overtime, arrears), `loans`, `loan_instalments`, `bonus_runs`, `tax_profiles`, `statutory_rule_sets` (versioned), `bank_advices`, `final_settlements`, `tax_certificates`.
- **Performance and learning:** `review_cycles`, `review_forms`, `goals`, `goal_checkins`, `feedback_requests`, `courses`, `enrolments`, `certifications`.
- **Benefits and claims:** `benefit_plans`, `benefit_enrolments`, `expense_categories`, `expense_claims`, `claim_lines`, `claim_receipts`.
- **Assets:** `asset_items`, `asset_allocations`.
- **Employee relations:** `policies`, `policy_versions`, `policy_acknowledgements`, `disciplinary_cases`, `case_events`, `document_templates`, `signature_requests`.
- **Platform:** `permission_sets`, `role_permissions`, `data_scopes`, `import_jobs`, `export_jobs`, `retention_rules`, `consent_records`, `notification_templates`.

Migration discipline: one Alembic migration per module change, tested on a scratch copy, reversible where possible, with data back-fill steps written and tested. Never edit an applied migration. The seed script gets a hard production guard.

## 6. Roles and permissions

The matrix today has six roles with permission strings in `core/rbac.py`. For a full HRIS this grows in three ways.

1. **More roles and combinations:** `department_head`, `finance_officer`, `recruiter`, `payroll_approver`, `auditor` (read-only, including the audit log), `dpo` (privacy officer: subject requests, retention, access logs), `it_admin`. A person can hold several roles.
2. **Data scope in addition to role:** own record, direct reports, whole department, legal entity or branch, whole company. Scope is data on the user, enforced in services and, for the most sensitive tables, by Postgres row-level security as already done for grievances and payroll.
3. **Field-level visibility:** names, contact details, birth date, national ID, bank details and pay are separate groups with their own permissions. API responses are built from the allowed groups, so a field that is not allowed is absent rather than blank.

Segregation of duties, enforced in code and tested:
- The person who prepares payroll cannot approve it. The person who approves cannot hand off.
- Nobody approves their own request, including HR staff requesting a change to their own record.
- Changing bank details or salary needs a second person.
- A sysadmin cannot read HR data by default. Break-glass access is time-limited, reason-recorded and reported to the DPO.

Admin tooling edits permissions as data with history, but a change to a permission set is itself an approval.

## 7. Security, resilience and operations

- **Authentication:** OIDC single sign-on with the company identity provider, MFA required for HR, payroll and admin roles, session timeouts, device and IP anomaly alerts, account lock on repeated failures, the dev login removed in production builds (a start-up check refuses to run with `ALLOW_DEV_LOGIN` on).
- **Application security:** input validation at every boundary, output encoding, CSRF protection if cookies are used, a strict Content Security Policy, rate limits per user and per address (exist), file upload scanning, dependency and container scanning in CI, secret scanning, no secrets in the repository or images (rule already in place).
- **Encryption:** TLS everywhere including inside the data centre network; database and object storage encrypted at rest; application-level encryption for national ID, tax ID and bank account numbers with keys held in a secrets manager or HSM-backed service and rotated.
- **Audit:** every read of sensitive data and every write is recorded with who, what, when, from where and why (exists: `audit.events`); logs are append-only and shipped to a separate store; the audit viewer is read-only.
- **Backups and recovery:** PostgreSQL continuous archiving with point-in-time recovery, encrypted offsite copies, quarterly restore tests, stated RPO and RTO agreed with the business (suggested starting target: RPO 15 minutes, RTO 4 hours, to confirm).
- **Environments:** local, test, staging with masked production-like data, production. No real employee data outside production. The fake seed only on non-production.
- **Observability:** structured logs without personal data, metrics, tracing, alerting on failed jobs, slow queries, failed logins and queue depth. The agent trace tool (exists) stays opt-in and never prints message text.
- **Deployment:** containers, one image per process type (API, worker, beat, interview worker, voice worker), infrastructure as code, CI that runs lint, types, tests and migration checks, blue-green or rolling releases, feature flags for phased rollout, database migrations as a separate reviewed step.
- **Scale expectations:** an HRIS for hundreds to a few thousand employees is not a heavy workload; the real load is the month-end payroll and the morning attendance and leave peak. Size for that, test it, and keep the heavy work in jobs.
- **LiveKit for interviews and voice:** the local Docker server is for development. Production needs a hardened LiveKit deployment (TLS, TURN, region, scaling) or LiveKit Cloud after a data-residency review, because interview audio is personal data.

## 8. Data protection and privacy

An HRIS holds the most sensitive data a company has about its people. Treat privacy as a design input, not a last step.

- **Law to confirm with legal counsel:** Bangladesh does not have a settled, in-force data protection statute that I can assume here. A Personal Data Protection law has been in draft for several years, and the Cyber Security Act 2023 and sector rules apply in parts. Confirm the current position and design to the stricter standard (consent, purpose limitation, minimisation, retention limits, subject access, breach notice), so a new law is a small change.
- **Data inventory and classification:** every field is classified (public, internal, confidential, restricted). Restricted: national ID, tax ID, bank and wallet numbers, health data from medical claims and leave certificates, disciplinary and grievance records, biometric data from attendance devices and interviews (voice and transcripts), salary.
- **Minimisation:** do not collect what no process needs. Do not store biometric templates in the HRIS; store only device event times.
- **Consent and notice:** employee privacy notice at onboarding; candidate notice at application; interview consent screen (exists) with recording and transcript terms; consent record per purpose with the version.
- **Retention:** a retention schedule per data class (for example rejected candidates, interview transcripts, grievance records, payroll records for the statutory period) enforced by scheduled purge jobs with an audit record of what was purged. Retention periods are decided by HR and legal.
- **Subject rights:** a DPO workflow to export, correct or delete a person's data where allowed, with the legal-hold exception for records the law requires.
- **Cross-border:** keep production data in Bangladesh or an approved region unless legal approves otherwise. If a cloud model API is ever used for the agent, no personal data goes to it (rule exists; local models are the default today).
- **Anonymity guarantees stay:** the anonymous feedback design and the minimum group size of 5 in analytics are product promises. A new feature must not break them. The residual risk already noted for direct database access stays on the DPO's list.
- **Breach readiness:** an incident response runbook, notification contacts and a tabletop exercise before go-live.
- **Payments and card data:** the HRIS should never store card numbers. If expense reimbursements ever route through a payment gateway, that flow uses tokens and the gateway's PCI-DSS scope, never raw card data in HRIS tables, logs, tests or fixtures.

## 9. Bangladesh compliance notes

All items below need confirmation by HR, Finance and legal against the current text before anything is coded as a fact. Until then the rule tables carry a clear `FICTIONAL` version marker, as the monitoring and payroll tables do today.

- **Labour law:** the Bangladesh Labour Act 2006 (as amended) and the Labour Rules govern working hours, overtime, weekly rest, leave types and minimum entitlements, maternity benefit, termination, gratuity and service benefits, and record keeping such as appointment letters, identity cards and service books. Model each as a rule row (entitlement, accrual, eligibility, carry-forward), not as code. The points to verify first: weekly working hours and overtime rate, casual, sick, annual and festival leave entitlements, maternity leave duration and eligibility, notice and termination benefits, gratuity eligibility, and which provisions apply to the company's sector and size.
- **Income tax:** tax at source on salary under the Income Tax Act in force, tax identification number (TIN) per employee, tax slabs and rebates, annual tax deduction certificate, deposit and return filing rules. The monthly deduction method (projected annual tax divided across months) and the treatment of bonuses are rule data and a Finance decision.
- **Provident fund, gratuity, workers' participation fund:** whether the company runs a recognised provident fund and its employee and employer rates; gratuity calculation basis; whether the company falls under the workers' profit participation and welfare fund. Each is an option with its own rule set and ledger.
- **Salary disbursement and Bangladesh Bank:** salary is paid through the banking system or a mobile financial service, not in cash, in many sectors and by company policy elsewhere. The HRIS produces the payment instruction file in the format the company's bank accepts (for example an electronic funds transfer batch through the national clearing system, or a bank-specific bulk file) and keeps a record of the file hash, who generated it, who approved it and the bank's acknowledgement. It never holds bank credentials and never initiates the transfer. Confirm the file formats, cut-off times, dual-authorisation practice and any central bank reporting obligations with the bank and Finance. Wage payment timing rules come from labour law and are checked by the compliance monitors.
- **Statutory registers and returns:** employee register, leave register, attendance and overtime register, wage register, accident register where applicable. Generate each from the data, with a period lock so a filed month cannot silently change.
- **Language and documents:** Bangla and English letters. Government and bank forms may require Bangla names; store the legal name in both scripts where available.
- **Records and audit:** statutory retention periods decide the purge schedule; labour inspector and tax audits need an export of a person's full history in one file.

## 10. Delivery roadmap

Two stages. **Stage 1** is the extension plan's H1 to H7: it turns the existing backend into a working HRIS (people, leave, attendance, recruitment, payroll console, performance, knowledge, helpdesk, admin) with the agent docked inside it. **Stage 2** adds what a company needs to run on it for real: effective-dated history, Bangladesh statutory payroll, benefits and claims, policy acknowledgement and e-signature, disciplinary cases, a report builder, parallel run and migration, and go-live hardening.

Estimates assume three to four engineers plus a designer and a part-time analyst, and are to be re-estimated after phase H1. For one engineer multiply by about three. The extension plan states 16 weeks for stage 1; that is achievable only with the full team working in parallel and with the scope trims noted in section 15. A safer range for stage 1 is 20 to 26 weeks.

### Stage 1: the extension plan phases (H1 to H7)

| Phase | Scope (details in `HRIS_EXTENSION_PLAN.md` section 7) | Additions from this plan |
|---|---|---|
| **H1** Shell and platform | `GET /me` with `permissions[]`, pagination, storage, export, dashboard endpoint, router, query and table libraries, app shell, copilot drawer | OIDC sign-in design and the production session model (cookie versus memory token); permission extension: data scopes, field groups, new roles; segregation-of-duty test harness; dashboard cache keyed by role and scope; **production guard on the destructive seed script**; production bootstrap and import path; CI security scans |
| **H2** Self-service and approvals | Leave, tickets, employee self-service, approvals inbox, web attendance and corrections | Decide web clock-in versus device-only first (section 11); leave-policy changes are effective-dated; accrual job; every new write gets an agent decision (tool, confirm card or none) |
| **H3** Core HR, org admin, lifecycle | Employee directory and 360 view, create and edit, history, documents, org chart, master data, onboarding, offboarding, transfers, assets, biometric webhook | **Field encryption, the `hr_app` role and the other `0013` hardening land here, before real data**; effective-dated employee events with overlap constraints; field-level visibility groups; bulk import with dry run; consent and retention classes on documents |
| **H4** Recruitment | Vacancies, CV upload, pipeline board, interviews, AI interview screen, offer approval | Hire-to-employee conversion as one reviewed step; offer letter templates; candidate notice and retention for rejected candidates; public careers page only after the abuse and privacy review (section 15) |
| **H5** Payroll and performance | Salary structures, revisions, adjustments, payroll run stepper, review cycles, goals, training | Maker-checker and segregation of duties on salary revisions and adjustments; loans need a schedule table, not only a "loan" adjustment kind; **statutory deductions are stage 2** but their rule tables and placeholders are created here; bank advice file design |
| **H6** Knowledge, helpdesk, relations, ops | Policy library with re-indexing, letters, helpdesk with SLAs, announcements, grievance console, analytics, monitors | Policy acknowledgement tracking can start here (full e-signature is stage 2); retention rules for tickets and grievance records |
| **H7** Hardening, multi-channel, admin | `0013` remainder (audit-append-only grants, timestamps), audit viewer, users and roles admin, company settings, email and chat delivery, OIDC login, preferences | Moves earlier items out (see H3); adds penetration test scope, backup and restore drill, privacy impact assessment draft |

### Stage 2: completing the HRIS (about 18 to 26 weeks after stage 1 begins to settle; some work overlaps stage 1)

| Phase | Scope | Exit criterion |
|---|---|---|
| **S1** History and time depth (4 to 5 weeks) | Effective-dated salary, grade, manager and policy history everywhere it matters; shift rosters and overtime rules as data; leave encashment and carry-forward rules; period locks | Asking "who reported to whom, on what pay, on 1 March" returns one correct answer from the data |
| **S2** Statutory payroll (7 to 9 weeks) | Income tax at source and the annual certificate, provident fund, gratuity provision, workers' fund where the company is covered, festival bonus, overtime pay, arrears, pro-rating for joiners and leavers, loan instalments, final settlement, bank advice and mobile-wallet files, journal export, statutory returns | Two parallel months reconcile to the agreed tolerance and Finance and the tax advisor sign off |
| **S3** Benefits, claims and assets (4 to 5 weeks) | Benefit plans and enrolment, expense and medical claims with policy limits, claims paid through payroll or Finance, asset register finished | One full claims month runs without spreadsheets |
| **S4** Employee relations depth (3 to 4 weeks) | Policy publishing with acknowledgement, internal e-signature for letters and policies, disciplinary case management, letter templates with approval, engagement surveys with the group-of-5 rule | Every employee acknowledges a new policy in the system and HR sees who has not |
| **S5** Reporting (3 to 4 weeks) | Standard report library, role dashboards, saved filters, scheduled exports, a report builder over the guarded analytics views only | HR and Finance get their standard reports without asking engineering |
| **S6** Migration, hardening and go-live (6 to 8 weeks) | Two full migration rehearsals from the current spreadsheets or system, independent security review and penetration test, privacy impact assessment signed by the DPO, month-end load test, recovery drill, accessibility audit, user acceptance on masked data, training, support rota, cutover and rollback plan | Go-live checklist signed by HR, Finance, IT, security and legal |

Total: roughly 10 to 14 months for three to four engineers (stage 1 in 5 to 6 months, stage 2 overlapping and finishing 5 to 8 months later). Stage 1 alone is already a usable HRIS for leave, attendance, people, recruitment and approvals. Do not start live payroll in the HRIS until S2 and its parallel run are done.

### Agent work inside each phase
Each phase includes its agent follow-through, kept small:
- Update the specialist prompts, tools and skills for the new data (with tests in `tests/test_skills.py` and tool tests).
- Decide per capability whether there is an agent tool (read-only, confirm card, or none) and record it in `ARCHITECTURE.md`. The extension plan's list of human-only actions stands (approval decisions, payroll run and hand-off, grievance resolution, termination, master data changes).
- Add deep links from assistant answers to the matching UI page.
- Keep the privacy rule: new tools return references and closed vocabularies, not names or pay.

## 11. Decisions needed from you

These change the plan, so they come first in phase H1. The first four are the extension plan's questions, merged with this plan's. A recommendation is given where one is reasonable.

| # | Decision | Why it matters | Recommendation |
|---|---|---|---|
| 1 | UI library: Tailwind with headless primitives, or a full kit such as Ant Design or MUI | Look, speed, lock-in, accessibility effort | Tailwind with Radix or shadcn-style primitives, as the extension plan suggests |
| 2 | Email provider for notifications and candidate letters: SMTP (in use today), a cloud mail service, or another | Delivery, cost, where mail content is stored | Stay on SMTP with TLS until volume or deliverability demands more |
| 3 | Public careers page, or internal HR-uploaded CVs only | A public form brings spam, abuse and personal data from strangers | Internal only in stage 1; add the public page after a privacy and abuse review |
| 4 | Web clock-in and clock-out, or device and CSV only | Buddy punching, location data, employee monitoring concerns | Device or CSV first; add web check-in only if a policy and a location rule are agreed |
| 5 | Production deployment: one Docker Compose host, or Kubernetes | Scaling, upgrades, recovery effort | One well-run Compose host to start; revisit if you need high availability |
| 6 | Bangla user interface, Bangla payslips and Bangla voice from the start, or after launch | Fonts, templates, translation and test cost in every phase | English first with strings externalised from day one; Bangla for payslips and letters first |
| 7 | Single company or several legal entities and branches | Data model, payroll, reporting and permissions | Decide before H3; adding entities later is costly |
| 8 | Employee count now and in three years, and the sector (a garment or factory workforce changes shift, overtime and wage rules a lot) | Sizing, rules, mobile priority | Needed to estimate stage 2 |
| 9 | Who owns payroll (Finance or HR), and which bank and mobile-wallet file formats are needed | Scope of S2 and the bank advice work | Name the owner and get the bank's file specification now |
| 10 | Sign-in: which identity provider (Google Workspace, Azure AD, Keycloak), and is MFA enforced there | H1 authentication design | Use the company IdP with MFA for HR, payroll and admin roles |
| 11 | Hosting: on premises, a Bangladesh data centre, or a cloud region | Data residency, backups, LiveKit and GPU placement | Production data in Bangladesh or an approved region unless legal says otherwise |
| 12 | Build or buy: certified e-signature, biometric attendance, tax return filing, background checks | Time and cost; each can be an integration | Integrate rather than build for e-signature and biometrics |
| 13 | Existing system or spreadsheets to migrate from, and how clean they are | Migration is often the largest hidden cost | Start a data audit during H1 |
| 14 | Who signs off statutory and legal rules (named people from HR, Finance, legal) | Rule tables cannot leave the `FICTIONAL` marker without them | Name them before S2 starts |
| 15 | Team size and timeline expectation | Turns the roadmap into dates | Re-estimate after H1 |

## 12. Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Statutory rules wrong or out of date | Wrong pay, fines, loss of trust | Rules as versioned data, named sign-off, parallel runs, change log, tax advisor review |
| Payroll errors on go-live | Employees underpaid | Two parallel runs, variance reports, maker-checker, hash checks (exist), a rollback plan |
| Privacy breach | Legal, reputational | Field-level permissions, encryption, audit, least privilege, breach drill, DPIA |
| Scope growth | Never finishes | Phase exits, a decision log, a "not now" list, outsource or integrate non-core parts |
| UI and API drift | Bugs, rework | Generated client, contract tests, one service layer |
| The agent and the UI disagreeing | Confusing answers | Both call the same services; the agent answers from live data, not copies |
| Data migration quality | Bad data from day one | Import dry runs, validation reports, owner sign-off per data set |
| Single-machine GPU dependency for the agent and the interviewer | HRIS must not stop when the GPU does | The HRIS never depends on the model server; the agent degrades gracefully |
| Seed script run on production | Total data loss | Environment guard that refuses, plus restricted database credentials in production |
| Key-person dependency | Delivery stalls | Docs in the repository (this file and `ARCHITECTURE.md`), code review, tests |

## 13. Definition of done for a module

A module is done only when all of these are true.
1. Service functions with `rbac.authorize` and input re-checks; routers thin with `response_model`.
2. Migration applied and reversible; indexes and constraints (including effective-date overlap constraints) in place.
3. Permissions, data scopes and field groups defined, with tests for each refusal and a mutation check on each safety rule (the project's existing test standard).
4. Audit events for writes and for reads of restricted data.
5. UI pages with loading, empty, error and permission-denied states; keyboard and screen-reader checks; English and (if decided) Bangla.
6. Frontend tests and at least one end-to-end test with fake data.
7. Agent decision recorded: tool or no tool, read-only or confirm card, with prompt, skill and tool tests updated.
8. Rule data for any statutory or policy number, with a version, a named owner and a `FICTIONAL` marker until signed off.
9. Documentation: `ARCHITECTURE.md` section, runbook notes, admin help text.
10. `ruff check src tests migrations`, `npm run typecheck && npm test`, and the full backend suite pass.

## 14. First steps

1. Answer the decisions in section 11 (a one-line answer each is enough to start).
2. Approve the H1 scope from the extension plan plus this plan's additions for H1 (permission model, seed-script guard, bootstrap path, session design).
3. Start the H1 checklist in `HRIS_EXTENSION_PLAN.md` section 9: `GET /me` with `permissions[]`, `core/pagination.py`, `core/storage.py`, the dashboard endpoint, then the router, query and table libraries and the app shell with the copilot drawer.
4. Pick the first real user group for early feedback (suggestion: the HR team, with leave and payslips as the first thing every employee sees).
5. Nominate the signers for statutory rules (section 9) and start the data audit of what must be migrated.

## 15. Reconciliation with `HRIS_EXTENSION_PLAN.md`

The extension plan was checked against the repository before this section was written. Facts it states about the codebase hold: 23 domain modules, nine migrations, no `router.py` in `employees`, `leave`, `knowledge`, `relations` or `audit`, and the existing chat, voice, interview and notification components.

### Adopted as written
- One service layer behind two doors, and the idea of keeping the agentic surface (`agents/`, `threads`, `voice`, `interviews`) separate from the HRIS tables.
- The per-module endpoint list (sections 2 and 3 of that plan), migrations `0010` to `0013` as the starting schema changes, `GET /me` returning `permissions[]` as the source for navigation and button visibility, the dashboard KPI endpoint, the shared `core/` utilities, the frontend folder layout, the role navigation matrix and the copilot drawer.
- Phases H1 to H7 as stage 1 of the roadmap (section 10).

### Changed, with the reason
| Item in the extension plan | Change | Reason |
|---|---|---|
| Stage 1 in 16 weeks | 20 to 26 weeks as a safer range | The scope (forms, tables, uploads, approvals, payroll console, performance, knowledge, helpdesk, hardening) is large for the stated time, and payroll in particular needs reconciliation time |
| Encryption of `nid_number`, `tin_number`, `bank_account`, the `hr_app` role and timestamp work in H7 (last) | Moved to H3, before any real employee data is loaded; the timestamp conversion is its own migration with a tested rollback | Restricted data is plaintext today; loading real people first and securing it later is the wrong order |
| `GET /analytics/dashboard` cached 60 s in Redis | The cache key must include role and data scope (and the user for personal cards) | A cache keyed only by endpoint could show one role's numbers to another |
| `ui_context` passed to the copilot as hint text | Validate against an allow-list, references only, treated as untrusted data, rights re-checked in the service | Otherwise page content becomes a path for prompt injection or for reading what the caller may not see |
| Payroll adjustments with a `loan` kind | Loans get an instalment schedule table; adjustments apply to draft runs only and need maker-checker on amounts above a configured limit | A single row cannot represent a repayment plan, and bonuses and deductions change pay |
| Salary revision proposal handler | Same, plus segregation of duties: the proposer, approver and payroll preparer are three different people where staffing allows, and the approver sees the old and new amounts | Pay changes are the highest-risk write in the system |
| Web clock-in and clock-out in H2 | Becomes a decision (section 11, item 4), device or CSV first | Buddy punching, location tracking and employee monitoring concerns need a policy before a feature |
| Public careers apply endpoint (optional) | Deferred until after an abuse and privacy review | Spam, malicious files and personal data from strangers |
| Slack or Teams notification delivery | Allowed only with content limited to a title and a link; no personal or pay detail leaves the system | The existing rule that notification bodies carry no sensitive detail |
| Microservice extraction path | Keep the module boundary clean but do not plan the split now | The extension plan itself says it is optional; extra network hops and deployments carry cost with no need yet |
| Charts with a general library | Allowed, but themed with the validated palette and following the project's data-visualisation rules | Keeps the existing accessible chart standard |

### What this plan adds that the extension plan does not cover
Effective-dated history with overlap constraints; segregation of duties and field-level visibility groups; data protection (inventory, consent, retention, subject rights, breach readiness); Bangladesh statutory payroll (tax at source, provident fund, gratuity, workers' fund, bank advice, statutory returns, tax certificates); benefits, claims and a loan schedule; policy acknowledgement, internal e-signature and disciplinary cases; backup, recovery, observability and environments; data migration rehearsals and the payroll parallel run; Bangla support; a risk register and a definition of done.

### What the extension plan adds that this plan lacked
The concrete REST surface per module, the migration-level schema changes, the frontend structure and navigation matrix, the command palette and copilot drawer design, attendance corrections and a biometric webhook with HMAC verification, helpdesk comments and SLAs, notification preferences and delivery tracking, and the specific `ui_context` idea.

### Open items in both plans
- The decisions in section 11 are unanswered.
- Statutory rules have no named signer yet.
- Neither plan has user research: before building screens, watch three or four HR users do a month of work today, so the screens fit the work.
