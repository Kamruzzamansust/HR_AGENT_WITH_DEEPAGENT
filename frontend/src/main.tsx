import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { lazy, StrictMode, Suspense } from "react";
import { createRoot } from "react-dom/client";
import { publicPage } from "./interviewCode";
import "./styles.css";

// Separate apps: the public pages (interview, offer, careers) and the signed-in HR app. Each loads only its own code.
const App = lazy(() => import("./App"));
const InterviewJoin = lazy(() => import("./components/InterviewJoin"));
const OfferPage = lazy(() => import("./components/OfferPage"));
const CareersPage = lazy(() => import("./components/CareersPage"));
const CareersConfirm = lazy(() => import("./components/CareersPage").then((m) => ({ default: m.CareersConfirm })));

const queries = new QueryClient({ defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } } });
const page = publicPage(window.location.pathname); // public pages need no sign-in, and the HR app is never loaded for them

function Root() {
  if (!page) return <QueryClientProvider client={queries}><App /></QueryClientProvider>;
  if (page.kind === "interview") return <InterviewJoin code={page.code} />;
  if (page.kind === "offer") return <OfferPage code={page.code} />;
  if (page.kind === "careers-confirm") return <CareersConfirm code={page.code} />;
  return <CareersPage />;
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <Suspense fallback={null}>
      <Root />
    </Suspense>
  </StrictMode>,
);
