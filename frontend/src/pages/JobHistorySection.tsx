import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, humanize, isoDay } from "../format";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";

/** HR: the person's dated job records, and their job (and pay, if your role reads pay) on any date. */
export default function JobHistorySection({ code }: { code: string }) {
  const hist = useQuery({ queryKey: ["job-history", code], queryFn: () => api.jobHistory(code) });
  const [day, setDay] = useState(isoDay(new Date()));
  const on = useQuery({ queryKey: ["job-as-of", code, day], queryFn: () => api.jobAsOf(code, day), enabled: /^\d{4}-\d{2}-\d{2}$/.test(day) });
  const j = on.data;
  const facts: [string, string | null | undefined][] = j?.employed ? [
    ["Designation", j.designation], ["Department", j.department], ["Manager", j.manager], ["Shift", j.shift], ["Location", j.work_location],
    ["Gross (BDT)", j.gross != null ? j.gross.toLocaleString("en-BD") : null], ["Pay policy", j.pay_policy_version != null ? `Version ${j.pay_policy_version}` : null],
  ] : [];
  return (
    <section aria-labelledby="jobs-title">
      <h3 id="jobs-title">Job records</h3>
      {hist.isPending ? <Loading /> : hist.isError ? <p className="error" role="alert">{errorText(hist.error)}</p> : hist.data.length === 0 ? <EmptyState title="No job records" /> : (
        <div className="table-wrap"><table className="grid"><thead><tr><th>From</th><th>To</th><th>Change</th><th>Department</th><th>Designation</th><th>Manager</th><th>Shift</th><th>Location</th></tr></thead>
          <tbody>{hist.data.map((h) => (
            <tr key={h.valid_from}><td>{h.valid_from}</td><td>{h.valid_to ?? "Now"}</td><td>{humanize(h.change)}</td><td>{h.department ?? "—"}</td><td>{h.designation ?? "—"}</td>
              <td>{h.manager ? <>{h.manager} <span className="muted ui-num">{h.manager_code}</span></> : "—"}</td><td>{h.shift ?? "—"}</td><td>{h.work_location}</td></tr>
          ))}</tbody></table></div>
      )}
      <h4>Job on a date</h4>
      <div className="ui-toolbar">
        <label>Date<input type="date" value={day} onChange={(e) => setDay(e.target.value)} /></label>
      </div>
      {on.isError ? <p className="error" role="alert">{errorText(on.error)}</p> : j && (
        <div role="status">
          {j.employed
            ? <dl className="facts ui-num">{facts.filter(([, v]) => v).map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
            : <p className="muted">Not employed on that date.</p>}
        </div>
      )}
    </section>
  );
}
