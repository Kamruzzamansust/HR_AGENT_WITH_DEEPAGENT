import { lazy, Suspense, useCallback, useState, type ReactElement } from "react";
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

export default function AppShell({ user, onSignOut }: { user: Me; onSignOut: () => void }) {
  const [menu, setMenu] = useState(false);
  const [drawer, setDrawer] = useState(false);
  const onAssistantPage = useLocation().pathname.startsWith("/assistant");
  const closeDrawer = useCallback(() => setDrawer(false), []);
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
        <button className="icon nav-toggle" aria-label="Show navigation" aria-expanded={menu} onClick={() => setMenu((m) => !m)}>☰</button>
        <h1>Meghna HRIS</h1>
        <span className="who">{user.full_name ?? user.email} · {user.role.replaceAll("_", " ")}</span>
        {user.can_use_assistant && !onAssistantPage && (
          <button aria-expanded={drawer} onClick={() => setDrawer((d) => !d)}>Ask the assistant</button>
        )}
        <Notifications />
        <button onClick={onSignOut}>Sign out</button>
      </header>
      <div className="app-body">
        <nav className={menu ? "app-nav open" : "app-nav"} aria-label="Sections">
          {sections(navFor(user)).map(([section, items]) => (
            <div key={section} className="nav-group">
              {section && !(items.length === 1 && items[0].label === section) && <h2 className="nav-heading">{section}</h2>}
              {items.map((i) => <NavLink key={i.to} to={i.to} end={i.to === "/"} onClick={() => setMenu(false)}>{i.label}</NavLink>)}
            </div>
          ))}
        </nav>
        <main className="app-main">
          <Suspense fallback={<div className="page"><p className="muted">Loading…</p></div>}>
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
