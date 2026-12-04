import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, humanize, isoDay } from "../format";

/** HR: the person's dated job records, and their job (and pay, if your role reads pay) on any date. */
export default function JobHistorySection({ code }: { code: string }) {
  const hist = useQuery({ queryKey: ["job-history", code], queryFn: () => api.jobHistory(code) });
  const [day, setDay] = useState(isoDay(new Date()));
  const on = useQuery({ queryKey: ["job-as-of", code, day], queryFn: () => api.jobAsOf(code, day), enabled: /^\d{4}-\d{2}-\d{2}$/.test(day) });
  const j = on.data;
  return (
    <section>
      <h3>Job history</h3>
      {hist.isError ? <p className="error">{errorText(hist.error)}</p> : hist.data && (
        <table className="grid"><thead><tr><th>From</th><th>To</th><th>Change</th><th>Department</th><th>Designation</th><th>Manager</th><th>Shift</th><th>Location</th></tr></thead>
          <tbody>{hist.data.map((h) => (
            <tr key={h.valid_from}><td>{h.valid_from}</td><td>{h.valid_to ?? "now"}</td><td>{humanize(h.change)}</td><td>{h.department ?? "-"}</td><td>{h.designation ?? "-"}</td>
              <td>{h.manager ? `${h.manager} (${h.manager_code})` : "-"}</td><td>{h.shift ?? "-"}</td><td>{h.work_location}</td></tr>
          ))}</tbody></table>
      )}
      <label className="inline">On<input type="date" value={day} onChange={(e) => setDay(e.target.value)} /></label>
      {on.isError ? <p className="error">{errorText(on.error)}</p> : j && (
        <p role="status">{j.employed ? <>{j.designation}, {j.department}{j.manager ? `, reporting to ${j.manager}` : ""}{j.shift ? `, ${j.shift} shift` : ""}, {j.work_location}
          {j.gross != null && <> · gross {j.gross.toLocaleString("en-BD")} BDT</>}{j.pay_policy_version != null && <span className="muted"> · pay policy v{j.pay_policy_version}</span>}</>
          : <span className="muted">Not employed on that date.</span>}</p>
      )}
    </section>
  );
}
