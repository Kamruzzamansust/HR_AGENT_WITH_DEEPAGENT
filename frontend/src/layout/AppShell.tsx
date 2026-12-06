import { lazy, Suspense, useCallback, useEffect, useRef, useState, type ReactElement } from "react";
import { NavLink, Route, Routes, useLocation } from "react-router-dom";
import Notifications from "../components/Notifications";
import HomePage from "../pages/HomePage";
import NotFoundPage from "../pages/NotFoundPage";
import type { Me } from "../types";
import CopilotDrawer from "./CopilotDrawer";
import { navFor, routesFor, type NavItem } from "./nav";

// Each page loads when first opened, so the first screen does not wait for the whole app.
const AuditPage = lazy(() => import("../pages/AuditPage"));
const UsersPage = lazy(() => import("../pages/UsersPage"));
const AnalyticsPage = lazy(() => import("../pages/AnalyticsPage"));
const ReportsPage = lazy(() => import("../pages/ReportsPage"));
const AnnouncementsPage = lazy(() => import("../pages/AnnouncementsPage"));
const ApplicationPage = lazy(() => import("../pages/ApplicationPage"));
const ApprovalsPage = lazy(() => import("../pages/ApprovalsPage"));
const AssetsPage = lazy(() => import("../pages/AssetsPage"));
const AssistantPage = lazy(() => import("../pages/AssistantPage"));
const AttendancePage = lazy(() => import("../pages/AttendancePage"));
const BenefitsPage = lazy(() => import("../pages/BenefitsPage"));
const BenefitsAdminPage = lazy(() => import("../pages/BenefitsAdminPage"));
const DevelopmentPage = lazy(() => import("../pages/DevelopmentPage"));
const FeedbackPage = lazy(() => import("../pages/FeedbackPage"));
const ColleagueFeedbackPage = lazy(() => import("../pages/ColleagueFeedbackPage"));
const GrievanceCasePage = lazy(() => import("../pages/GrievanceCasePage"));
const GrievancesPage = lazy(() => import("../pages/GrievancesPage"));
const HelpdeskPage = lazy(() => import("../pages/HelpdeskPage"));
const HelpdeskQueuePage = lazy(() => import("../pages/HelpdeskQueuePage"));
const LeaveAdjustmentsPage = lazy(() => import("../pages/LeaveAdjustmentsPage"));
const LeavePage = lazy(() => import("../pages/LeavePage"));
const LettersPage = lazy(() => import("../pages/LettersPage"));
const LibraryPage = lazy(() => import("../pages/LibraryPage"));
const SignPage = lazy(() => import("../pages/SignPage"));
const DisciplinePage = lazy(() => import("../pages/DisciplinePage"));
const MyCasesPage = lazy(() => import("../pages/MyCasesPage"));
const SurveysPage = lazy(() => import("../pages/SurveysPage"));
const SignatureRecordsPage = lazy(() => import("../pages/SignatureRecordsPage"));
const MasterDataPage = lazy(() => import("../pages/MasterDataPage"));
const MonitoringPage = lazy(() => import("../pages/MonitoringPage"));
const MyInterviewsPage = lazy(() => import("../pages/MyInterviewsPage"));
const MyPayslipsPage = lazy(() => import("../pages/MyPayslipsPage"));
const MyReviewPage = lazy(() => import("../pages/MyReviewPage"));
const NewEmployeePage = lazy(() => import("../pages/NewEmployeePage"));
const OrgChartPage = lazy(() => import("../pages/OrgChartPage"));
const PayrollPage = lazy(() => import("../pages/PayrollPage"));
const PeoplePage = lazy(() => import("../pages/PeoplePage"));
const PersonPage = lazy(() => import("../pages/PersonPage"));
const ProfilePage = lazy(() => import("../pages/ProfilePage"));
const RecruitmentPage = lazy(() => import("../pages/RecruitmentPage"));
const RostersPage = lazy(() => import("../pages/RostersPage"));
const ReviewCyclesPage = lazy(() => import("../pages/ReviewCyclesPage"));
const ReviewFormPage = lazy(() => import("../pages/ReviewFormPage"));
const TasksPage = lazy(() => import("../pages/TasksPage"));
const TicketPage = lazy(() => import("../pages/TicketPage"));
const TrainingPage = lazy(() => import("../pages/TrainingPage"));
const VacancyPage = lazy(() => import("../pages/VacancyPage"));
const WorkflowsPage = lazy(() => import("../pages/WorkflowsPage"));
const TerminationsPage = lazy(() => import("../pages/TerminationsPage"));

/** Menu items grouped by section, in first-seen order. */
function sections(items: NavItem[]): [string, NavItem[]][] {
  const groups = new Map<string, NavItem[]>();
  items.forEach((i) => groups.set(i.section, [...(groups.get(i.section) ?? []), i]));
  return [...groups];
}

/** "hr_manager" -> "HR manager" */
const roleLabel = (role: string) => {
  const t = role.split("_").map((w) => (w === "hr" ? "HR" : w)).join(" ");
  return t.charAt(0).toUpperCase() + t.slice(1);
};

const initials = (name: string) => name.split(/[\s.@]+/).filter(Boolean).slice(0, 2).map((w) => w[0].toUpperCase()).join("");

/** The brand mark: a river splitting into a delta, for Meghna. */
function Mark() {
  return (
    <svg className="brand-mark" width="28" height="28" viewBox="0 0 28 28" aria-hidden="true">
      <rect width="28" height="28" rx="7" fill="currentColor" opacity=".14" />
      <path d="M14 5v7M14 12c0 4-5 6-7 11M14 12c0 4 5 6 7 11M14 12v11" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
    </svg>
  );
}

export default function AppShell({ user, onSignOut }: { user: Me; onSignOut: () => void }) {
  const [menu, setMenu] = useState(false);
  const [drawer, setDrawer] = useState(false);
  const onAssistantPage = useLocation().pathname.startsWith("/assistant");
  const closeDrawer = useCallback(() => setDrawer(false), []);
  const toggleRef = useRef<HTMLButtonElement>(null);
  const navRef = useRef<HTMLElement>(null);
  // On a phone the menu slides over the page: focus moves into it, and Escape closes it and returns focus to the menu button.
  useEffect(() => {
    if (!menu) return;
    navRef.current?.querySelector<HTMLElement>("a, button")?.focus();
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") { setMenu(false); toggleRef.current?.focus(); } };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [menu]);
  const name = user.full_name ?? user.email;
  // Routes come from the same list as the menu, so a page the menu hides cannot be opened by typing its address.
  const pages: Record<string, ReactElement> = {
    "/": <HomePage user={user} />, "/profile": <ProfilePage />, "/leave": <LeavePage user={user} />, "/attendance": <AttendancePage />,
    "/approvals": <ApprovalsPage user={user} />, "/helpdesk": <HelpdeskPage />, "/assistant": <AssistantPage />,
    "/people": <PeoplePage user={user} />, "/people/new": <NewEmployeePage />, "/people/:code": <PersonPage user={user} />,
    "/org": <OrgChartPage user={user} />, "/masterdata": <MasterDataPage user={user} />,
    "/workflows": <WorkflowsPage />, "/terminations": <TerminationsPage user={user} />, "/tasks": <TasksPage user={user} />, "/assets": <AssetsPage />, "/rosters": <RostersPage user={user} />, "/leave-adjustments": <LeaveAdjustmentsPage user={user} />,
    "/recruitment": <RecruitmentPage user={user} />, "/recruitment/:code": <VacancyPage user={user} />,
    "/recruitment/applications/:ref": <ApplicationPage user={user} />, "/interviews": <MyInterviewsPage />,
    "/reviews": <MyReviewPage user={user} />, "/reviews/forms/:id": <ReviewFormPage user={user} />, "/reviews/cycles": <ReviewCyclesPage user={user} />,
    "/helpdesk/:id": <TicketPage user={user} />, "/helpdesk/queue": <HelpdeskQueuePage />, "/library": <LibraryPage user={user} />,
    "/letters": <LettersPage user={user} />, "/development": <DevelopmentPage user={user} />, "/training": <TrainingPage user={user} />,
    "/grievances": <GrievancesPage user={user} />, "/grievances/:code": <GrievanceCasePage user={user} />, "/feedback": <FeedbackPage />, "/colleague-feedback": <ColleagueFeedbackPage />,
    "/analytics": <AnalyticsPage user={user} />, "/reports": <ReportsPage />, "/monitoring": <MonitoringPage user={user} />, "/announcements": <AnnouncementsPage user={user} />,
    "/payslips": <MyPayslipsPage />, "/benefits": <BenefitsPage />, "/sign": <SignPage />, "/my-cases": <MyCasesPage user={user} />, "/discipline": <DisciplinePage user={user} />, "/surveys": <SurveysPage user={user} />, "/signature-records": <SignatureRecordsPage />, "/benefits-admin": <BenefitsAdminPage user={user} />, "/payroll": <PayrollPage user={user} />,
    "/admin/audit": <AuditPage />, "/admin/users": <UsersPage user={user} />,
  };

  return (
    <div className="app">
      <header className="topbar">
        <button ref={toggleRef} className="icon-btn nav-toggle" aria-label="Show menu" aria-expanded={menu} aria-controls="app-nav" onClick={() => setMenu((m) => !m)}>
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h16" /></svg>
        </button>
        <div className="brand"><Mark /><h1>Meghna HRIS</h1></div>
        <div className="topbar-actions">
          {user.can_use_assistant && !onAssistantPage && (
            <button className="assist-btn" aria-expanded={drawer} onClick={() => setDrawer((d) => !d)}>Ask the assistant</button>
          )}
          <Notifications />
          <div className="who">
            <span className="avatar" aria-hidden="true">{initials(name)}</span>
            <span className="who-text"><span className="who-name">{name}</span><span className="who-role">{roleLabel(user.role)}</span></span>
          </div>
          <button className="ghost" onClick={onSignOut}>Sign out</button>
        </div>
      </header>
      <div className="app-body">
        {menu && <div className="nav-backdrop" onClick={() => setMenu(false)} aria-hidden="true" />}
        <nav ref={navRef} id="app-nav" className={menu ? "app-nav open" : "app-nav"} aria-label="Main menu">
          {sections(navFor(user)).map(([section, items]) => (
            <div key={section} className="nav-group">
              {section && !(items.length === 1 && items[0].label === section) && <h2 className="nav-heading">{section}</h2>}
              {items.map((i) => <NavLink key={i.to} to={i.to} end={i.to === "/"} onClick={() => setMenu(false)}>{i.label}</NavLink>)}
            </div>
          ))}
        </nav>
        <main className="app-main">
          <Suspense fallback={<div className="ui-page" aria-busy="true"><span className="ui-skeleton" style={{ width: "30%", height: 24 }} /><span className="ui-skeleton" style={{ height: 160 }} /></div>}>
            <Routes>
              {routesFor(user).map((path) => <Route key={path} path={path} element={pages[path]} />)}
              <Route path="*" element={<NotFoundPage />} />
            </Routes>
          </Suspense>
        </main>
        {user.can_use_assistant && <CopilotDrawer open={drawer && !onAssistantPage} onClose={closeDrawer} />}
      </div>
    </div>
  );
}
