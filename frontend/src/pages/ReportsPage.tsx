import { useQuery, type UseQueryResult } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import DataTable from "../components/ui/DataTable";
import EmptyState from "../components/ui/EmptyState";
import PageHeader from "../components/ui/PageHeader";
import StatusBadge from "../components/ui/StatusBadge";
import Tabs from "../components/ui/Tabs";
import { errorText } from "../format";
import type { AnalyticsView, LibraryReport } from "../types";
import { FilesTab, SavedTab, SchedulesTab } from "./reports/Lists";
import Runner from "./reports/Runner";

const TABS = [
  { id: "library", label: "Library" }, { id: "builder", label: "Builder" }, { id: "saved", label: "Saved" },
  { id: "files", label: "My files" }, { id: "schedules", label: "Schedules" },
];

/** Standard reports, a builder over the aggregate views, saved and scheduled reports, and your export files. The server checks every call. */
export default function ReportsPage() {
  const [tab, setTab] = useState("library");
  const library = useQuery({ queryKey: ["reports", "library"], queryFn: api.reportLibrary });
  const views = useQuery({ queryKey: ["analytics", "views"], queryFn: api.analyticsViews });
  return (
    <div className="ui-page">
      <PageHeader title="Reports" description="Aggregate reports hide groups under 5 people. Person-level reports are limited to their owners' roles and audited." />
      <Tabs tabs={TABS} active={tab} onChange={setTab} label="Report sections">
        {tab === "library" && <LibraryTab library={library} views={views.data} />}
        {tab === "builder" && (
          views.isPending ? <p className="ui-help" role="status">Loading the views…</p>
            : views.isError ? <p className="error" role="alert">{errorText(views.error)}</p>
            : views.data.length === 0 ? <EmptyState title="No views for your role">Your role has no aggregate views to build on.</EmptyState>
            : <Runner reportKey={null} people={false} params={[]} initialSpec={null} views={views.data} />
        )}
        {tab === "saved" && <SavedTab library={library.data ?? []} />}
        {tab === "files" && <FilesTab />}
        {tab === "schedules" && <SchedulesTab />}
      </Tabs>
    </div>
  );
}

function LibraryTab({ library, views }: { library: UseQueryResult<LibraryReport[]>; views: AnalyticsView[] | undefined }) {
  const [open, setOpen] = useState<LibraryReport | null>(null);
  if (library.isError) return <p className="error" role="alert">{errorText(library.error)}</p>;
  if (open) {
    return (
      <>
        <div className="ui-header">
          <div>
            <h3 className="ui-section-title">{open.title} {open.people && <StatusBadge tone="warn">Person-level, audited</StatusBadge>}</h3>
            <p className="ui-help">{open.description}</p>
          </div>
          <button onClick={() => setOpen(null)}>Back to library</button>
        </div>
        {!open.people && !views ? <p className="ui-help" role="status">Loading…</p> : (
          <Runner key={open.key} reportKey={open.key} people={open.people} params={open.params} initialSpec={open.spec} views={views ?? []} lockView />
        )}
      </>
    );
  }
  return (
    <DataTable
      rows={library.data} loading={library.isPending} rowKey={(r) => r.key} caption="Standard reports"
      empty={<EmptyState title="No reports for your role" />}
      columns={[
        { key: "title", header: "Report", wrap: true, cell: (r) => <><strong>{r.title}</strong><br /><span className="ui-help">{r.description}</span></> },
        { key: "kind", header: "Kind", cell: (r) => (r.people ? <StatusBadge tone="warn">Person-level, audited</StatusBadge> : <StatusBadge>Aggregate</StatusBadge>) },
        { key: "open", header: "Actions", cell: (r) => <div className="ui-actions"><button onClick={() => setOpen(r)} aria-label={`Open ${r.title}`}>Open</button></div> },
      ]}
    />
  );
}
