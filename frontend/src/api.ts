import { parseSSE } from "./sse";
import type { AuditRow, LoginRow, UserResult, AnalyticsView, FeedbackSummary, Finding, Forecast, GrievanceCase, GrievanceFile, MonitorRow, PolicyConflicts, QueryResult, ReportJob, AckStatus, ActivePip, AppraisalSummary, Pips, Recommendations, SkillGaps, TrainingList, TrainingReport, Announcement, AnnouncementDraft, PolicyDoc, PolicyUploadIn, QueueRow, TicketView, CycleDetail, GoalIn, MyReview, ReviewCycle, ReviewCycleIn, ReviewForm, TeamReview, Discrepancies, PayrollPreview, PayrollRun, Salary, SlipRow, ApplicationDetail, CandidateView, MyInterview, Transcript, VacancyDetail, VacancyIn, VacancyRow, Asset, Task, Workflow, WorkflowDetail, MasterData, NewEmployee, OrgNode, Page, PersonCard, Profile, AttendanceMonth, Away, DashboardCard, InterviewInfo, LeaveBalance, LeaveCheck, LeaveIn, LeaveRow, LeaveSubmit, MyRecord, MyRequest, PendingApproval, Ticket, InterviewJoin, Me, Notice, StreamEvent, ThreadItem, ThreadState, VoiceToken , InterviewLanguage , CareersVacancy, HireIn, OfferInfo, OfferTerms, OfferView , BudgetRow, Checkin, Course, FeedbackNote, ManagerGoal, MyTraining, Pending360, Results360 , AdjustmentRow, PayPolicy, PolicyView, ProvidentFund, Separation, SettlementEstimate, SettlementRow, BonusResult, PfReturn, TaxCategory, TaxProfile, TaxProjection, TaxRules, TaxYear, Termination, TerminationReason, PaymentDetails, PaymentFile, Reconciliation, WppfYear, OrgOn, PersonOn, JobRecord, RosterWeek, RosterEntry, MyRoster, OvertimeMonth, Encashment, LeaveCredit, MyCredits, CreditSent, MyHomeOffice, HomeOfficeSent, HomeOfficePolicy, Dependant, DependantPending, Claim, ClaimIn, MyBenefits, Loan, MyLoans, Plan, PlanIn, Nominee, BenefitWindow, Enrolment, EnrolmentSent, MyPlans, Provision, SignatureOut, LetterTemplate, TemplateIn, LetterIn, LetterRow, DisciplinePolicy, ConductReport, CaseRow, CaseFile, MyCase, Survey, SurveyIn, SurveyResults, SignatureRecord, SignatureEvidence, LibraryReport, ReportSpec, ReportResult, ExportFormat, ReportExport, SavedReport, SavedReportIn, ReportSchedule, ScheduleIn, Widget } from "./types";

/**
 * The access token lives in sessionStorage: it is gone when the tab closes, and never in localStorage.
 * Any script on the page can read it, so the page loads no third-party scripts and renders no raw HTML.
 * Production sign-in is the company OIDC provider; the dev login below only works when the server sets ALLOW_DEV_LOGIN.
 */
const KEY = "hr_agent_token";
export const getToken = (): string | null => { try { return sessionStorage.getItem(KEY); } catch { return null; } };
const setToken = (t: string | null) => { try { t ? sessionStorage.setItem(KEY, t) : sessionStorage.removeItem(KEY); } catch { /* storage blocked: the session lasts until reload */ } };
export const signOut = () => setToken(null);

export class ApiError extends Error {
  constructor(public status: number, message: string, public retryAfter?: number) { super(message); }
}

const BASE = import.meta.env.VITE_API_BASE ?? "";

async function request(path: string, init: RequestInit = {}): Promise<Response> {
  const token = getToken();
  const res = await fetch(BASE + path, {
    ...init,
    headers: { ...(init.body ? { "Content-Type": "application/json" } : {}), ...(token ? { Authorization: `Bearer ${token}` } : {}), ...init.headers },
  });
  if (res.ok) return res;
  if (res.status === 401) { setToken(null); window.dispatchEvent(new Event("hr:unauthorized")); }
  const retry = Number(res.headers.get("Retry-After")) || undefined;
  let detail = res.statusText;
  try { const b = await res.json(); detail = typeof b.detail === "string" ? b.detail : b.message ?? detail; } catch { /* no JSON body */ }
  throw new ApiError(res.status, detail, retry);
}

const json = async <T>(path: string, init?: RequestInit): Promise<T> => (await request(path, init)).json();

export async function devLogin(email: string): Promise<void> {
  const out = await json<{ access_token: string }>("/api/v1/auth/dev-token", { method: "POST", body: JSON.stringify({ email }) });
  setToken(out.access_token);
}
export interface AuthConfig { dev_login: boolean; oidc: { authorization_endpoint: string; client_id: string; redirect_uri: string; scope: string } | null }
export const authConfig = () => json<AuthConfig>("/api/v1/auth/config");
/** Finish company sign-in: the API exchanges the code with the IdP and returns the verified ID token as our bearer token. */
export async function oidcSignIn(code: string, code_verifier: string, nonce: string): Promise<void> {
  const out = await json<{ access_token: string }>("/api/v1/auth/oidc/token", { method: "POST", body: JSON.stringify({ code, code_verifier, nonce }) });
  setToken(out.access_token);
}
export const me = () => json<Me>("/api/v1/me");
export const dashboard = () => json<DashboardCard[]>("/api/v1/dashboard");

const post = <T>(path: string, body?: unknown) => json<T>(path, { method: "POST", body: JSON.stringify(body ?? {}) });
export const leaveBalances = () => json<LeaveBalance[]>("/api/v1/leave/balances/me");
export const leaveRequests = () => json<LeaveRow[]>("/api/v1/leave/requests/me");
export const checkLeave = (b: LeaveIn) => post<LeaveCheck>("/api/v1/leave/requests/check", b);
export const submitLeave = (b: LeaveIn) => post<LeaveSubmit>("/api/v1/leave/requests", b);
export const cancelLeave = (id: number) => post<{ cancelled: boolean; reason?: string }>(`/api/v1/leave/requests/${id}/cancel`);
export const teamCalendar = (start: string, end: string) => json<Away[]>(`/api/v1/leave/calendar?start=${start}&end=${end}`);
export const myRequests = () => json<MyRequest[]>("/api/v1/approvals/mine");
export const pendingApprovals = () => json<PendingApproval[]>("/api/v1/approvals/pending");
export const decide = (id: number, decision: "approve" | "reject", reason?: string) => post<{ id: number; status: string }>(`/api/v1/approvals/${id}/decide`, { decision, reason });
export const myRecord = () => json<MyRecord>("/api/v1/employees/me");
export const updatePhone = (phone: string) => json<MyRecord>("/api/v1/employees/me/phone", { method: "PATCH", body: JSON.stringify({ phone }) });
export const myTickets = () => json<Ticket[]>("/api/v1/tickets/me");
export const createTicket = (subject: string, details: string, category = "policy") => post<{ ticket_id: number; status: string }>("/api/v1/tickets", { subject, details, category });
export const people = (params: Record<string, string | number | undefined>) => {
  const q = new URLSearchParams(Object.entries(params).filter(([, v]) => v !== undefined && v !== "").map(([k, v]) => [k, String(v)]));
  return json<Page<PersonCard>>(`/api/v1/employees?${q}`);
};
export const person = (code: string) => json<Profile>(`/api/v1/employees/${encodeURIComponent(code)}`);
export const createEmployee = (b: NewEmployee) => post<{ employee_code: string; status: string; warnings: string[]; next_step: string }>("/api/v1/employees", b);
export const editEmployee = (code: string, changes: Record<string, unknown>) =>
  json<Profile>(`/api/v1/employees/${encodeURIComponent(code)}`, { method: "PATCH", body: JSON.stringify(changes) });
export const orgChart = () => json<OrgNode[]>("/api/v1/org/chart");
export const orgAsOf = (day: string) => json<OrgOn>(`/api/v1/org/as-of?date=${day}`);
export const jobAsOf = (code: string, day: string) => json<PersonOn>(`/api/v1/employees/${encodeURIComponent(code)}/as-of?date=${day}`);
export const jobHistory = (code: string) => json<JobRecord[]>(`/api/v1/employees/${encodeURIComponent(code)}/job-history`);
export const masterData = () => json<MasterData>("/api/v1/masterdata");
/** Master data: no id adds a row, an id replaces that row. */
const save = (kind: string, id: number | null, body: object) =>
  json<{ id: number }>(`/api/v1/masterdata/${kind}${id ? `/${id}` : ""}`, { method: id ? "PUT" : "POST", body: JSON.stringify(body) });
export const saveDepartment = (id: number | null, b: { code: string; name: string }) => save("departments", id, b);
export const saveDesignation = (id: number | null, b: { title: string; department_code: string | null; level: number; gross_min: number; gross_max: number }) => save("designations", id, b);
export const saveShift = (id: number | null, b: { name: string; start_time: string; end_time: string }) => save("shifts", id, b);
export const addHoliday = (day: string, name: string) => post<{ date: string }>("/api/v1/masterdata/holidays", { day, name });
export const addSkill = (name: string, category: string) => post<{ name: string }>("/api/v1/masterdata/skills", { name, category });
export const removeHoliday = (day: string) => json<{ removed: string }>(`/api/v1/masterdata/holidays/${day}`, { method: "DELETE" });
export const workflows = (status?: string) => json<Workflow[]>(`/api/v1/workflows${status ? `?status=${status}` : ""}`);
export const workflow = (id: number) => json<WorkflowDetail>(`/api/v1/workflows/${id}`);
export const startOnboarding = (employee_code: string) => post<{ workflow_id: number; tasks: number }>("/api/v1/workflows/onboarding", { employee_code });
export const proposeTransfer = (b: { employee_code: string; to_department_code: string; effective_date: string; to_manager_code?: string }) =>
  post<{ approval_id: number }>("/api/v1/workflows/transfer/propose", b);
export const proposeOffboarding = (b: { employee_code: string; resignation_date: string; last_working_day?: string }) =>
  post<{ approval_id: number; last_working_day: string }>("/api/v1/workflows/offboarding/propose", b);
export const tasks = (scope: "mine" | "all") => json<Task[]>(`/api/v1/tasks?scope=${scope}`);
export const completeTask = (id: number, note?: string) => post<{ workflow_completed: boolean }>(`/api/v1/tasks/${id}/complete`, { note });
export const assets = (params: { status?: string; employee_code?: string } = {}) =>
  json<Asset[]>(`/api/v1/assets?${new URLSearchParams(Object.entries(params).filter(([, v]) => v) as [string, string][])}`);
export const myAssets = () => json<Asset[]>("/api/v1/assets/mine");
export const registerAsset = (b: { asset_tag: string; category: string; description: string; serial_no?: string }) => post<{ id: number }>("/api/v1/assets", b);
export const assignAsset = (id: number, employee_code: string) => post<{ status: string }>(`/api/v1/assets/${id}/assign`, { employee_code });
export const returnAsset = (id: number, b: { note?: string; condition: "good" | "damaged" | "lost" }) => post<{ status: string }>(`/api/v1/assets/${id}/return`, b);
export const retireAsset = (id: number) => post<{ status: string }>(`/api/v1/assets/${id}/retire`);
/** The file is the request body (the server does not take multipart forms). */
export async function uploadDocument(code: string, docType: string, file: File, expiresOn?: string): Promise<{ id: number }> {
  const q = new URLSearchParams({ doc_type: docType, file_name: file.name, ...(expiresOn ? { expires_on: expiresOn } : {}) });
  const res = await request(`/api/v1/employees/${encodeURIComponent(code)}/documents?${q}`, { method: "POST", body: file, headers: { "Content-Type": "application/octet-stream" } });
  return res.json();
}
export const documentPath = (code: string, id: number) => `/api/v1/employees/${encodeURIComponent(code)}/documents/${id}/file`;
export const vacancies = () => json<VacancyRow[]>("/api/v1/vacancies");
export const vacancy = (code: string) => json<VacancyDetail>(`/api/v1/vacancies/${encodeURIComponent(code)}`);
export const saveVacancy = (b: VacancyIn, code?: string) =>
  json<{ code: string }>(`/api/v1/vacancies${code ? `/${encodeURIComponent(code)}` : ""}`, { method: code ? "PUT" : "POST", body: JSON.stringify(b) });
export const startScreening = (code: string) => post<{ batch_id: number; total: number }>(`/api/v1/vacancies/${encodeURIComponent(code)}/screening`);
/** The candidate's details and the CV go in the JSON body, never the URL (proxies and access logs record URLs). */
export async function addCandidate(code: string, who: { full_name: string; email: string; phone: string; source: string }, cv: File): Promise<{ application_ref: string }> {
  return post(`/api/v1/vacancies/${encodeURIComponent(code)}/applications`, { ...who, cv: await base64(cv) });
}
function base64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve(String(r.result).split(",", 2)[1] ?? ""); // drop the "data:...;base64," prefix
    r.onerror = () => reject(r.error);
    r.readAsDataURL(file);
  });
}
export const screeningBatch = (id: number) => json<{ status: string; total: number; done: number; failed: number }>(`/api/v1/screening/batches/${id}`);
export const application = (ref: string) => json<ApplicationDetail>(`/api/v1/applications/${encodeURIComponent(ref)}`);
export const candidate = (ref: string) => json<CandidateView>(`/api/v1/applications/${encodeURIComponent(ref)}/candidate`);
export const cvPath = (ref: string) => `/api/v1/applications/${encodeURIComponent(ref)}/cv`;
export const shortlist = (ref: string, shortlisted: boolean) => post<{ status: string }>(`/api/v1/applications/${encodeURIComponent(ref)}/shortlist`, { shortlisted });
export const scheduleInterview = (ref: string, start: string, mode: string) => post<{ interview_id: number }>(`/api/v1/applications/${encodeURIComponent(ref)}/interviews`, { start, mode });
export const inviteAiInterview = (ref: string, start: string) => post<{ interview_id: number }>(`/api/v1/applications/${encodeURIComponent(ref)}/ai-interview`, { start });
export const proposeDecision = (ref: string, decision: string, reason: string, terms?: OfferTerms) =>
  post<{ approval_id: number }>(`/api/v1/applications/${encodeURIComponent(ref)}/decision`, { decision, reason, terms });
export const offer = (ref: string) => json<OfferView | null>(`/api/v1/applications/${encodeURIComponent(ref)}/offer`);
export const withdrawOffer = (ref: string, reason: string) => post<{ offer_status: string }>(`/api/v1/applications/${encodeURIComponent(ref)}/offer/withdraw`, { reason });
export const hire = (ref: string, b: HireIn) =>
  post<{ employee_code: string; status: string; warnings: string[]; next_step: string }>(`/api/v1/applications/${encodeURIComponent(ref)}/hire`, b);
export const transcript = (id: number) => json<Transcript>(`/api/v1/interviews/${id}/transcript`);
export const myInterviews = () => json<MyInterview[]>("/api/v1/hiring/interviews/mine");
export const interviewFeedback = (id: number, rating: number, feedback: string) => post<{ status: string }>(`/api/v1/hiring/interviews/${id}/feedback`, { rating, feedback });
export const payrollRuns = () => json<PayrollRun[]>("/api/v1/payroll/runs");
export const payrollPreview = (year: number, month: number) => json<PayrollPreview>(`/api/v1/payroll/preview?year=${year}&month=${month}`);
export const payrollDiscrepancies = (year: number, month: number) => json<Discrepancies>(`/api/v1/payroll/discrepancies?year=${year}&month=${month}`);
/** One run step: prepare | validate | reopen | submit | hand-off. The server enforces the order and who may do each. */
export const payrollStep = (step: string, year: number, month: number) =>
  post<Record<string, unknown>>(step === "prepare" ? "/api/v1/payroll/runs" : `/api/v1/payroll/runs/${step}`, { year, month });
export const payrollExportPath = (year: number, month: number) => `/api/v1/payroll/runs/export?year=${year}&month=${month}`;
export const myPayslips = () => json<SlipRow[]>("/api/v1/payslips/me");
export const payslipPdfPath = (year: number, month: number) => `/api/v1/payslips/${year}/${month}/pdf`;
export const salary = (code: string) => json<Salary>(`/api/v1/compensation/${encodeURIComponent(code)}`);
export const proposeRevision = (code: string, b: { new_gross: number; effective_date: string; reason: string }) =>
  post<{ approval_id: number }>(`/api/v1/compensation/${encodeURIComponent(code)}/revisions`, b);
export const attendanceMonth = (month?: string) => json<AttendanceMonth>(`/api/v1/attendance/me${month ? `?month=${month}` : ""}`);
export const listThreads = () => json<ThreadItem[]>("/api/v1/threads");
export const createThread = () => json<{ thread_id: string }>("/api/v1/threads", { method: "POST" });
export const threadState = (id: string) => json<ThreadState>(`/api/v1/threads/${encodeURIComponent(id)}`);
export const voiceToken = () => json<VoiceToken>("/api/v1/voice/token", { method: "POST" });
export const notices = () => json<Notice[]>("/api/v1/notifications");
export const markAllRead = () => json<{ marked: number }>("/api/v1/notifications/read", { method: "POST", body: JSON.stringify({}) });

/** POST and read the server-sent events as they arrive (EventSource cannot send a body or a token header). */
export async function stream(path: string, body: unknown, onEvent: (e: StreamEvent) => void, signal?: AbortSignal): Promise<void> {
  const res = await request(path, { method: "POST", body: JSON.stringify(body), signal });
  if (!res.body) throw new ApiError(res.status, "No response stream");
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    const { events, rest } = parseSSE(buffer + decoder.decode(value, { stream: true }));
    buffer = rest;
    events.forEach(onEvent);
  }
}
export const sendMessage = (id: string, text: string, on: (e: StreamEvent) => void, signal?: AbortSignal) => stream(`/api/v1/threads/${encodeURIComponent(id)}/messages`, { text }, on, signal);
export const resume = (id: string, decisions: object[], on: (e: StreamEvent) => void, signal?: AbortSignal) => stream(`/api/v1/threads/${encodeURIComponent(id)}/resume`, { decisions }, on, signal);

/** Report files need the signed-in session, so a plain link cannot open them: fetch with the token and open the blob. */
/** Opens a protected file in a new tab. The tab opens during the click (later, popup blockers stop it) and gets the file once it arrives. */
export async function openProtected(path: string): Promise<void> {
  const tab = window.open("", "_blank");
  if (tab) tab.opener = null;
  try {
    const url = URL.createObjectURL(await (await request(path)).blob());
    if (tab) tab.location.href = url;
    else window.location.assign(url); // the browser refused a new tab: show the file here
    setTimeout(() => URL.revokeObjectURL(url), 60_000);
  } catch (e) {
    tab?.close();
    throw e;
  }
}

/** Saves a file the API serves only with the access token. The server's file name (it carries the extension) wins over `name`. */
export async function downloadProtected(path: string, name: string): Promise<void> {
  const res = await request(path);
  const served = /filename="([^"]+)"/.exec(res.headers.get("Content-Disposition") ?? "")?.[1];
  const url = URL.createObjectURL(await res.blob());
  const a = Object.assign(document.createElement("a"), { href: url, download: served ?? name });
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}

/** The candidate has no login: these two calls carry the personal code from the invitation email and never the HR access token. */
async function publicPost<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(BASE + path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!res.ok) {
    let detail = res.statusText;
    try { const b = await res.json(); detail = typeof b.detail === "string" ? b.detail : b.message ?? detail; } catch { /* no JSON body */ }
    throw new ApiError(res.status, detail, Number(res.headers.get("Retry-After")) || undefined);
  }
  return res.json();
}
export const interviewInfo = (code: string) => publicPost<InterviewInfo>("/api/v1/interviews/info", { code });
export const interviewJoin = (code: string, language: InterviewLanguage) => publicPost<InterviewJoin>("/api/v1/interviews/join", { code, consent: true, language });
export const offerInfo = (code: string) => publicPost<OfferInfo>("/api/v1/offers/info", { code });
export const offerRespond = (code: string, accept: boolean) => publicPost<{ state: string }>("/api/v1/offers/respond", { code, accept });
export const careersVacancies = async (): Promise<CareersVacancy[]> => {
  const res = await fetch(BASE + "/api/v1/careers/vacancies");
  if (!res.ok) throw new ApiError(res.status, res.status === 503 ? "The careers page is not open right now." : res.statusText);
  return res.json();
};
export const careersApply = (b: { vacancy_code: string; full_name: string; email: string; phone: string; consent: boolean; website: string; cv: string }) =>
  publicPost<{ status: string; message: string }>("/api/v1/careers/apply", b);
export const careersConfirm = (code: string) => publicPost<{ state: string; vacancy_title: string }>("/api/v1/careers/confirm", { code });

// ---- review cycles (H5b) ----
const rc = (code: string) => `/api/v1/reviews/cycles/${encodeURIComponent(code)}`;
export const reviewCycles = () => json<ReviewCycle[]>("/api/v1/reviews/cycles");
export const createCycle = (b: ReviewCycleIn) => post<{ code: string }>("/api/v1/reviews/cycles", b);
export const updateCycle = (code: string, b: Omit<ReviewCycleIn, "code">) => json<{ status: string }>(rc(code), { method: "PUT", body: JSON.stringify(b) });
export const deleteCycle = (code: string) => json<{ status: string }>(rc(code), { method: "DELETE" });
export const setReviewer = (id: number, reviewer_code: string) =>
  json<{ status: string }>(`/api/v1/reviews/forms/${id}/reviewer`, { method: "PATCH", body: JSON.stringify({ reviewer_code }) });
export const appraisals = () => json<{ reviews: { cycle: string; rating: number; rating_label: string; kpi_achievement_pct: number; manager_comment: string }[] }>("/api/v1/performance/reviews");
export const cycleDetail = (code: string) => json<CycleDetail>(rc(code));
export const cycleStep = (code: string, step: "open" | "calibration" | "close") => post<{ status: string }>(`${rc(code)}/${step}`);
export const myReview = (code?: string) => json<MyReview | null>(`/api/v1/reviews/me${code ? `?cycle=${encodeURIComponent(code)}` : ""}`);
export const submitSelfReview = (code: string, rating: number, comment: string) => post<{ status: string }>(`${rc(code)}/self-review`, { rating, comment });
export const saveGoal = (code: string, g: GoalIn, id?: number, employeeCode?: string) => {
  const q = employeeCode ? `?employee_code=${encodeURIComponent(employeeCode)}` : "";
  return json<{ goal_id: number }>(`${rc(code)}/goals${id ? `/${id}` : ""}${q}`, { method: id ? "PUT" : "POST", body: JSON.stringify(g) });
};
export const teamReviews = (code: string) => json<TeamReview[]>(`${rc(code)}/team`);
export const reviewForm = (id: number) => json<ReviewForm>(`/api/v1/reviews/forms/${id}`);
export const submitManagerReview = (id: number, rating: number, kpi: number, comment: string) =>
  post<{ status: string }>(`/api/v1/reviews/forms/${id}/manager-review`, { rating, kpi_achievement_pct: kpi, comment });
export const calibrate = (id: number, final_rating: number, note: string) => post<{ final_rating: number }>(`/api/v1/reviews/forms/${id}/calibrate`, { final_rating, note: note || null });

// ---- help desk, policy library, letters, announcements (H6a) ----
export const ticket = (id: number) => json<TicketView>(`/api/v1/tickets/${id}`);
export const commentTicket = (id: number, body: string, internal = false) => post<{ commented: boolean }>(`/api/v1/tickets/${id}/comments`, { body, internal });
export const ticketQueue = (f: { status?: string; mine?: boolean; overdue?: boolean }) =>
  json<QueueRow[]>(`/api/v1/tickets/queue?${new URLSearchParams(Object.entries(f).filter(([, v]) => v !== undefined && v !== "" && v !== false).map(([k, v]) => [k, String(v)]))}`);
export const helpDeskTeam = () => json<{ employee_code: string; full_name: string }[]>("/api/v1/tickets/team");
export const updateTicket = (id: number, b: { status?: string; priority?: string; assignee_code?: string }) =>
  json<{ updated: boolean }>(`/api/v1/tickets/${id}`, { method: "PATCH", body: JSON.stringify(b) });
export const policies = () => json<PolicyDoc[]>("/api/v1/library/documents");
export const policyPath = (id: number) => `/api/v1/library/documents/${id}/file`;
export async function uploadPolicy(meta: PolicyUploadIn, file: File): Promise<{ id: number; index_status: string }> {
  return post("/api/v1/library/documents", { ...meta, file: await base64(file) });
}
export const reindexPolicy = (id: number) => post<{ index_status: string }>(`/api/v1/library/documents/${id}/reindex`);
export const retirePolicy = (id: number) => post<{ is_active: boolean }>(`/api/v1/library/documents/${id}/retire`);
export const verificationLetter = (employeeCode?: string) =>
  json<{ letter: string; status: string }>(`/api/v1/letters/employment-verification${employeeCode ? `?employee_code=${encodeURIComponent(employeeCode)}` : ""}`);
export const announcements = () => json<Announcement[]>("/api/v1/announcements");
export const announcementDrafts = () => json<AnnouncementDraft[]>("/api/v1/announcements/drafts");
export const draftAnnouncement = (b: { title: string; body: string; audience: string }) => post<{ approval_id: number }>("/api/v1/announcements/drafts", b);
export const publishAnnouncement = (b: { title: string; body: string; audience: string }) => post<Announcement>("/api/v1/announcements", b);
export const acknowledgePolicy = (id: number) => post<{ acknowledged: boolean }>(`/api/v1/library/documents/${id}/ack`);
export const requireAck = (id: number, requires_ack: boolean, due_on: string | null = null, signature = false) =>
  json<{ requires_ack: boolean }>(`/api/v1/library/documents/${id}`, { method: "PATCH", body: JSON.stringify({ requires_ack, due_on, signature }) });
/** My signature request for a policy that asks for an e-signature; it is then signed on the Sign page. */
export const signPolicy = (id: number) => post<{ id: number; signature_id: number }>(`/api/v1/library/documents/${id}/sign`);
export const ackStatus = (id: number) => json<AckStatus>(`/api/v1/library/documents/${id}/acks`);

// ---- development: skills, training, PIPs, promotions (existing performance endpoints) ----
const who = (code?: string) => (code ? `employee_code=${encodeURIComponent(code)}` : "");
export const skillGaps = (code?: string) => json<SkillGaps>(`/api/v1/skills/gaps?${who(code)}`);
export const mandatoryTraining = (code?: string, overdueOnly = false) => json<TrainingList>(`/api/v1/training/mandatory?overdue_only=${overdueOnly}&${who(code)}`);
export const trainingReport = () => json<TrainingReport>("/api/v1/training/report");
export const trainingRecommendations = (code?: string) => json<Recommendations>(`/api/v1/training/recommendations?${who(code)}`);
export const assignTraining = (employee_code: string, programme: string, due_date: string) => post<{ record_id: number }>("/api/v1/training/assign", { employee_code, programme, due_date });
export const completeTraining = (id: number, completed_on: string) =>
  json<{ status: string }>(`/api/v1/training/records/${id}`, { method: "PATCH", body: JSON.stringify({ status: "completed", completed_on }) });
export const pips = (code?: string) => json<Pips>(`/api/v1/pips?${who(code)}`);
export const activePips = () => json<ActivePip[]>("/api/v1/pips/active");
export const proposePip = (employee_code: string, action: "complete" | "extend", new_end_date?: string) =>
  post<{ approval_id: number }>("/api/v1/pips/propose", { employee_code, action, new_end_date: new_end_date || null });
export const proposePromotion = (employee_code: string, new_designation: string, increment_pct: number, effective_date: string) =>
  post<{ approval_id: number }>("/api/v1/promotions/propose", { employee_code, new_designation, increment_pct, effective_date });
export const appraisalSummary = (code?: string) => json<AppraisalSummary>(`/api/v1/performance/summary?${who(code)}`);

// ---- H6b: grievances, analytics, monitoring and insights ----
const gc = (code: string) => `/api/v1/grievances/${encodeURIComponent(code)}`;
export const raiseGrievance = (category: string) => post<{ case_code: string; acknowledge_by: string; message: string }>("/api/v1/grievances", { category });
export const myGrievances = () => json<GrievanceCase[]>("/api/v1/grievances/mine");
export const grievanceCases = (status?: string) => json<GrievanceCase[]>(`/api/v1/grievances${status ? `?status=${status}` : ""}`);
export const grievanceFile = (code: string) => json<GrievanceFile>(gc(code));
export const acknowledgeGrievance = (code: string) => post<{ status: string }>(`${gc(code)}/acknowledge`);
export const grievanceStatus = (code: string, status: "in_review" | "resolved") => post<{ status: string }>(`${gc(code)}/status`, { status });
export const grievanceNote = (code: string, body: string) => post<{ noted: boolean }>(`${gc(code)}/notes`, { body });
export const reassignGrievance = (code: string, officer_code: string) => post<{ reassigned: boolean }>(`${gc(code)}/assign`, { officer_code });
export const grievanceOfficers = () => json<{ employee_code: string; full_name: string }[]>("/api/v1/grievances/officers");
export const analyticsViews = () => json<AnalyticsView[]>("/api/v1/analytics/views");
export const analyticsQuery = (sql: string) => post<QueryResult>("/api/v1/analytics/query", { sql });
export const startMonthlyReport = (month?: string) => post<ReportJob>("/api/v1/reports/monthly/jobs", { month: month || null });
export const reportJob = (id: number) => json<ReportJob>(`/api/v1/reports/jobs/${id}`);
export const monitors = () => json<MonitorRow[]>("/api/v1/monitoring/overview");
export const findings = (monitor?: string, status = "open") => json<Finding[]>(`/api/v1/monitoring/findings?status=${status}${monitor ? `&monitor=${encodeURIComponent(monitor)}` : ""}`);
export const acknowledgeFinding = (id: number, note?: string) => post<{ status: string }>(`/api/v1/monitoring/findings/${id}/acknowledge`, { note: note || null });
export const runMonitor = (name: string) => post<{ found: number; new: number }>(`/api/v1/monitoring/run/${name}`);
export const headcountForecast = () => json<Forecast>("/api/v1/insights/forecast/headcount");
export const policyConflicts = () => json<PolicyConflicts>("/api/v1/insights/policy-conflicts");
export const feedbackSummary = (months = 6) => json<FeedbackSummary>(`/api/v1/feedback/summary?months=${months}`);
export const submitFeedback = (topic: string, rating: number, comment: string) => post<{ received: boolean }>("/api/v1/feedback", { topic, rating, comment: comment || null });
export const trainingProgrammes = () => json<{ name: string; category: string; mandatory: boolean; duration_hours: number }[]>("/api/v1/training/programmes");

// ---- administration (H7a) ----
const qs = (o: Record<string, string | number | undefined>) => new URLSearchParams(Object.entries(o).filter(([, v]) => v !== undefined && v !== "").map(([k, v]) => [k, String(v)]));
export const auditLog = (f: { action?: string; actor_code?: string; target?: string; since?: string; until?: string; status?: string; page?: number }) =>
  json<Page<AuditRow>>(`/api/v1/admin/audit?${qs({ ...f, page_size: 50 })}`);
export const logins = (q: string, page: number) => json<Page<LoginRow>>(`/api/v1/admin/users?${qs({ q, page, page_size: 50 })}`);
export const createLogin = (b: { employee_code: string; email: string; role: string; reason: string }) => post<UserResult>("/api/v1/admin/users", b);
export const changeLogin = (id: number, b: { role?: string; is_active?: boolean; reason?: string }) => json<UserResult>(`/api/v1/admin/users/${id}`, { method: "PATCH", body: JSON.stringify(b) });
export const myReportJobs = () => json<ReportJob[]>("/api/v1/reports/jobs");
export const retention = () => json<{ enabled: boolean; rules: { rule: string; label: string; months: number; due: number }[] }>("/api/v1/admin/retention");

// ---- phase D: cascading goals, check-ins, feedback, 360, courses, certificates, budgets ----
export const managerGoals = (cycle: string, employeeCode?: string) =>
  json<ManagerGoal[]>(`/api/v1/reviews/cycles/${encodeURIComponent(cycle)}/manager-goals${employeeCode ? `?employee_code=${encodeURIComponent(employeeCode)}` : ""}`);
export const goalCheckins = (goalId: number) => json<Checkin[]>(`/api/v1/goals/${goalId}/checkins`);
export const goalCheckin = (goalId: number, progress: number, note: string) => post<{ progress: number }>(`/api/v1/goals/${goalId}/checkins`, { progress, note });
export const giveFeedback = (employee_code: string, kind: string, text: string) => post<{ feedback_id: number }>("/api/v1/feedback-notes", { employee_code, kind, text });
export const feedbackReceived = (employeeCode?: string) =>
  json<FeedbackNote[]>(`/api/v1/feedback-notes/received${employeeCode ? `?employee_code=${encodeURIComponent(employeeCode)}` : ""}`);
export const feedbackGiven = () => json<FeedbackNote[]>("/api/v1/feedback-notes/given");
export const request360 = (cycle: string, employee_code: string, respondent_codes: string[]) =>
  post<{ asked: number; total: number }>(`/api/v1/reviews/cycles/${encodeURIComponent(cycle)}/360`, { employee_code, respondent_codes });
export const pending360 = () => json<Pending360[]>("/api/v1/360/requests");
export const answer360 = (id: number, b: { strengths: string; improve: string; rating: number | null; decline: boolean }) => post<{ status: string }>(`/api/v1/360/requests/${id}`, b);
export const results360 = (cycle: string, employeeCode?: string) =>
  json<Results360>(`/api/v1/reviews/cycles/${encodeURIComponent(cycle)}/360${employeeCode ? `?employee_code=${encodeURIComponent(employeeCode)}` : ""}`);
export const courseCatalogue = () => json<Course[]>("/api/v1/training/catalogue");
export const requestEnrolment = (program_id: number, reason: string) => post<{ approval_id: number; approver: string }>("/api/v1/training/enrolments", { program_id, reason });
export const myTraining = () => json<MyTraining[]>("/api/v1/training/mine");
export const uploadCertificate = (recordId: number, file: string, expires?: string) => post<{ status: string }>(`/api/v1/training/records/${recordId}/certificate`, { file, expires: expires || null });
export const certificatePath = (recordId: number) => `/api/v1/training/records/${recordId}/certificate`;
export const budgets = (year: number) => json<BudgetRow[]>(`/api/v1/training/budgets?year=${year}`);
export const setBudget = (department_code: string, year: number, amount: number) => json<{ amount: number }>("/api/v1/training/budgets", { method: "PUT", body: JSON.stringify({ department_code, year, amount }) });


// ---- phase P: pay policy, adjustments, final settlement ----
export const payPolicy = () => json<PolicyView>("/api/v1/payroll/policy");
export const savePayPolicy = (p: PayPolicy) => json<{ version: number; changed: boolean }>("/api/v1/payroll/policy", { method: "PUT", body: JSON.stringify(p) });
export const payPolicyPreset = (name: string) => json<PayPolicy>(`/api/v1/payroll/policy/presets/${encodeURIComponent(name)}`);
export const calculateBonus = (b: { year: number; month: number; kind: string; pool?: number }) => post<BonusResult>("/api/v1/payroll/bonuses/calculate", b);
export const taxYears = () => json<TaxYear[]>("/api/v1/payroll/tax-years");
export const saveTaxYear = (code: string, rules: TaxRules, source: string) =>
  json<{ code: string; created: boolean; note: string }>(`/api/v1/payroll/tax-years/${encodeURIComponent(code)}`, { method: "PUT", body: JSON.stringify({ rules, source }) });
export const taxProfiles = (year: string) => json<TaxProfile[]>(`/api/v1/payroll/tax-profiles?tax_year=${encodeURIComponent(year)}`);
export const saveTaxProfile = (code: string, year: string, p: { category: TaxCategory | null; parent_of_disabled: boolean; declared_investment: number }) =>
  json<TaxProfile>(`/api/v1/payroll/tax-profiles/${encodeURIComponent(code)}/${encodeURIComponent(year)}`, { method: "PUT", body: JSON.stringify(p) });
export const pfReturns = () => json<PfReturn[]>("/api/v1/payroll/pf-returns");
export const proposePfReturn = (fund_year: string, rate: number) =>
  post<{ fund_year: string; rate: number; members: number; total: number; status: string; approval_id: number }>("/api/v1/payroll/pf-returns", { fund_year, rate });
export const myTax = () => json<TaxProjection>("/api/v1/payslips/me/tax");
const enc = encodeURIComponent;
export const paymentDetails = (code: string) => json<PaymentDetails>(`/api/v1/payroll/payment-details/${enc(code)}`);
export const changePaymentDetails = (code: string, b: { method: string; routing_number?: string; account_number?: string; wallet_number?: string; reason: string }) =>
  post<{ approval_id: number; status: string }>(`/api/v1/payroll/payment-details/${enc(code)}`, b);
export const paymentFiles = (year: number, month: number) => json<PaymentFile[]>(`/api/v1/payroll/payment-files?year=${year}&month=${month}`);
export const requestPaymentFile = (year: number, month: number, kind: "bank" | "wallet") =>
  post<{ file_id: number; approval_id: number; people: number; total: number; exceptions: string[] }>("/api/v1/payroll/payment-files", { year, month, kind });
export const paymentFilePath = (id: number) => `/api/v1/payroll/payment-files/${id}/download`;
export const myTaxCertificatePath = (year: string) => `/api/v1/payslips/me/tax-certificate/${enc(year)}`;
export const taxCertificatePath = (year: string, code: string) => `/api/v1/payroll/tax-certificates/${enc(year)}/${enc(code)}`;
export const taxStatementPath = (year: string, month?: number) => `/api/v1/payroll/tax-statement?tax_year=${enc(year)}${month ? `&month=${month}` : ""}`;
export const journalPath = (year: number, month: number) => `/api/v1/payroll/journal?year=${year}&month=${month}`;
export const reconcile = (year: number, month: number, csv: string, tolerance: number) =>
  json<Reconciliation>(`/api/v1/payroll/reconcile?year=${year}&month=${month}&tolerance=${tolerance}`, { method: "POST", body: csv, headers: { "Content-Type": "text/csv" } });
export const wppfYears = () => json<WppfYear[]>("/api/v1/payroll/wppf");
export const proposeWppf = (fund_year: string, net_profit: number) => post<WppfYear>("/api/v1/payroll/wppf", { fund_year, net_profit });
export const wppfShares = (id: number) => json<{ employee_code: string; employee_name: string; amount: number }[]>(`/api/v1/payroll/wppf/${id}/shares`);
export const terminations = () => json<Termination[]>("/api/v1/terminations");
export const requestTermination = (b: { employee_code: string; reason: TerminationReason; details: string; last_working_day: string; notice: "worked" | "paid" }) =>
  post<{ id: number; status: string }>("/api/v1/terminations", b);
export const reviewTermination = (id: number, decision: "forward" | "decline", hr_note: string) =>
  post<{ id: number; status: string; approval_id: number | null }>(`/api/v1/terminations/${id}/review`, { decision, hr_note });
export const withdrawTermination = (id: number) => post<{ id: number; status: string }>(`/api/v1/terminations/${id}/withdraw`, {});
export const adjustments = (year: number, month: number) => json<AdjustmentRow[]>(`/api/v1/payroll/adjustments?year=${year}&month=${month}`);
export const proposeAdjustment = (b: { year: number; month: number; kind: string; note: string; lines: { employee_code: string; amount: number }[] }) =>
  post<{ approval_id: number | null; status: "pending" | "approved"; people: number; total: number; approver: string | null }>("/api/v1/payroll/adjustments", b);
export const settlementEstimate = (code: string, type?: Separation, lwd?: string) =>
  json<SettlementEstimate>(`/api/v1/payroll/settlement-estimate?employee_code=${encodeURIComponent(code)}${type ? `&separation_type=${type}` : ""}${lwd ? `&last_working_day=${lwd}` : ""}`);
export const settlements = () => json<SettlementRow[]>("/api/v1/payroll/settlements");
export const proposeSettlement = (employee_code: string, separation_type?: Separation, last_working_day?: string) =>
  post<{ settlement_id: number; approval_id: number; total: number; approver: string }>("/api/v1/payroll/settlements", { employee_code, separation_type: separation_type ?? null, last_working_day: last_working_day || null });
export const myProvidentFund = () => json<ProvidentFund>("/api/v1/payslips/me/provident-fund");

// ---- S1: rosters, overtime approval, leave encashment ----
export const rosterWeek = (start: string, department?: string) =>
  json<RosterWeek>(`/api/v1/rosters?start=${start}${department ? `&department_code=${encodeURIComponent(department)}` : ""}`);
export const saveRoster = (entries: RosterEntry[]) =>
  json<{ saved: number; cleared: number; people: number }>("/api/v1/rosters", { method: "PUT", body: JSON.stringify({ entries }) });
export const myRoster = (start: string) => json<MyRoster>(`/api/v1/rosters/me?start=${start}`);
export const overtimeMonth = (month: string) => json<OvertimeMonth>(`/api/v1/attendance/overtime?month=${month}`);
export const approveOvertime = (employee_code: string, month: string) =>
  post<{ employee_code: string; month: string; days: number; minutes: number }>("/api/v1/attendance/overtime/approve", { employee_code, month });
export const leaveEncashment = (year: number) => json<Encashment>(`/api/v1/payroll/leave-encashment?year=${year}`);
export const sendLeaveEncashment = (b: { year: number; pay_year: number; pay_month: number }) =>
  post<{ approval_id: number | null; status: "pending" | "approved"; people: number; total: number; approver: string | null }>("/api/v1/payroll/leave-encashment", b);

// ---- leave credits ----
export const myCredits = () => json<MyCredits>("/api/v1/leave/credits/me");
export const claimCompDay = (b: { work_date: string; note?: string }) => post<CreditSent>("/api/v1/leave/credits/claim", b);
export const recentCredits = () => json<LeaveCredit[]>("/api/v1/leave/credits");
export const creditLeave = (b: { employee_code: string; leave_type: string; days: number; year?: number; reason: string }) => post<CreditSent>("/api/v1/leave/credits", b);
// ---- home office ----
export const myHomeOffice = () => json<MyHomeOffice>("/api/v1/attendance/home-office/me");
export const askHomeOffice = (b: { start_date: string; end_date: string; reason: string }) => post<HomeOfficeSent>("/api/v1/attendance/home-office", b);
export const cancelHomeOffice = (id: number) => post<{ cancelled: boolean }>(`/api/v1/attendance/home-office/${id}/cancel`, {});
export const setHomeOfficePolicy = (b: HomeOfficePolicy) => json<HomeOfficePolicy>("/api/v1/attendance/home-office/policy", { method: "PUT", body: JSON.stringify(b) });
export const setCompRules = (b: { expires_after_days: number; min_worked_minutes: number }) =>
  json<{ expires_after_days: number; min_worked_minutes: number }>("/api/v1/leave/policies/compensatory", { method: "PUT", body: JSON.stringify(b) });
// ---- S3: dependants, claims, loans ----
export const myBenefits = () => json<MyBenefits>("/api/v1/benefits/me");
export const addDependant = (b: { full_name: string; relation: "spouse" | "child"; birth_date: string }) => post<Dependant>("/api/v1/benefits/dependants", b);
export const removeDependant = (id: number) => json<{ id: number; status: string }>(`/api/v1/benefits/dependants/${id}`, { method: "DELETE" });
export const pendingDependants = () => json<DependantPending[]>("/api/v1/benefits/dependants/pending");
export const verifyDependant = (id: number, verified: boolean) => post<{ status: string }>(`/api/v1/benefits/dependants/${id}/verify`, { verified });
/** The receipt goes base64 encoded in the JSON body (the server does not take multipart forms). */
export const submitClaim = async (b: ClaimIn, receipt: File) =>
  post<{ claim_id: number; approval_id: number; status: string; approver: string }>("/api/v1/claims", { ...b, receipt: await base64(receipt) });
export const cancelClaim = (id: number) => post<{ status: string }>(`/api/v1/claims/${id}/cancel`, {});
export const claims = (status?: string) => json<Claim[]>(`/api/v1/claims${status ? `?status=${encodeURIComponent(status)}` : ""}`);
export const receiptPath = (id: number) => `/api/v1/claims/${id}/receipt`;
export const myLoans = () => json<MyLoans>("/api/v1/loans/me");
export const askLoan = (b: { amount: number; months: number; reason: string }) =>
  post<{ loan_id: number; approval_id: number; status: string; instalment: number; approver: string }>("/api/v1/loans", b);
export const cancelLoan = (id: number) => post<{ status: string }>(`/api/v1/loans/${id}/cancel`, {});
export const loans = () => json<Loan[]>("/api/v1/loans");
// ---- S3: benefit plans, gratuity provision ----
export const myPlans = () => json<MyPlans>("/api/v1/benefits/plans/me");
export const benefitPlans = () => json<Plan[]>("/api/v1/benefits/plans");
export const addPlan = (b: PlanIn) => post<Plan>("/api/v1/benefits/plans", b);
export const closePlan = (id: number) => post<{ id: number; active: boolean; people_ended: number }>(`/api/v1/benefits/plans/${id}/close`);
export const openWindow = (opens_on: string, closes_on: string) => post<{ id: number; opens_on: string; closes_on: string }>("/api/v1/benefits/windows", { opens_on, closes_on });
export const enrol = (b: { plan_id: number; dependant_ids: number[]; nominees: Nominee[]; life_event: string | null }) => post<EnrolmentSent>("/api/v1/benefits/enrolments", b);
export const leavePlan = (plan_id: number, life_event: string | null) => post<EnrolmentSent>("/api/v1/benefits/enrolments/leave", { plan_id, life_event });
export const cancelEnrolment = (id: number) => post<{ enrolment_id: number; status: string }>(`/api/v1/benefits/enrolments/${id}/cancel`);
export const enrolments = (plan_id?: number) => json<Enrolment[]>(`/api/v1/benefits/enrolments${plan_id ? `?plan_id=${plan_id}` : ""}`);
export const benefitWindows = () => json<BenefitWindow[]>("/api/v1/benefits/windows");
export const closeWindow = (id: number) => post<BenefitWindow>(`/api/v1/benefits/windows/${id}/close`);
export const gratuityProvision = (year: number, month: number) => json<Provision>(`/api/v1/payroll/gratuity-provision?year=${year}&month=${month}`);
// ---- S4: e-signature, letters ----
export const mySignatures = () => json<SignatureOut[]>("/api/v1/signatures/me");
export const signaturePath = (id: number) => `/api/v1/signatures/${id}/file`;
/** The 6-digit code arrives as an in-app notification, never in this response. */
export const sendSignCode = (id: number) => post<{ id: number; sent: boolean; expires_in_minutes: number }>(`/api/v1/signatures/${id}/code`);
export const sign = (id: number, full_name: string, code: string) =>
  post<{ id: number; status: string; signed_at: string; document_sha256: string }>(`/api/v1/signatures/${id}/sign`, { full_name, code });
export const letterTemplates = () => json<LetterTemplate[]>("/api/v1/letters/templates");
export const saveTemplate = (b: TemplateIn) => post<LetterTemplate>("/api/v1/letters/templates", b);
export const loadStarterTemplates = () => post<{ added: string[] }>("/api/v1/letters/templates/starters");
export const retireTemplate = (key: string) => post<{ key: string; active: boolean }>(`/api/v1/letters/templates/${encodeURIComponent(key)}/retire`);
export const previewLetter = (b: LetterIn) => post<{ template: string; body: string; requires_signature: boolean }>("/api/v1/letters/preview", b);
export const draftLetter = (b: LetterIn) => post<{ id: number; status: string; approval_id: number }>("/api/v1/letters", b);
export const letters = (status?: string) => json<LetterRow[]>(`/api/v1/letters${status ? `?status=${encodeURIComponent(status)}` : ""}`);
export const myLetters = () => json<LetterRow[]>("/api/v1/letters/me");
export const cancelLetter = (id: number) => post<{ id: number; status: string }>(`/api/v1/letters/${id}/cancel`);
export const letterPath = (id: number) => `/api/v1/letters/${id}/file`;
// ---- S4: discipline (case pages are served no-store; nothing here is kept beyond the in-memory query cache) ----
export const disciplinePolicy = () => json<DisciplinePolicy>("/api/v1/discipline/policy");
export const setDisciplinePolicy = (b: DisciplinePolicy) => json<DisciplinePolicy>("/api/v1/discipline/policy", { method: "PUT", body: JSON.stringify(b) });
export const reportConduct = (employee_code: string, allegation: string) => post<{ id: number; status: string }>("/api/v1/discipline/reports", { employee_code, allegation });
export const myConductReports = () => json<ConductReport[]>("/api/v1/discipline/reports/mine");
export const openCase = (employee_code: string, allegation: string) => post<{ id: number; status: string }>("/api/v1/discipline/cases", { employee_code, allegation });
export const disciplineCases = () => json<CaseRow[]>("/api/v1/discipline/cases");
export const caseFile = (id: number) => json<CaseFile>(`/api/v1/discipline/cases/${id}`);
/** One step on a case: assign, charge, suspend, lift-suspension, hearing, report, decide or close. */
export const caseStep = (id: number, step: string, body: object) => post<{ id: number; status: string; manual_step?: string | null }>(`/api/v1/discipline/cases/${id}/${step}`, body);
export const noticePath = (id: number) => `/api/v1/discipline/cases/${id}/notice`;
export const myCases = () => json<MyCase[]>("/api/v1/discipline/me");
export const appealCase = (id: number, grounds: string) => post<{ id: number }>(`/api/v1/discipline/me/${id}/appeal`, { grounds });
export const replyToCase = (id: number, reply_text: string) => post<{ id: number }>(`/api/v1/discipline/me/${id}/reply`, { reply_text });
// ---- S4: anonymous engagement surveys ----
export const createSurvey = (b: SurveyIn) => post<Survey>("/api/v1/surveys", b);
export const surveys = () => json<Survey[]>("/api/v1/surveys");
export const openSurveys = () => json<Survey[]>("/api/v1/surveys/open");
export const setSurveyState = (id: number, what: "open" | "close") => post<{ id: number; status: string }>(`/api/v1/surveys/${id}/${what}`);
export const respondSurvey = (id: number, answers: Record<string, number | string>) => post<{ received: boolean; note: string }>(`/api/v1/surveys/${id}/respond`, { answers });
export const surveyResults = (id: number) => json<SurveyResults>(`/api/v1/surveys/${id}/results`);
// ---- S4: signature records for HR (listing and checking are audited by the server) ----
export const signatureRecords = (f: { status?: string; kind?: string; employee_code?: string }) =>
  json<SignatureRecord[]>(`/api/v1/signatures?${new URLSearchParams(Object.entries(f).filter(([, v]) => v) as [string, string][])}`);
export const signatureEvidence = (id: number) => json<SignatureEvidence>(`/api/v1/signatures/${id}/evidence`);
// ---- S5: reports (library, builder, exports, saved, schedules) and dashboard widgets ----
export const reportLibrary = () => json<LibraryReport[]>("/api/v1/reports/library");
/** Person-level results are only kept in memory by the caller (never in sessionStorage or localStorage). */
export const runReport = (report_key: string | null, spec: ReportSpec) => post<ReportResult>("/api/v1/reports/run", { report_key, spec });
export const createExport = (report_key: string | null, spec: ReportSpec, format: ExportFormat) => post<ReportExport>("/api/v1/reports/exports", { report_key, spec, format });
export const myExports = () => json<ReportExport[]>("/api/v1/reports/exports");
export const downloadExport = (e: Pick<ReportExport, "id" | "file_name">) => downloadProtected(`/api/v1/reports/exports/${e.id}/file`, e.file_name);
export const savedReports = () => json<SavedReport[]>("/api/v1/reports/saved");
export const saveReport = (b: SavedReportIn, id?: number) =>
  json<{ id: number }>(`/api/v1/reports/saved${id ? `/${id}` : ""}`, { method: id ? "PUT" : "POST", body: JSON.stringify(b) });
export const deleteSavedReport = (id: number) => json<unknown>(`/api/v1/reports/saved/${id}`, { method: "DELETE" });
export const reportSchedules = () => json<ReportSchedule[]>("/api/v1/reports/schedules");
export const scheduleReport = (b: ScheduleIn) => post<{ id: number; next_run_on: string }>("/api/v1/reports/schedules", b);
export const changeSchedule = (id: number, change: { active?: boolean; remove?: boolean }) =>
  json<unknown>(`/api/v1/reports/schedules/${id}`, { method: "PATCH", body: JSON.stringify(change) });
export const dashboardWidgets = () => json<Widget[]>("/api/v1/dashboard/widgets");
