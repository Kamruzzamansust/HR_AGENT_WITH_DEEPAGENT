# Complete HRIS + Agentic HR Platform — Extension Plan

> **Goal:** Extend this repository from an AI-first HR Assistant into a **complete traditional HRIS web application** where the existing **LangChain Deep Agents HR Assistant, Voice Assistant, AI Interviewer, and Proactive Monitors** operate as first-class **Agentic Services** sharing the exact same domain services, RBAC, approval engine, database, and audit trail.  
> **Grounded in:** [`docs/ARCHITECTURE.md`](./ARCHITECTURE.md) · [`claude_plan.md`](../claude_plan.md) · [`docs/VOICE_PLAN.md`](./VOICE_PLAN.md) · [`docs/INTERVIEW_AGENT_PLAN.md`](./INTERVIEW_AGENT_PLAN.md)

---

## 1. Strategic Architecture: One Core, Two Experiences

You already built ~70% of an enterprise HRIS backend: **23 modular domains**, **9 Alembic migrations**, PostgreSQL Row-Level Security (`hr_rag_reader`, `hr_analytics_ro`, `hr_grievance_reader`, `hr_payroll_reader`), payroll immutability triggers, a transactional Type B Approval Engine with 7 handlers, Celery + Beat proactive monitors, Voice (`LiveKit`), and AI Interviews.

What is missing to become a **full traditional HRIS**:
1. **Traditional HRIS Web Application (`frontend/`):** Currently the React app is only the chat/voice/interview/notification shell. Traditional HR teams and employees also need forms, searchable tables, calendars, Kanban boards, steppers, org charts, and admin consoles.
2. **Complete CRUD & Self-Service REST APIs:** Several existing backend modules (`employees`, `leave`, `knowledge`, `relations`, `audit`) have no `router.py` yet (they were exposed only through agent tools), and several others (`attendance`, `recruitment`, `payroll`, `performance`, `lifecycle`, `approvals`) need standard CRUD/management endpoints alongside their workflow actions.
3. **Traditional HRIS Operational Plumbing:** S3/MinIO object storage (`core/storage.py`), standard pagination/filtering/export, attendance check-in/corrections, master-data admin (departments/designations/shifts/holidays/policies), OIDC login UI, and email/Slack notification delivery.

### Core Principle: Zero Duplicated Business Logic

```mermaid
flowchart TB
    subgraph UI["Unified React + TypeScript Web App"]
        HRIS["Traditional HRIS UI\n(Directory · Leave · Attendance · ATS · Payroll · Performance · Admin)"]
        Copilot["Embedded Agentic Copilot Drawer\n(SSE Chat · ConfirmCards · Voice · Page Context)"]
        Public["Public / External Portals\n(AI Interview Join · Optional Careers Board)"]
    end

    subgraph API["FastAPI Modular Monolith (/api/v1)"]
        HRIS_API["Traditional HRIS REST Routers\n(CRUD · Search · Calendars · Exports · File Uploads)"]
        Agent_API["Agentic Service Layer\n(threads SSE · voice token · interviews · Deep Agents Supervisor + 7 Subagents)"]
    end

    subgraph Core["Shared Domain & Governance Core (Single Source of Truth)"]
        Svc["modules/*/service.py\n(100% of Business Rules & RBAC)"]
        AppEng["Approval Engine (Type B)\n(Four-Eyes · Payload Hash · Atomic Handlers)"]
        Audit["Immutable Audit Trail + Notifications"]
        Storage["Object Storage (MinIO/S3) + Celery/Beat Workers"]
    end

    subgraph DB["PostgreSQL 16 + pgvector + RLS"]
        Data["hr · approval · audit · rag · analytics · app · lg"]
    end

    HRIS --> HRIS_API
    Copilot --> Agent_API
    Public --> HRIS_API & Agent_API
    HRIS_API --> Svc
    Agent_API -- "Thin @tool wrappers" --> Svc
    Svc --> AppEng & Audit & Storage --> DB
```

* **Same rules everywhere:** Submitting leave via the HRIS web form (`POST /api/v1/leave/requests`) calls the exact same `modules/leave/service.py` as asking the AI chat or voice assistant.
* **Agentic Service isolation:** The entire agentic surface (`agents/`, `modules/threads/`, `modules/voice/`, `modules/interviews/`, `voice/`) stays strictly separated from HRIS CRUD modules and never owns business tables — meaning you can run it inside the modular monolith today **and** split it into a standalone microservice later (e.g., on a GPU/AI node) with zero rewrite of HRIS screens or domain tables.
* **Context-aware AI Copilot:** Any HRIS screen can launch the slide-over Copilot drawer pre-seeded with safe page context (e.g., `vacancy_code="VAC-101"` or `month="2026-11"`), turning traditional screens and AI workflows into one seamless product.

---

## 2. Current-State Gap Audit (Module by Module)

Mapping all 23 existing modules in `src/hr_agent/modules/` against full traditional HRIS requirements:

| Domain Module | Already Built | Missing for Full Traditional HRIS |
|---|---|---|
| **`employees`** | Models (`Employee`, `Department`, `Designation`, `Shift`, `Holiday`, `EmploymentHistory`, `EmployeeDocument`, `AppUser`) + `service.py` + `tools.py` | **No `router.py`!** Needs Employee Directory (search/filter/pagination), Employee 360° read/create/update, self-service contact edit, Org Chart endpoint, Employee Documents upload/download, Master Data Admin CRUD (Departments, Designations, Shifts, Holidays) |
| **`leave`** | Full deterministic rules, balance math, team 30% cap, Type B approval handler, agent tools | **No `router.py`!** Needs `GET /leave/balances`, `GET /leave/requests`, `POST /leave/requests/validate`, `POST /leave/requests`, `POST /leave/requests/{id}/cancel`, `GET /leave/calendar` (team/org), `GET/POST/PATCH /leave/policies`, plus daily `pending → used` rollover + annual accrual/carry-forward job |
| **`attendance`** | `POST /attendance/import` (CSV) + self summary tool | Needs `GET /attendance/me`, `GET /attendance/team`, `GET /attendance/org`, Web Clock-In / Clock-Out (`POST /attendance/check-in`, `check-out`), **Attendance Correction Requests** (Type B Approval handler), Shift Roster assignment, HMAC-signed Biometric Webhook |
| **`approvals`** | Full Type B engine + `/pending`, `/{id}`, `/{id}/decide` | Needs `GET /approvals/mine` (requester's own submissions & status), `GET /approvals/history` (past decisions with filters), bulk approve/reject for managers, optional delegation (out-of-office backup approver) |
| **`recruitment`** | Batch CV screening (Celery), applications list/detail, shortlist, AI interviews | Needs Vacancy CRUD (`GET/POST/PATCH /vacancies`), manual Candidate/Application create + CV upload to MinIO, signed CV download, Interview CRUD + interviewer feedback scorecard endpoint, UI trigger for `propose_decision` & candidate message log, optional public Careers apply endpoint |
| **`payroll`** | Runs lifecycle (`draft→validated→approved→handed_to_finance`), preview, discrepancies, export, PDF payslips, RLS + immutability triggers | Needs Salary Structure CRUD (`GET/POST/PATCH /payroll/salary-structures`), Salary Revision proposal endpoint (Type B approval), Salary History list, Employee Payslip Archive (`GET /payslips/me`), **Payroll Adjustments** (bonuses, deductions, arrears, loans), Annual Tax/Earnings Certificate PDF |
| **`performance`** | 13 endpoints (reviews, team, skill gaps, training, PIPs, promotions) | Needs Appraisal Cycle CRUD, Goal/OKR CRUD, Employee Self-Assessment submission, Manager Evaluation write endpoint, Training Program catalog CRUD, Skill & Designation-Skill matrix admin |
| **`lifecycle`** | Workflows, tasks, onboarding start, offboarding preview, completion hooks | Needs UI proposal endpoints for Offboarding (`POST /lifecycle/offboarding/propose`) and Transfers (`POST /lifecycle/transfers/propose`), Workflow Template CRUD, lightweight **IT Asset Tracking** (allocate on onboarding, verify return on offboarding) |
| **`knowledge`** | Hybrid `pgvector` RAG + RLS + ingestion CLI + verification letter | **No `router.py`!** Needs Policy/Document Library CRUD (`GET /knowledge/documents`, `POST /knowledge/documents` upload → MinIO → Celery re-index, `PATCH` activate/supersede/ACL, signed download), HR Letters Generator (`GET /letters/templates`, `POST /letters/generate`) |
| **`relations`** | `HrTicket` model + agent tool | **No `router.py`!** Needs full HR Helpdesk API (`GET /tickets/me`, `GET /tickets` HR queue, `POST /tickets`, `PATCH /tickets/{id}` assign/status/priority, ticket comments, SLA metrics) |
| **`grievances`** | Full restricted intake/list/acknowledge/status + RLS | Add confidential officer notes / meeting scheduling link (keep strict RLS + audit) |
| **`announcements`** | List + draft/publish + approval handler | Add `PATCH`/`DELETE` draft, pin/expiry date, read-acknowledgment tracking |
| **`notifications`** | In-app list + mark read | Add **Email (SMTP/SES) & Slack/MS Teams Celery delivery**, per-user notification preferences, unread count badge endpoint |
| **`analytics` & `insights`** | Guarded SQL views, async monthly HTML/PDF reports, headcount forecast, policy conflicts | Add pre-built Dashboard KPI summary endpoint (`GET /analytics/dashboard`) so HRIS homepages load fast without invoking SQL generation |
| **`monitoring` & `feedback`** | Full Beat monitors, findings, anonymous feedback | Connect directly to HRIS Monitoring & Compliance Dashboard + Employee Anonymous Feedback Form UI |
| **`audit`** | Append-only `audit.events` writer | **No `router.py`!** Needs `GET /audit/events` (filtered, paginated, CSV export for HR Manager / Auditor / Sysadmin) |
| **`identity` & `system`** | Dev login, OIDC token verify, `/me`, `/healthz`, `/readyz` | Expand `GET /me` to return `permissions: list[str]` + employee summary; add **User & Role Admin** (`/admin/users`), **Company Settings** (`/admin/company`), and OIDC PKCE frontend auth flow |
| **`threads`, `voice`, `interviews`** *(Agentic Services)* | Full SSE chat, HITL confirm/resume, LiveKit voice, AI interviews | Keep intact as the **Agentic Service Layer**; add optional `page_context` metadata on `POST /threads/{id}/messages` so the docked Copilot knows which HRIS record/page the user is viewing |

---

## 3. Backend Extension Architecture

### 3.1 Follow Existing `docs/ARCHITECTURE.md` Rules Strictly
Every new traditional HRIS feature follows the exact conventions already established:
* **Thin routers (`modules/<domain>/router.py`):** Pydantic request/response models only → one `service` call → raise `DomainError` subclasses (mapped centrally in `core/errors.py`).
* **Services own all rules & RBAC:** Every public service function starts with `rbac.authorize(ctx, "<perm>")` and enforces data-scoping (self vs. direct reports vs. department vs. org).
* **Shared Cross-Cutting Utilities to Add in `src/hr_agent/core/`:**
  1. **`core/pagination.py`:** Standard `PageParams(page, page_size, q, sort_by, sort_dir)` and generic `Page[T](items, total, page, page_size, pages)` used by every HRIS table endpoint.
  2. **`core/storage.py`:** MinIO / S3 client (`boto3` / `aioboto3`) with server-side encryption, strict MIME + magic-byte + size validation, tenant-prefixed object keys (`docs/`, `cvs/`, `employee_docs/`, `reports/`), and short-lived presigned download URLs gated by RBAC + audit logs.
  3. **`core/export.py`:** Safe streaming CSV export helper (with CSV formula-injection escaping for cells starting with `=`, `+`, `-`, `@`) for Directory, Attendance, Payroll, Recruitment, and Audit tables.
  4. **`core/security.py`:** App-side envelope encryption (Fernet/AES-GCM with KMS or env master key + key-version prefix) for `nid_number`, `tin_number`, `bank_account`, and `grievances.summary`.

### 3.2 Complete New & Expanded REST API Surface (`/api/v1`)

#### A. Identity, Admin & Governance
* `GET /me` → returns `{user_id, employee_id, employee_code, full_name, role, department_id, email, permissions: [...]}` *(single source of truth for frontend navigation & button visibility)*
* `GET /admin/users`, `POST /admin/users`, `PATCH /admin/users/{id}` *(role change, activate/deactivate — audited; cannot self-escalate)*
* `GET /admin/company`, `PATCH /admin/company` *(company profile, work week, grace minutes, statutory rule version viewer)*
* `GET /audit/events`, `GET /audit/events/export` *(paginated filter by actor, role, action, target, status, date range)*

#### B. Core HR, Directory & Org Structure (`modules/employees/router.py`)
* `GET /employees` *(paginated directory; projection depends on role: employees see name/code/dept/designation/email/manager only; HR sees full status/dates/type)*
* `GET /employees/{code}` *(Employee 360° profile — self, manager for reports, HR for org)*
* `POST /employees`, `PATCH /employees/{code}` *(HR only; writes `employment_history` on dept/designation/status change)*
* `PATCH /employees/me/contact` *(self-service phone, address, emergency contact)*
* `GET /employees/{code}/history` *(joining, promotions, transfers)*
* `GET /employees/{code}/documents`, `POST /employees/{code}/documents`, `GET /employees/{code}/documents/{doc_id}/download` *(MinIO upload/download with ACL + expiry tracking)*
* `GET /org/chart` *(tree JSON from CEO down, filterable by department)*
* **Master Data CRUD (HR Manager):** `/departments`, `/designations`, `/shifts`, `/holidays` (`GET`, `POST`, `PATCH`, `DELETE` soft/safe)

#### C. Leave Management (`modules/leave/router.py`)
* `GET /leave/balances/me`, `GET /leave/balances` *(scoped: manager → reports, HR → org)*
* `GET /leave/requests/me`, `GET /leave/requests` *(filter by status, leave_type, department, date range)*
* `POST /leave/requests/validate` *(dry-run policy check before submit)*
* `POST /leave/requests` *(submits + creates Type B approval)*
* `POST /leave/requests/{id}/cancel`
* `GET /leave/calendar` *(who is away by date range for team or department — excludes sick-leave reasons)*
* `GET /leave/policies`, `POST /leave/policies`, `PATCH /leave/policies/{leave_type}` *(HR Manager)*

#### D. Attendance & Shifts (`modules/attendance/router.py`)
* `GET /attendance/me`, `GET /attendance/team`, `GET /attendance/org` *(daily records + monthly summary + late/missing-checkout flags)*
* `POST /attendance/check-in`, `POST /attendance/check-out` *(self-service web clock-in/out using `Asia/Dhaka` clock; prevents check-in on approved leave)*
* `GET /attendance/corrections/me`, `GET /attendance/corrections`, `POST /attendance/corrections` *(missing check-out / wrong punch correction → Type B approval handler `attendance_correction`)*
* `GET /attendance/rosters`, `POST /attendance/rosters` *(shift schedule assignment)*
* `POST /attendance/import` *(existing CSV import)*
* `POST /webhooks/biometric` *(HMAC-SHA256 verified biometric machine punch ingestion)*

#### E. Approvals (`modules/approvals/router.py` — extensions)
* `GET /approvals/pending` *(existing)*
* `GET /approvals/mine` *(requests submitted BY the current user, with live status)*
* `GET /approvals/history` *(past approved/rejected/expired decisions scoped by role)*
* `GET /approvals/{id}`, `POST /approvals/{id}/decide` *(existing)*

#### F. Recruitment / Full ATS (`modules/recruitment/router.py` — extensions)
* `GET /vacancies`, `GET /vacancies/{code}`, `POST /vacancies`, `PATCH /vacancies/{code}`
* `POST /vacancies/{code}/apply` *(multipart CV upload → MinIO → create candidate + application)*
* `GET /applications/{ref}/cv` *(RBAC-checked presigned download + audit)*
* `GET /interviews`, `POST /interviews`, `PATCH /interviews/{id}`, `POST /interviews/{id}/feedback`
* `POST /applications/{ref}/propose-decision` *(offer / rejection → Type B approval)*
* `GET /applications/{ref}/messages` *(drafted & sent candidate communications)*
* Existing screening batch, shortlist, and `/api/v1/interviews/*` AI Voice Interview endpoints plug straight into the same application detail drawer.

#### G. Payroll & Compensation (`modules/payroll/router.py` — extensions)
* `GET /payroll/salary-structures`, `GET /payroll/salary-structures/{code}`, `POST /payroll/salary-structures` *(Payroll Officer / HR Manager)*
* `POST /payroll/salary-revisions/propose` *(Type B approval handler `salary_revision` → updates `salary_structures` + appends `salary_history` atomically)*
* `GET /payroll/salary-history/{code}`
* `GET /payroll/adjustments`, `POST /payroll/adjustments`, `DELETE /payroll/adjustments/{id}` *(bonuses, festival allowance, deductions for draft runs only)*
* `GET /payslips/me` *(list all handed-off payslip months for the signed-in employee)* + existing JSON/PDF payslip download
* `GET /payslips/tax-certificate/{fiscal_year}/pdf` *(annual earnings & tax deducted certificate)*

#### H. Performance & L&D (`modules/performance/router.py` — extensions)
* `GET/POST/PATCH /performance/cycles` *(e.g. `2026-H2`)*
* `GET/POST/PATCH /performance/goals` *(employee/manager OKRs & KPIs)*
* `POST /performance/reviews/{id}/self-assess`, `POST /performance/reviews/{id}/evaluate`
* `GET/POST/PATCH /training/programs` *(L&D course catalog)*
* `GET/POST/PATCH /skills`, `GET/POST /designations/{id}/skills`, `PUT /employees/{code}/skills`

#### I. Lifecycle & Assets (`modules/lifecycle/router.py` — extensions)
* `POST /lifecycle/offboarding/propose`, `POST /lifecycle/transfers/propose`
* `GET/POST/PATCH /lifecycle/templates` *(customizable onboarding/offboarding task templates)*
* `GET/POST/PATCH /assets`, `POST /assets/{id}/assign`, `POST /assets/{id}/return` *(linked to offboarding clearance)*

#### J. Knowledge Base, Letters & Helpdesk (`modules/knowledge/router.py`, `modules/relations/router.py`)
* `GET /knowledge/documents`, `POST /knowledge/documents` *(upload PDF/DOCX → MinIO → Celery `rag.ingest_document`)*, `PATCH /knowledge/documents/{id}` *(activate/supersede/ACL)*, `GET /knowledge/documents/{id}/download`
* `GET /letters/templates`, `POST /letters/generate` *(instant draft for employment verification; Type B approval for salary/experience/relieving letters)*
* `GET /tickets/me`, `GET /tickets` *(HR queue)*, `POST /tickets`, `PATCH /tickets/{id}`, `POST /tickets/{id}/comments`

#### K. Analytics Dashboard Endpoint (`modules/analytics/router.py` — extension)
* `GET /analytics/dashboard` *(role-scoped KPI cards: headcount, active leaves today, pending approvals, open vacancies, attendance rate, open HR tasks, compliance findings — served directly from `analytics.*` views & domain tables, cached 60s in Redis)*

---

## 4. Database Schema Extensions (Migrations `0010`–`0013`)

Your existing 9 migrations already cover ~90% of tables. Add only the clean incremental tables/columns needed for full traditional HRIS workflows:

| Migration | New Tables / Columns | Purpose |
|---|---|---|
| **`0010_hris_core_and_time`** | `hr.attendance_corrections` (`id, employee_id, work_date, requested_check_in, requested_check_out, reason, status, approval_id`), `hr.employee_assets` (`id, asset_tag, category, model, serial_no, assigned_to_id, assigned_on, returned_on, status`), `hr.company_settings` (`key, value_json, updated_by, updated_at`), extra nullable fields on `hr.employees` (`address, emergency_contact_name, emergency_contact_phone, blood_group, archived_at`), `storage_key` on `hr.employee_documents` | Attendance corrections workflow, IT asset allocation/return, self-service profile fields, MinIO document storage |
| **`0011_payroll_and_performance`** | `hr.payroll_adjustments` (`id, run_id, employee_id, kind [bonus|allowance|deduction|loan], amount, note, created_by`), `hr.appraisal_cycles` (`id, code, name, start_date, end_date, status`), `hr.employee_goals` (`id, employee_id, cycle_id, title, target_metric, weight_pct, progress_pct, status`), `self_assessment` + `cycle_id` on `hr.performance_reviews` | Real monthly bonuses/deductions before payroll validation; structured appraisal cycles & goal tracking |
| **`0012_helpdesk_and_notifications`** | `hr.hr_ticket_comments` (`id, ticket_id, author_id, body, is_internal, created_at`), `assigned_to_id` + `priority` + `sla_due_at` on `hr.hr_tickets`, `hr.notification_preferences` (`user_id, email_enabled, slack_enabled, digest_mode`), `hr.notification_deliveries` (`notification_id, channel, status, attempts, last_error`), `storage_key` on `rag.documents` & `hr.candidates` | Full HR helpdesk ticketing with comments/SLAs, multi-channel notification delivery tracking, MinIO keys for policies & CVs |
| **`0013_production_hardening`** | Non-superuser `hr_app` DB role with explicit grants (`audit.events` `INSERT`/`SELECT` only), RLS on `hr.salary_history` + `hr.salary_structures`, encrypted storage format for `nid_number`/`tin_number`/`bank_account`/`grievances.summary`, `TIMESTAMPTZ` migration for timestamps | Enterprise production security baseline before onboarding real employee PII |

---

## 5. Traditional HRIS Frontend Architecture (`frontend/`)

### 5.1 Technology Choices (Minimal & Battle-Tested)
Extend the existing **React 19 + TypeScript + Vite** app in `frontend/` without rewriting it:
* **Routing:** `react-router-dom` (nested layout routes + `<RequirePermission perm="..." />` guards)
* **Server State:** `@tanstack/react-query` (caching, background refresh, pagination, invalidation after mutations/approvals)
* **Tables:** `@tanstack/react-table` (sortable, filterable, paginated HRIS data tables)
* **Forms & Validation:** `react-hook-form` + `zod` (typed forms matching FastAPI Pydantic schemas)
* **Styling & UI Primitives:** Tailwind CSS + lightweight accessible Radix/headless primitives (modals, drawers, tabs, dropdowns, date pickers, toast feedback)
* **Charts:** `recharts` (interactive charts for Analytics & Dashboards; existing server-generated SVG/PDF reports stay for formal monthly packs)
* **Keep Existing Components Intact:** `Chat.tsx`, `ConfirmCard.tsx`, `Voice.tsx`, `Notifications.tsx`, `InterviewJoin.tsx`, `Markdown.tsx`, `sse.ts` become the **Agentic Copilot Drawer & Voice Module** inside the HRIS shell!

### 5.2 Unified App Shell Layout

```text
┌────────────────────────────────────────────────────────────────────────────┐
│ [Meghna HRIS]   [Search employees, policies, actions... ⌘K]  [🔔3] [✨AI] [👤] │
├──────────────────┬───────────────────────────────────────┬─────────────────┤
│ ROLE-AWARE NAV   │ MAIN HRIS WORKSPACE                   │ AI COPILOT      │
│                  │ (Traditional Forms, Tables, Calendars) │ (Collapsible    │
│ • Dashboard      │                                       │  Slide-Over     │
│ • My Space (ESS) │  Example: Leave Management            │  Drawer)        │
│   - Profile      │  ┌──────┬──────┬──────┬──────┐        │                 │
│   - Attendance   │  │Annual│Casual│ Sick │Unpaid│        │ [Chat | Voice]  │
│   - Leave        │  │ 14d  │  8d  │ 12d  │  0d  │        │                 │
│   - Payslips     │  └──────┴──────┴──────┴──────┘        │ Context:        │
│   - Performance  │  [+ Apply Leave]  [Team Calendar]     │ Leave Page      │
│   - Letters/Help │  ┌──────────────────────────────────┐ │                 │
│ • Team (Manager) │  │ Dec 06-10 | Annual | Pending ... │ │ > "Check team   │
│   - Approvals (4)│  │ Oct 12-13 | Casual | Approved .. │ │   overlap next  │
│   - Team Leave   │  └──────────────────────────────────┘ │   week"         │
│   - Team Perf    │                                       │                 │
│ • People & Org   │                                       │ [ConfirmCard]   │
│ • Time & Leave   │                                       │                 │
│ • Recruitment    │                                       │                 │
│ • Payroll        │                                       │                 │
│ • Performance    │                                       │                 │
│ • Policies/Desk  │                                       │                 │
│ • Analytics/Ops  │                                       │                 │
│ • Admin & Audit  │                                       │                 │
└──────────────────┴───────────────────────────────────────┴─────────────────┘
```

### 5.3 Frontend Folder Structure

```text
frontend/src/
├── main.tsx
├── App.tsx                       # Router + QueryClient + AuthProvider
├── lib/
│   ├── api.ts                    # Typed fetch client (auto auth header, 401 handling, file downloads)
│   ├── auth.tsx                  # AuthContext (me + permissions[] + OIDC PKCE / dev login)
│   ├── sse.ts                    # Existing SSE parser
│   └── format.ts                 # Dates (Asia/Dhaka), BDT currency, status badges
├── layout/
│   ├── AppShell.tsx              # Sidebar + Topbar + Outlet + CopilotDrawer
│   ├── Sidebar.tsx               # Permission-driven navigation tree
│   ├── CommandPalette.tsx        # ⌘K quick jump to pages, employees, or "Ask HR Copilot"
│   └── CopilotDrawer.tsx         # Docked slide-over hosting existing Chat.tsx + Voice.tsx
├── components/                   # Reusable HRIS UI primitives + existing agent components
│   ├── ui/                       # Button, DataTable, Modal, Drawer, Badge, StatCard, Tabs, FileDropzone
│   ├── Chat.tsx                  # (existing — now accepts optional pageContext)
│   ├── ConfirmCard.tsx           # (existing)
│   ├── Voice.tsx                 # (existing)
│   ├── Notifications.tsx         # (existing)
│   └── InterviewJoin.tsx         # (existing — mounted at public route /interview/:code?)
└── pages/
    ├── DashboardPage.tsx         # Role-tailored home widgets (ESS / Manager / HR / Payroll / Sysadmin)
    ├── ess/                      # MyProfile, MyAttendance (Clock-In + Corrections), MyLeave, MyPayslips, MyPerformance, MyTickets, FeedbackForm, MyGrievances
    ├── approvals/                # ApprovalsInboxPage (Pending + My Requests + History + Detail Drawer)
    ├── people/                   # EmployeeDirectoryPage, EmployeeDetailPage (360°), OrgChartPage, MasterDataPage
    ├── attendance/               # AttendanceConsolePage, CorrectionsQueuePage, ShiftsPage, BiometricImportPage
    ├── leave/                    # TeamLeaveCalendarPage, LeavePoliciesPage
    ├── recruitment/              # VacanciesPage, PipelineKanbanPage, ScreeningBatchPage, InterviewsPage (incl. AI Interview link & transcript)
    ├── lifecycle/                # WorkflowsPage (Onboarding/Offboarding/Transfer), TaskBoardPage, AssetsPage
    ├── payroll/                  # PayrollRunsPage (Stepper), SalaryStructuresPage, AdjustmentsPage, SettlementPage
    ├── performance/              # AppraisalCyclesPage, ReviewsPage, SkillGapsPage, TrainingPage, PipsPage
    ├── knowledge/                # PolicyLibraryPage (upload/versions/ACL/conflicts), LettersPage
    ├── relations/                # HelpdeskQueuePage, AnnouncementsPage, GrievancesConsolePage
    ├── analytics/                # AnalyticsDashboardPage, ReportStudioPage, MonitoringCompliancePage
    └── admin/                    # UsersRolesPage, AuditLogPage, CompanySettingsPage
```

### 5.4 Role-Based Navigation Matrix (Driven by `GET /me -> permissions`)

| Navigation Section | Employee | Manager | HR Exec | HR Manager | Payroll Officer | Sysadmin |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| **Dashboard** | Self KPIs | Team + Inbox | HR Ops | Executive HR | Payroll Ops | Tech Ops |
| **My Space (ESS)** | Full | Full | Full | Full | Full | Notices/Grievance only |
| **Approvals Inbox** | My Requests | Pending + History | My Requests | Pending + History | My Requests | — |
| **People & Org** | Directory (basic) + Org Chart | + Direct Reports | Full Directory + Lifecycle | Full + Master Data Admin | Comp View only | IT Lifecycle Tasks only |
| **Time & Leave Admin** | — | Team Calendar | Import + Corrections + Org | Full + Leave Policies | OT/Unpaid Feed | — |
| **Recruitment (ATS)** | — | Assigned Vacancies/Interviews | Full ATS + Screening | Full ATS + Decisions | — | — |
| **Payroll** | Own Payslips | Own Payslips | — | Summary + Run Approval | Full Payroll Console | — |
| **Performance & L&D** | Own Goals/Reviews/Training | Team Reviews + Promotions | Org L&D + PIP/Promo Propose | Full + Cycles Admin | — | — |
| **Policies & Helpdesk** | Policy Search + My Tickets | Same | Upload Policies + Ticket Queue | Full + Conflicts + Announcements | Policy Search | — |
| **Grievances Console** | File & View Own | File & View Own | Assigned Cases | All Cases (RLS) | File & View Own | File & View Own |
| **Analytics & Monitoring** | — | — | Reports + Findings | Full + Payroll/Demo + Run Monitors | Payroll Analytics + Pay Anomalies | — |
| **Admin & Audit** | — | — | — | Audit + Company Settings | — | Users/Roles + Tech Audit + Health |
| **AI Copilot (Chat + Voice)** | Docked Drawer | Docked Drawer | Docked Drawer | Docked Drawer | Docked Drawer | Disabled (`403`) |

---

## 6. How the HR Agent Integrates as an "Agentic Service"

To make the traditional HRIS and the AI Agent feel like **one cohesive product** (better than bolt-on chatbots):

1. **Page-Aware Copilot Context:**
   * When the user clicks **✨ Ask HR Copilot** while viewing `VAC-101` (Recruitment), `EMP-102` (Employee 360°), or `2026-11` (Payroll Preview), the frontend passes an optional `ui_context: { page, entity_type, entity_ref }` metadata object on `POST /api/v1/threads/{id}/messages`.
   * The backend injects it strictly as **read-only hint text** (never bypassing RBAC or altering `HRRequestContext`).
2. **Action Deep-Links Between Copilot & HRIS Screens:**
   * When the agent creates a Type B approval (`APR-311`), drafts a letter, finishes a monthly report, or flags a CV prompt injection, the response includes a structured link/reference that navigates directly to the corresponding HRIS page (`/approvals/311`, `/recruitment/applications/APP-0018`, `/analytics/reports/...`).
3. **Human-Only Actions Stay in the HRIS UI:**
   * Approvals (`decide`), Payroll Run execution/hand-off, Grievance resolution, Employee termination, and Master Data changes remain **HRIS UI-only** (no LLM tool), preserving your existing zero-trust safety guarantees.
4. **Clean Microservice Extraction Path (Future-Proofing):**
   * Today: single FastAPI process + Celery worker + Voice worker (fast dev, zero network hops, transactional simplicity).
   * Tomorrow (if traffic or GPU isolation demands it): split `agents/` + `modules/threads/` + `voice/` + `interviews/` into an `hr-agent-service` container that calls the `hris-core-api` over internal mTLS/HTTP forwarding the user's verified JWT. Because every tool is already a thin wrapper over `service.py` with typed Pydantic schemas, extraction requires **zero frontend or DB schema changes**.

---

## 7. Phased Implementation Roadmap

Build incrementally so **every phase ships a working, tested slice** without breaking any of your existing backend/agent/voice tests.

| Phase | Target Scope | Backend Deliverables | Frontend Deliverables | Exit Criteria |
|---|---|---|---|---|
| **H1: HRIS Shell & Platform Foundations** *(Weeks 1–2)* | App shell, permissions contract, MinIO storage, pagination | Expand `GET /me` (`permissions[]`); add `core/pagination.py`, `core/storage.py` (MinIO), `core/export.py`; add `GET /analytics/dashboard`; add `ui_context` hint to `/threads/{id}/messages` | Install Router + React Query + TanStack Table + Tailwind; build `AppShell`, permission-driven `Sidebar`, `CommandPalette`, role `DashboardPage`, and dock existing `Chat`/`Voice`/`Notifications` into `CopilotDrawer` | Login lands on role-specific HRIS Dashboard; Copilot drawer works from every route; all existing backend + frontend tests green |
| **H2: Employee Self-Service (ESS) & Manager Approvals** *(Weeks 3–4)* | Daily employee & manager workflows | New routers: `modules/leave/router.py`, `modules/relations/router.py` (tickets), `modules/employees/router.py` (self/contact); expand `approvals/router.py` (`/mine`, `/history`) and `attendance/router.py` (`/me`, `/team`, `check-in`/`check-out`, corrections + `0010`) | ESS screens: My Profile, My Attendance (Clock-In + Correction form), My Leave (Balances + Apply form + History), My Payslips, My Tickets, Anonymous Feedback; Manager screens: **Approvals Inbox** (Pending/Mine/History + 1-click Approve/Reject) & Team Leave Calendar | Employee applies for leave via UI → Manager approves in Approvals Inbox → balance & attendance update; works identically via Copilot |
| **H3: Core HR, Org Admin & Lifecycle** *(Weeks 5–6)* | HR People Ops & Master Data | Complete `employees/router.py` (Directory, Employee 360°, Create/Edit, History, Docs upload to MinIO, Org Chart, Depts/Designations/Shifts/Holidays CRUD); add `lifecycle` proposals + templates + IT `employee_assets`; biometric webhook | Employee Directory table + CSV export, Employee 360° tabbed view, Interactive Org Chart, Master Data Admin screens, Attendance CSV Import & Corrections Queue, Onboarding/Offboarding/Transfer Tracker + IT Asset board | HR creates employee → starts onboarding → IT/Admin/HR complete tasks in UI → employee activates cleanly |
| **H4: Full ATS / Recruitment Suite** *(Weeks 7–8)* | End-to-end hiring UI + AI Interviews | Complete `recruitment/router.py` (Vacancy CRUD, CV upload → MinIO, signed CV download, Interview CRUD + scorecards, proposal trigger, message history) | Vacancies Manager, Kanban Candidate Pipeline, Batch CV Upload & Screening Monitor (highlighting prompt-injection flags for human review), Interview Scheduler + AI Interview link generator & transcript viewer | Full hiring funnel runs from Vacancy creation → CV upload → async screening → shortlisting → AI/human interview → HR Manager offer approval |
| **H5: Payroll, Compensation & Performance/L&D** *(Weeks 9–11)* | Payroll console + Appraisal cycles | Migration `0011` (`payroll_adjustments`, `appraisal_cycles`, `employee_goals`); salary structure & revision proposal endpoints; self-assessment & manager review write endpoints; training & skill catalog CRUD | Payroll Run Stepper (`Draft → Discrepancies → Validate → Submit → Hand-off → Export`), Salary Structures & Revision UI, Adjustments/Bonuses modal; Appraisal Cycles, Goals, Review forms, Skill-Gap Matrix, Training & PIP screens | Payroll Officer runs a month end-to-end in UI with zero discrepancies → HR Manager approves → employees download PDF payslips |
| **H6: Knowledge Library, Helpdesk, Relations & Ops Control Center** *(Weeks 12–13)* | Policies, tickets, grievances, analytics & monitors | New `modules/knowledge/router.py` (upload PDF/DOCX → MinIO → Celery re-index, versioning, ACLs, letters); migration `0012` (ticket comments + SLAs); connect existing `monitoring`, `insights`, `grievances`, `announcements`, `feedback` APIs | Policy & Document Library UI, Letter Generator, HR Helpdesk Queue with comments/SLAs, Announcements Publisher, Restricted Grievance Console, Analytics & Monthly Report Studio, Proactive Monitoring & Compliance Dashboard | HR uploads a new policy PDF in UI → indexed automatically via Celery → immediately citable by `hr-knowledge` with RLS enforced |
| **H7: Production Hardening, Multi-Channel & Admin** *(Weeks 14–16)* | Go-live readiness | Migration `0013` (non-superuser `hr_app` role, `audit.events` append-only grants, column encryption, `TIMESTAMPTZ`); `modules/audit/router.py`; `/admin/users` & `/admin/company`; Celery Email (SMTP/SES) + Slack/Teams notification channels; dedicated test DB; daily `pending → used` leave rollover Beat job | OIDC PKCE login flow (replacing dev login in prod), Admin Users & Roles screen, Audit Log Explorer + CSV export, Company Settings & Statutory Rules viewer, Notification Preferences | Security pen-test / RBAC matrix audit passes; OIDC login live behind Nginx reverse proxy; CI (`ruff`, `pytest`, `tsc`, `vitest`, `alembic check`) green |

---

## 8. Key Engineering Decisions to Confirm Before Phase H1

1. **Frontend UI Library:** Tailwind CSS + lightweight Radix/shadcn-style primitives *(recommended — fast, clean, zero heavy lock-in)* vs. a full enterprise kit like Ant Design / MUI.
2. **External Integrations Scope:**
   * Email provider for notifications & candidate letters: SMTP / AWS SES / Resend?
   * Do you want a **public Careers Job Board** (unauthenticated apply page) in Phase H4, or internal HR-uploaded CVs only?
   * Do employees clock in/out via the **Web HRIS**, or strictly via biometric device CSV/webhook?
3. **Production Deployment Target:** Single Docker Compose host (Nginx + FastAPI + Celery + Beat + Voice + Postgres + Redis + MinIO) vs. Kubernetes?
4. **Data Residency & Language:** Confirm whether Bangla UI localization (`i18n`) and Bangla policy/voice support are needed in Phase H1–H2 or post-MVP (affects `EMBED_MODEL`, STT language setting, and TTS engine).

---

## 9. Immediate First Step (Phase H1 Kickoff Checklist)

1. Add `permissions: list[str]` + `employee_code` + `full_name` to `GET /api/v1/me` (`modules/identity`).
2. Add `src/hr_agent/core/pagination.py`, `src/hr_agent/core/storage.py` (MinIO), and `GET /api/v1/analytics/dashboard`.
3. Install `react-router-dom`, `@tanstack/react-query`, `@tanstack/react-table`, and Tailwind CSS in `frontend/`, build `AppShell` + role-driven `Sidebar` + `CopilotDrawer` wrapping the existing `Chat.tsx` and `Voice.tsx`, and verify `npm test && npm run typecheck && pytest`.
