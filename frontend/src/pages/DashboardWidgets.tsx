import { useQuery } from "@tanstack/react-query";
import * as api from "../api";
import { BarChart, LineChart } from "../components/ui/Charts";
import { toPoints } from "../components/ui/chart";
import DataTable from "../components/ui/DataTable";
import EmptyState from "../components/ui/EmptyState";
import { errorText, humanize } from "../format";
import { formatCell, numericColumns } from "../reports";
import type { Widget } from "../types";

/** The role's dashboard widgets: bars, a line over months, or a table. Every chart has its numbers in a table beside it. */
export default function DashboardWidgets() {
  const q = useQuery({ queryKey: ["dashboard", "widgets"], queryFn: api.dashboardWidgets });
  return (
    <section aria-labelledby="dashboard-title" className="ui-tabpanel">
      <h3 id="dashboard-title" className="ui-section-title">Dashboard</h3>
      {q.isPending ? (
        <div className="ui-grid" aria-busy="true">{[0, 1].map((i) => <div key={i} className="ui-card"><span className="ui-skeleton" style={{ width: "40%" }} /><span className="ui-skeleton" style={{ height: 120 }} /></div>)}</div>
      ) : q.isError ? (
        <p className="error" role="alert">{errorText(q.error)} <button onClick={() => q.refetch()}>Try again</button></p>
      ) : q.data.length === 0 ? (
        <EmptyState title="Nothing on your dashboard yet" />
      ) : (
        <div className="ui-grid">{q.data.map((w) => <WidgetCard key={w.key} widget={w} />)}</div>
      )}
    </section>
  );
}

function WidgetCard({ widget: w }: { widget: Widget }) {
  const table = <WidgetTable widget={w} />;
  return (
    <article className="ui-card" aria-labelledby={`w-${w.key}`}>
      <h4 id={`w-${w.key}`}>{w.title}</h4>
      {w.rows.length === 0 ? <EmptyState title="No data yet" /> : w.kind === "table" ? table : (
        <>
          {w.kind === "bars" ? <BarChart data={toPoints(w.rows)} label={w.title} /> : <LineChart data={toPoints(w.rows)} label={w.title} />}
          <details className="ui-disclosure"><summary>Show table</summary>{table}</details>
        </>
      )}
      {w.note && <p className="ui-help">{w.note}</p>}
    </article>
  );
}

function WidgetTable({ widget: w }: { widget: Widget }) {
  const numeric = numericColumns(w.columns, w.rows);
  return (
    <DataTable rows={w.rows} rowKey={(_, i) => i}
      columns={w.columns.map((c, j) => ({
        key: `${j}`, header: humanize(c), numeric: numeric[j],
        cell: (r: unknown[]) => { const f = formatCell(r[j], false); return f.muted ? <span className="muted">{f.text}</span> : f.text; },
      }))} />
  );
}
