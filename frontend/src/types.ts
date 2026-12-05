export type Role = "employee" | "manager" | "hr_executive" | "hr_manager" | "payroll_officer" | "sysadmin";
export interface Me {
  user_id: string; employee_id: number; role: Role; email: string;
  employee_code: string | null; full_name: string | null; department: string | null;
  permissions: string[]; // decides what the app shows; the server checks every action again
  can_use_assistant: boolean;
}
export interface DashboardCard { key: string; label: string; value: number }
export interface ThreadItem { thread_id: string; title: string; created_at: string }
export interface ChatMessage { role: "user" | "assistant"; content: string }
export interface ThreadState { messages: { role: "human" | "ai" | string; content: string }[]; pending_confirmation: boolean }
export interface VoiceToken { url: string; token: string; room: string; expires_in: number }
export type InterviewLanguage = "en" | "bn";
export interface InterviewInfo { state: "early" | "open" | "closed" | "done"; vacancy_title: string; scheduled_at: string; opens_at: string; minutes: number; languages: InterviewLanguage[] }
export interface InterviewJoin { url: string; token: string; room: string; minutes: number; seconds_left: number; language: InterviewLanguage }
export interface Notice { id: number; kind: string; title: string; body: string; ref: string | null; created_at: string; read: boolean }

/** What the human must confirm before the assistant acts (LangChain human-in-the-loop interrupt). */
export interface ActionRequest { name: string; args: Record<string, unknown>; description?: string }

export type StreamEvent =
  | { event: "token"; data: { text: string } }
  | { event: "status"; data: { agent: string; step: string[] } }
  | { event: "confirm_required"; data: { interrupts: unknown[] } }
  | { event: "error"; data: { message: string; type?: string } }
  | { event: "done"; data: Record<string, never> };

export interface LeaveBalance { leave_type: string; year: number; entitled: number; used: number; pending_or_upcoming: number; available: number }
export interface LeaveRow { id: number; leave_type: string; start_date: string; end_date: string; days: number; half_day?: boolean; status: string }
export interface LeaveIn { leave_type: string; start_date: string; end_date: string; reason?: string; half_day?: boolean }
export interface LeaveCheck { ok: boolean; errors: string[]; warnings: string[]; days?: number; approver?: string; [k: string]: unknown }
export interface LeaveSubmit { submitted: boolean; errors?: string[]; warnings?: string[]; [k: string]: unknown }
export interface Away { employee_code: string; employee_name: string; start_date: string; end_date: string; status: string }
export interface MyRequest { id: number; type: string; status: string; created_at: string; decided_at: string | null }
export interface PendingApproval { id: number; type: string; required_role: string; created_at: string; expires_at?: string | null; [k: string]: unknown }
export interface MyRecord {
  employee_code: string; full_name: string; email: string | null; phone: string | null; department: string | null; designation: string | null;
  manager: string | null; work_location: string | null; join_date: string | null; employment_type: string | null; status: string;
}
export interface Ticket { ticket_id: number; subject: string; category: string; status: string; opened: string; resolved: string | null }
export interface AttendanceMonth {
  month: string; days_recorded: number; by_status: Record<string, number>; late_dates: string[]; missing_checkout_dates: string[];
  overtime_minutes: number; worked_minutes: number; note: string;
}

export interface Page<T> { items: T[]; total: number; page: number; page_size: number }
export interface PersonCard {
  employee_code: string; full_name: string; email: string | null; department: string | null; designation: string | null;
  manager_code: string | null; manager: string | null; work_location: string | null; status?: string; join_date?: string; employment_type?: string;
}
export interface Profile extends PersonCard {
  sections: string[]; direct_reports: { employee_code: string; full_name: string }[];
  employment?: Record<string, string | null>; history?: Record<string, string | null>[];
  personal?: Record<string, string | null>; documents?: Record<string, string | null>[]; restricted?: Record<string, string | null>;
}
export interface OrgNode { employee_code: string; full_name: string; designation: string | null; department: string | null; manager_code: string | null }
export interface MasterData {
  departments: { id: number; code: string; name: string }[];
  designations: { id: number; title: string; department_code: string | null; level: number; gross_min?: number; gross_max?: number }[];
  shifts: { id: number; name: string; start_time: string; end_time: string }[];
  holidays: { date: string; name: string }[];
  skills: { name: string; category: string }[];
}
export interface NewEmployee {
  full_name: string; email: string; phone: string; gender: string; date_of_birth: string; department_code: string; designation_id: number;
  manager_code?: string; shift_id?: number; work_location: string; join_date: string; employment_type: string; contract_end?: string;
  nid_number?: string; tin_number?: string; bank_account?: string;
}

export interface Workflow { id: number; kind: string; employee_code: string; status: string; tasks_done: number; tasks_total: number; overdue_tasks: number; started_at: string; completed_at: string | null }
export interface Task { id: number; title: string; owner_department: string; due_date: string; status: string; overdue: boolean; workflow_id: number | null; workflow_kind: string | null; employee_code: string | null }
export interface WorkflowDetail extends Workflow { params: Record<string, unknown>; tasks: Task[] }
export interface Asset { id: number; asset_tag: string; category: string; description: string; serial_no: string | null; status: string; holder_code: string | null; holder_name: string | null; assigned_on: string | null }

export interface VacancyRow { code: string; title: string; status: string; openings: number; required_skills: string[]; min_experience_years: number; applications: number; screened: number }
export interface VacancyIn { title: string; department_code: string; hiring_manager_code: string; openings: number; status: string; required_skills: string[]; min_experience_years: number; salary_min: number; salary_max: number }
export interface BoardCard { application_ref: string; candidate_ref: string; score: number | null; applied_on: string; skills: string[]; needs_human_review: boolean; screened: boolean }
export interface VacancyDetail extends Omit<VacancyIn, "salary_min" | "salary_max"> {
  code: string; salary_min?: number; salary_max?: number; opened_on: string; department: string; hiring_manager: string; board: Record<string, BoardCard[]>;
}
export interface ApplicationDetail {
  application_ref: string; candidate_ref: string; vacancy: string; vacancy_title: string; status: string; score: number | null; screened: boolean; skills: string[];
  years: number | null; degree: string | null; missing_skills: string[]; flags: string[]; needs_human_review: boolean; summary: string | null; advisory: string;
}
export interface CandidateView {
  candidate_ref: string; full_name: string; email: string; phone: string; source: string; has_cv: boolean;
  interviews: { id: number; scheduled_at: string; mode: string; status: string; rating: number | null; feedback: string | null; interviewer: string }[];
  ai_interviews: { id: number; scheduled_at: string; status: string; end_reason: string | null; invite_status: string }[];
}
export interface MyInterview { id: number; application_ref: string; vacancy: string; vacancy_title: string; scheduled_at: string; mode: string; status: string; feedback_due: boolean }
export interface Transcript { interview_id: number; status: string; end_reason: string | null; turns: { seq: number; speaker: string; text: string }[] }

export interface PayrollRun { id: number; period: string; status: string; rules_version: string | null; employees: number; total_gross: number; total_net: number;
  prepared_at: string | null; validated_at: string | null; approved_at: string | null; handed_off_at: string | null }
export interface PayrollPreview { period: string; rules_version: string; employees: number; total_gross: number; total_net: number; [k: string]: unknown;
  left_out: { employee_code: string; reason: string; benefit_lines?: { kind: string; amount: number }[] }[];  // benefit_lines: a joiner's plan cover this month
  stored_run: { status: string; records: number; matches: number; employees_with_differences: number } | null }
export interface Discrepancies { period: string; run_status: string; count: number; discrepancies: { employee_code: string; kind: string; difference: number; detail: string }[]; note: string }
export interface SlipRow { period: string; year: number; month: number; month_name: string; net_pay: number }
export interface Salary { employee_code: string; full_name: string; designation: string; pay_band: { min: number; max: number };
  current: { basic: number; house_rent: number; medical: number; conveyance: number; gross: number; effective_from: string } | null;
  scheduled: { effective_date: string; new_gross: number; reason: string | null }[];
  history: { effective_date: string; old_gross: number | null; new_gross: number; reason: string }[] }

export interface ReviewCycle { code: string; name: string; period_start: string; period_end: string; self_due: string; manager_due: string; status: string;
  forms?: number | null; self_done?: number | null; manager_done?: number | null; calibrated?: number | null }
export interface ReviewCycleIn { code: string; name: string; period_start: string; period_end: string; self_due: string; manager_due: string }
export interface Goal { id: number; title: string; measure: string; weight: number; progress: number; status: string; parent_goal_id?: number | null; parent_title?: string | null; last_checkin?: string | null }
export interface GoalIn { title: string; measure: string; weight: number; progress: number; status: string; parent_goal_id?: number | null }
export interface ReviewView { form_id: number; status: string; self_rating: number | null; self_comment: string | null; self_submitted_at: string | null;
  manager_rating?: number | null; manager_comment?: string | null; kpi_achievement_pct?: number | null; final_rating?: number | null; calibration_note?: string | null; goals: Goal[] }
export interface MyReview extends ReviewView { cycle: ReviewCycle }
export interface ReviewForm extends ReviewView { cycle: string; cycle_status: string; self_due: string; employee_code: string; full_name: string; reviewer: boolean; has_reviewer: boolean; can_finalize: boolean }
export interface TeamReview { form_id: number; employee_code: string; full_name: string; status: string; self_rating: number | null; manager_rating: number | null; final_rating: number | null; goals: number }
export interface CycleForm { id: number; code: string; full_name: string; dept: string | null; manager: string | null; status: string; self_rating: number | null;
  manager_rating: number | null; kpi_achievement_pct: number | null; final_rating: number | null; calibration_note: string | null; emp_status: string; own: boolean }
export interface CycleDetail extends Omit<ReviewCycle, "forms"> { forms: CycleForm[]; rating_spread: Record<"manager_rating" | "final_rating", Record<string, number>> }

export interface TicketComment { id: number; body: string; internal: boolean; at: string; author: string; from_hr: boolean }
export interface TicketView { ticket_id: number; subject: string; details: string | null; category: string; status: string; priority: string; opened: string;
  due_at: string | null; resolved: string | null; assignee: string | null; assignee_code: string | null; employee_code: string | null; employee_name: string | null; comments: TicketComment[] }
export interface QueueRow { ticket_id: number; subject: string; category: string; status: string; priority: string; opened: string; due_at: string | null; overdue: boolean;
  first_response_at: string | null; resolved: string | null; employee_code: string; employee_name: string; assignee: string | null }
export interface PolicyDoc { id: number; title: string; category: string; version: string; effective_date: string; is_active: boolean; classification: string;
  allowed_roles: string[]; index_status: string; uploaded_at: string | null; supersedes_id: number | null; file_type: string; requires_ack: boolean;
  ack_due_on: string | null; ack_signature: boolean; acknowledged: boolean }
export interface PolicyUploadIn { title: string; category: string; version: string; effective_date: string; classification: string; allowed_roles: string[]; supersedes_id: number | null; requires_ack: boolean }
export interface Announcement { id: number; title: string; body: string; audience: string; published_at: string | null }
export interface AnnouncementDraft { id: number; title: string; body: string; audience: string; status: string; created_at: string; author: string; approval_id: number | null }

export interface AckStatus { id: number; title: string; version: string; requires_ack: boolean; ack_due_on: string | null; ack_signature: boolean; overdue: boolean; expected: number; acknowledged: number; pending: { employee_code: string; full_name: string; department: string | null }[] }
export interface SkillGaps { employee_code: string; designation: string; required_skills: number; gaps: { skill: string; required: number; current: number; gap: number }[] }
export interface TrainingItem { employee_code: string; programme: string; due_date: string; status: string; days_overdue: number; record_id: number }
export interface TrainingList { as_of: string; overdue: number; count: number; items: TrainingItem[]; truncated: boolean }
export interface TrainingReport { as_of: string; note: string; programmes: { programme: string; assigned: number; completed: number; overdue: number; completion_pct: number }[];
  departments: { department: string; employees: number; assigned: number; completed: number; overdue: number; completion_pct: number }[] }
export interface Pip { started_on: string; ends_on: string; status: string; reason: string; days_left: number | null; review_due: boolean }
export interface Pips { employee_code: string; active: Pip[]; past: Pip[] }
export interface ActivePip { employee_code: string; started_on: string; ends_on: string; days_left: number; review_due: boolean }
export interface Recommendations { recommendations: { programme: string; duration_hours: number; why: string }[]; skills_with_no_programme: string[]; note: string }
export interface AppraisalSummary { facts: { latest: { cycle: string; kpi_achievement_pct: number; rating: number; rating_label: string } | null; active_pip: boolean; skill_gaps: number; overdue_mandatory_training: number } }

export interface GrievanceCase { case_code: string; category: string; severity: string; status: string; created_at: string; acknowledged: boolean; acknowledge_by: string | null;
  acknowledge_overdue: boolean; resolved_at: string | null; assigned_to_me: boolean; employee_code: string | null }
export interface GrievanceFile extends GrievanceCase { employee_name: string; department: string | null; officer: string; officer_code: string; notes: { body: string; at: string; author: string }[] }
export type ColumnType = "text" | "int" | "numeric" | "date" | "bool";
export interface AnalyticsView { view: string; description: string; columns: { name: string; type: ColumnType; meaning: string }[] }
export interface QueryResult { views: string[]; columns: string[]; rows: unknown[][]; row_count: number; truncated: boolean }
export interface MonthlyReport { month: string; variant: string; sections: string[]; files: Record<string, string>; links: Record<string, string>; headline: Record<string, string>; highlights: string[] }
export interface ReportJob { job_id: number; month: string; status: string; report: MonthlyReport | null; error: string | null }
export interface MonitorRow { monitor: string; open_findings: number; last_run: string | null; last_status: string; last_found: number | null }
export interface Finding { id: number; monitor: string; employee_code: string | null; ref: string | null; severity: string; detail: string; rules_version: string; status: string;
  first_seen: string; last_seen: string; acknowledged: boolean; note: string | null }
export interface Forecast { method: string; as_of: string; headcount_now: number; forecast: { month: string; headcount: number; low: number; high: number; joiners: number; leavers: number }[];
  expected_leavers_in_period: number; replacement_hires_to_hold_headcount: number; caveat: string }
export interface PolicyConflicts { checked_topics: number; conflicts: { topic: string; unit: string; statements: { document: string; version: string; section: string; value: number; clause: string }[];
  suggested_source: string; decision: string }[] }
export interface FeedbackSummary { responses: number | null; shown: boolean; reason?: string; average_rating?: number; topics_hidden_small_group?: number | null;
  topics: { topic: string; responses: number; average_rating: number; low_ratings_pct: number; average_sentiment: number | null; common_words: [string, number][] }[];
  by_month?: { month: string; responses: number; average_rating: number }[]; note?: string }

export interface AuditRow { id: number; ts: string; role: string | null; action: string; target: string | null; status: string; meta: unknown; actor_code: string | null; actor_name: string | null }
export interface LoginRow { user_id: number; email: string; role: string; is_active: boolean; employee_code: string; full_name: string; employee_status: string; role_change_pending: boolean }
export interface UserResult { user_id: number; role: string | null; approval_id: number | null; status: string }

// ---- offers, hiring and the careers page (phase R) ----
export interface OfferTerms { designation_id: number; monthly_gross: number; start_date: string; probation_months: number }
export interface OfferView {
  offer_id: number; status: "approved" | "sent" | "accepted" | "declined" | "withdrawn" | "hired"; designation: string; monthly_gross: number; start_date: string;
  probation_months: number; respond_by: string; sent_at: string | null; responded_at: string | null; employee_code: string | null; letter: string;
}
export interface HireIn {
  email: string; phone?: string; gender: "female" | "male" | "other"; date_of_birth: string; shift_id?: number; work_location: string;
  employment_type: "permanent" | "contract"; contract_end?: string; nid_number?: string; tin_number?: string; bank_account?: string;
}
export interface OfferInfo { state: "open" | "accepted" | "declined" | "expired" | "closed"; vacancy_title: string; respond_by: string; letter: string }
export interface CareersVacancy { code: string; title: string; department: string; openings: number; required_skills: string[]; min_experience_years: number; opened_on: string }

// ---- phase D: goals, feedback, courses, budgets ----
export interface ManagerGoal { id: number; title: string; measure: string }
export interface Checkin { progress: number; note: string; at: string; by: string }
export interface FeedbackNote { kind: "recognition" | "suggestion"; text: string; at: string; from?: string | null; to?: string | null }
export interface Pending360 { request_id: number; cycle_code: string; cycle_name: string; about: string; about_code: string }
export interface Results360 { asked: number; answered: number; min_answers_to_show: number; cycle_open: boolean; visible: boolean;
  answers: { from?: string | null; status?: string | null; strengths: string | null; improve: string | null; rating: number | null }[] }
export interface Course { program_id: number; name: string; category: string; mandatory: boolean; duration_hours: number; cost: number; provider: string | null; my_status: string | null }
export interface MyTraining { record_id: number; programme: string; status: string; due_date: string; completed_on: string | null; has_certificate: boolean; certificate_expires: string | null }
export interface BudgetRow { department_code: string; department: string; year: number; budget: number | null; committed: number; pending: number; remaining: number | null }


// ---- phase P: pay policy, adjustments, final settlement ----
export type Separation = "resignation" | "termination" | "dismissal" | "retirement" | "death" | "contract_end";
export type PayBase = "basic" | "gross";
/** months_per_year: a month is 30 days of the base (45 days = 1.5); the screen edits it in days. */
export interface GratuityTier { from_years: number; months_per_year: number }
export interface PayPolicy {
  salary_structure: { method: "percent_of_gross" | "fixed_allowances"; basic_percent: number; house_rent_percent: number; medical_percent: number;
    house_rent_percent_of_basic: number; fixed_medical: number; fixed_conveyance: number };
  provident_fund: { enabled: boolean; base: PayBase; employee_percent: number; employer_percent: number; employer_share_vests_after_years: number; members: "all" | "confirmed" };
  gratuity: { enabled: boolean; base: PayBase; tiers: GratuityTier[]; min_service_years: number;
    count_part_year_over_months: number | null; not_for: Separation[]; by_separation?: Partial<Record<Separation, GratuityTier[]>> };
  festival_bonus: { enabled: boolean; base: PayBase; months: number; min_service_months: number };
  performance_bonus: { enabled: boolean; base: PayBase; months_by_rating: Partial<Record<"1" | "2" | "3" | "4" | "5", number>> };
  profit_bonus: { enabled: boolean; method: "months_of_base" | "equal_share_of_pool"; base: PayBase; months: number; min_service_months: number };
  separation_pay_base: PayBase;
  separation_pay_months: Partial<Record<Separation, number>>;
  adjustment_approval_above: number;
  payment_files: { delimiter: "," | ";" | "|" | "tab"; header_row: boolean; reference: string; bank_columns: FileColumn[]; wallet_columns: FileColumn[] };
  journal_accounts: Record<JournalAccount, string>;
  wppf: { enabled: boolean; percent_of_profit: number; participation_percent: number; welfare_percent: number; foundation_percent: number;
    cash_percent_of_participation: number; min_service_months: number; excluded_codes: string[] };
  overtime: { enabled: boolean; max_level: number; base: PayBase; multiplier: number; hours_per_month: number; daily_cap_minutes: number;
    weekly_cap_minutes: number; requires_approval: boolean };
  leave_encashment: { enabled: boolean; leave_type: string; max_days: number; base: PayBase; days_per_month: number };
  claims: { enabled: boolean; hr_approval_above: number; expense_max_per_claim: number; medical_yearly_cap: number; claim_within_days: number };
  loans: { enabled: boolean; max_multiple_of_basic: number; max_months: number; max_instalment_percent_of_gross: number };
}
export type FileField = "employee_code" | "account_name" | "account_number" | "routing_number" | "wallet_provider" | "wallet_number" | "amount" | "reference";
export interface FileColumn { header: string; field: FileField }
export type JournalAccount = "salary_expense" | "employer_pf_expense" | "net_pay_payable" | "tax_payable" | "pf_payable" | "other_deductions" | "reimbursement_expense" | "staff_loans_receivable"
  | "benefit_premiums_payable" | "gratuity_expense" | "gratuity_liability";
export interface PolicyView { version: number; policy: PayPolicy; presets: string[]; set_by: string | null; set_at: string | null }
export interface AdjustmentRow { id: number; employee_code: string; employee_name: string; kind: string; amount: number; deduction: boolean; note: string; status: string; approval_id: number | null }
export interface SettlementLine { item: string; amount: number; detail: string }
export interface SettlementEstimate { employee_code: string; separation_type: Separation; last_working_day: string; completed_years: number; gross: number;
  lines: SettlementLine[]; total: number; policy_version: number; note: string }
export interface SettlementRow { id: number; employee_code: string; employee_name: string; separation_type: Separation; last_working_day: string; total: number;
  status: string; lines: SettlementLine[]; created_at: string; approved_at: string | null }
export interface ProvidentFund { offered: boolean; own: number; company: number; months: number; note: string }

export interface BonusResult { kind: string; year: number; month: number; people: number; total: number; approval_limit: number; note: string;
  lines: { employee_code: string; employee_name: string; amount: number; detail: string }[];
  separate: { employee_code: string; employee_name: string; amount: number; detail: string }[] }
export interface TaxSlab { size: number | null; rate: number }
export interface TaxRules {
  thresholds: Record<TaxCategory, number>; parent_of_disabled_extra: number; senior_age: number; slabs: TaxSlab[];
  salary_exempt_fraction: number; salary_exempt_cap: number; minimum_tax: number;
  rebate: { percent_of_income: number; percent_of_investment: number; cap: number }; employer_pf_taxable: boolean;
}
export type TaxCategory = "general" | "female_or_senior" | "disabled" | "third_gender" | "freedom_fighter";
export interface TaxYear { code: string; rules: TaxRules; source: string; set_by: string | null; updated_at: string }
export interface TaxProfile { employee_code: string; employee_name?: string | null; tax_year?: string | null; category: TaxCategory | null; parent_of_disabled: boolean; declared_investment: number }
export interface TaxProjection { tax_year: string; available: boolean; note: string; category?: TaxCategory; income?: number; exempt?: number; taxable?: number;
  threshold?: number; rebate?: number; tax?: number; deducted_so_far?: number; months_paid?: number; declared_investment?: number }
export interface PfReturn { fund_year: string; rate: number; members: number; total: number; credited_by: string | null; credited_at: string | null; status: "pending" | "credited" }
export type TerminationReason = "misconduct" | "performance" | "redundancy" | "other";
export interface Termination { id: number; employee_code: string; employee_name: string; reason: TerminationReason; details: string; last_working_day: string;
  notice: "worked" | "paid"; status: string; hr_note: string | null; requested_by: string; reviewed_by: string | null; created_at: string; mine: boolean; separation_type: Separation }
export interface PaymentDetails { employee_code: string; method: "bank" | "bkash" | "nagad" | "rocket" | null; routing_number: string | null;
  account_number: string | null; wallet_number: string | null; updated_at: string | null; pending_approval_id: number | null }
export interface PaymentFile { id: number; kind: "bank" | "wallet"; status: "pending" | "approved" | "rejected" | "downloaded"; people: number; total: number;
  requested_by: string; created_at: string; downloaded_at: string | null; sha256: string | null; mine: boolean }
export interface Reconciliation { period: string; fields: string[]; tolerance: number; compared: number; people_with_differences: number;
  differences: { employee_code: string; field: string; old: number; run: number; difference: number }[]; only_in_old: string[]; only_in_run: string[];
  reconciled: boolean; totals: Record<string, { old: number; run: number }> }
export interface WppfYear { id: number; fund_year: string; net_profit: number; contribution: number; participation: number; welfare: number; foundation: number;
  cash: number; members: number; share: number; status: "pending" | "approved" | "rejected"; proposed_by?: string | null; created_at?: string | null; approval_id?: number | null }
export interface JobOn { employee_code: string; full_name?: string | null; department_code?: string | null; department?: string | null; designation?: string | null;
  manager_code?: string | null; manager?: string | null; shift?: string | null; work_location?: string | null; since?: string | null; change?: string | null; gross?: number | null }
export interface PersonOn extends JobOn { date: string; employed: boolean; pay_policy_version?: number | null; note?: string | null }
export interface OrgOn { date: string; people: JobOn[]; pay_policy_version: number | null; note: string }
export interface JobRecord { valid_from: string; valid_to: string | null; department: string | null; designation: string | null; manager_code: string | null;
  manager: string | null; shift: string | null; work_location: string; change: string }

// ---- S1: rosters, overtime approval, leave encashment ----
export interface RosterDay { date: string; shift_id: number | null; shift: string | null; day_off: boolean; rostered: boolean }
export interface ShiftOption { id: number; name: string; start: string | null; end: string | null }
export interface RosterWeek { start: string; end: string; dates: string[]; shifts: ShiftOption[]; closed_months: string[];
  people: { employee_code: string; employee_name: string; days: RosterDay[] }[] }
export interface RosterEntry { employee_code: string; work_date: string; shift_id: number | null; day_off: boolean }
export interface MyRoster { start: string; days: { date: string; shift: string | null; start: string | null; end: string | null; day_off: boolean }[] }
export interface OvertimeRow { employee_code: string; employee_name: string; recorded: number; approved: number; counted: number; eligible: boolean; waiting: number }
export interface OvertimeMonth { month: string; closed: boolean; requires_approval: boolean; rule: string; people: OvertimeRow[] }
export interface EncashLine { employee_code: string; employee_name: string; days: number; amount: number; detail: string }
export interface Encashment { year: number; leave_type: string; carry_forward_max: number; max_days: number; people: number; total: number;
  already_sent: number; lines: EncashLine[]; separate: EncashLine[]; note: string }

// ---- leave credits: compensatory days, HR manual credits ----
export interface LeaveCredit { id: number; employee_code: string; employee_name: string; leave_type: string; kind: "worked_day" | "manual"; days: number;
  year: number | null; work_date: string | null; expires_on: string | null; reason: string; status: string; created_at: string; days_left?: number | null }
export interface MyCredits { offered: boolean; expires_after_days: number | null; min_worked_minutes: number | null; credits: LeaveCredit[] }
export interface HomeOfficeRequest { id: number; start_date: string; end_date: string; days: number; reason: string; status: string; created_at: string }
export interface MyHomeOffice { enabled: boolean; max_days_per_month: number; used_this_month: number; requests: HomeOfficeRequest[] }
export interface HomeOfficeSent { home_office_id: number; approval_id: number; status: string; days: number; approver: string }
export interface HomeOfficePolicy { enabled: boolean; max_days_per_month: number }
export interface CreditSent { credit_id: number; approval_id: number; status: string; approver: string; expires_on: string | null }
// ---- S3: dependants, claims, loans ----
export interface Dependant { id: number; full_name: string; relation: string; birth_date: string; status: string }
export interface DependantPending extends Dependant { employee_code: string; employee_name: string }
export interface Claim { id: number; kind: string; category: string; spent_on: string; amount: number; description: string; status: string;
  waiting_for: string | null; paid_with: string | null; created_at: string; for_whom: string; employee_code: string; employee_name: string }
export interface MyBenefits { offered: boolean; expense_max_per_claim: number; medical_yearly_cap: number; medical_used_this_year: number; claim_within_days: number;
  categories: { expense: string[]; medical: string[] }; dependants: Dependant[]; claims: Claim[] }
export interface ClaimIn { kind: "expense" | "medical"; category: string; spent_on: string; amount: number; description: string; dependant_id: number | null }
export interface Loan { id: number; employee_code: string; employee_name: string; amount: number; months: number; instalment: number; reason: string;
  status: string; paid_with: string | null; created_at: string; repaid: number; remaining: number }
export interface MyLoans { offered: boolean; max_amount: number; max_months: number; max_instalment: number; loans: Loan[] }
// ---- S3: benefit plans, gratuity provision ----
export type PlanKind = "health" | "life" | "allowance";
export interface Plan { id: number; name: string; kind: PlanKind; employee_share: number; allowance: number; description: string; active: boolean }
export interface PlanIn { name: string; kind: PlanKind; employee_share: number; allowance: number; description: string }
export interface Nominee { name: string; relation: string; share: number }
export interface Enrolment { id: number; plan_id: number; plan: string; kind: PlanKind; action: "join" | "leave"; dependants: number; reason: string; status: string; starts: string | null;
  ends: string | null; monthly_deduction: number; monthly_allowance: number; employee_code: string; employee_name: string;
  dependant_ids?: number[] | null; nominees?: Nominee[] | null }  // the last two only on the person's own enrolments
export interface BenefitWindow { id: number; opens_on: string; closes_on: string; open_now: boolean }
export interface EnrolmentSent { enrolment_id: number; status: string; approval_id: number | null; approver: string | null }
export interface MyPlans { window: { opens_on: string; closes_on: string } | null; new_joiner_until: string | null; plans: Plan[]; enrolments: Enrolment[] }
export interface Provision { period: string; as_of: string; liability: number; previous: number; movement: number; note: string;
  people: { employee_code: string; employee_name: string; years: number; base: number; amount: number; previous: number; change: number }[] }
// ---- S4: e-signature, letters ----
export interface SignatureOut { id: number; kind: "letter" | "policy" | "charge"; subject_id: number; title: string; document_sha256: string; status: "pending" | "signed" | "cancelled";
  signed_name?: string | null; signed_at?: string | null; created_at: string }
export interface TemplateField { name: string; label: string }
export interface TemplateIn { key: string; name: string; body: string; fields: TemplateField[]; requires_signature: boolean }
export interface LetterTemplate extends TemplateIn { id: number; version: number; active: boolean }
export interface LetterIn { template_id: number; employee_code: string; fields: Record<string, string> }
export interface LetterRow { id: number; employee_code: string; employee_name: string; template: string; template_version: number; status: string; created_at: string;
  issued_at?: string | null; signature_id?: number | null; signature_status?: string | null; signed_at?: string | null; requires_signature: boolean; sha256?: string | null }
// ---- S4: discipline ----
export interface DisciplinePolicy { reply_days: number; hearing_notice_days: number; suspension_max_days: number; penalty_suspension_max_days: number;
  appeal_days: number; increment_hold_max_months: number }
export interface ConductReport { id: number; employee_code: string; employee_name: string; created_at: string; state: "open" | "closed" }
export type CaseStatus = "reported" | "open" | "charged" | "hearing" | "enquired" | "decided" | "appealed" | "closed";
export interface CaseRow { id: number; employee_code: string; employee_name: string; source: string; status: CaseStatus; officer?: string | null; reply_due_on?: string | null;
  replied: boolean; reply_overdue: boolean; suspended: boolean; hearing_at?: string | null; outcome?: string | null; created_at: string }
export interface CaseFile extends CaseRow { raised_by: string; allegation: string; charge_text?: string | null; charged_at?: string | null; charge_received_at?: string | null;
  reply_text?: string | null; replied_at?: string | null; suspended_from?: string | null; suspended_until?: string | null; hearing_place?: string | null;
  enquiry_report?: string | null; outcome_note?: string | null; decided_at?: string | null; decided_by?: string | null; termination_status?: string | null;
  approval_status?: string | null; increment_withheld_until?: string | null; appeal_due_on?: string | null; appeal_text?: string | null;
  appealed_at?: string | null; appeal_outcome?: string | null; appeal_note?: string | null; appeal_decided_at?: string | null; can_hear_appeal?: boolean;
  events: { step: string; note?: string | null; at: string; by?: string | null }[] }
export interface MyCase { id: number; status: "open" | "closed"; charge_text?: string | null; charged_at?: string | null; charge_signature_id?: number | null;
  charge_signature_status?: string | null; reply_due_on?: string | null; reply_text?: string | null; replied_at?: string | null; can_reply: boolean;
  suspended_from?: string | null; suspended_until?: string | null; hearing_at?: string | null; hearing_place?: string | null; outcome?: string | null;
  outcome_note?: string | null; decided_at?: string | null;
  appeal_due_on?: string | null; appeal_text?: string | null; appealed_at?: string | null; can_appeal?: boolean; appeal_outcome?: string | null; appeal_note?: string | null }
export interface SignatureRecord extends SignatureOut { employee_code: string; employee_name: string }
export interface SignatureEvidence extends SignatureOut { employee_code: string; signed_from?: string | null; file_intact: boolean }
// ---- S4: anonymous engagement surveys ----
export type QuestionKind = "rating" | "enps" | "comment";
export interface SurveyQuestion { key: string; kind: QuestionKind; text: string }
export interface SurveyIn { title: string; intro: string; questions: { kind: QuestionKind; text: string }[]; closes_on: string }
export interface Survey { id: number; title: string; intro: string; questions: SurveyQuestion[]; status: "draft" | "open" | "closed"; opens_on?: string | null;
  closes_on: string; responses?: number | null; answered?: boolean | null }
export interface QuestionResult extends SurveyQuestion { shown: boolean; responses?: number; average?: number; counts?: number[]; promoters_pct?: number;
  passives_pct?: number; detractors_pct?: number; enps?: number; average_sentiment?: number; common_words?: [string, number][] }
export interface SurveyResults extends Survey { responses: number | null; shown: boolean; reason?: string; questions: QuestionResult[];
  departments: { department: string; responses: number; questions: QuestionResult[] }[]; note?: string }

// ---- S5: reports and dashboard widgets ----
export type FilterOp = "eq" | "ne" | "lt" | "le" | "gt" | "ge" | "in" | "contains" | "is_null" | "not_null";
export interface BuilderFilter { column: string; op: FilterOp; value?: unknown }
export interface BuilderSpec { view: string; columns?: string[] | null; filters?: BuilderFilter[]; sort?: { column: string; desc: boolean }[]; limit?: number }
/** A builder spec for aggregate reports, or person-level options such as {year, month}. */
export type ReportSpec = BuilderSpec | Record<string, unknown>;
export interface LibraryReport { key: string; title: string; description: string; people: boolean; params: string[]; spec: BuilderSpec | null }
export interface ReportResult { title: string; columns: string[]; rows: unknown[][]; truncated: boolean; people: boolean }
export type ExportFormat = "csv" | "xlsx" | "pdf";
export interface ReportExport { id: number; title: string; format: ExportFormat; rows: number; created_at: string; file_name: string; truncated?: boolean | null; scheduled?: boolean | null }
export type ShareRole = "hr_executive" | "hr_manager" | "payroll_officer";
export interface SavedReport { id: number; name: string; report_key: string | null; spec: ReportSpec; shared_role: ShareRole | null; mine: boolean;
  owner: string | null; updated_at: string; runnable: boolean; schedule_id: number | null }
export interface SavedReportIn { name: string; report_key: string | null; spec: ReportSpec; shared_role: ShareRole | null }
export type Frequency = "weekly" | "monthly";
export interface ReportSchedule { id: number; saved_report_id: number; name: string; frequency: Frequency; day: number; format: ExportFormat; next_run_on: string;
  active: boolean; last_run_at: string | null; last_status: string | null }
export interface ScheduleIn { saved_report_id: number; frequency: Frequency; day: number; format: ExportFormat }
export interface Widget { key: string; title: string; kind: "bars" | "line" | "table"; columns: string[]; rows: unknown[][]; note: string | null }
