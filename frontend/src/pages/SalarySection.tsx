import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText } from "../format";
import type { Me } from "../types";
import Drawer from "../components/ui/Drawer";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";

const money = (n: number | null | undefined) => (n == null ? "—" : n.toLocaleString("en-BD"));

/** Pay on the person page, for the payroll officer and the HR manager. A change is a proposal the HR manager approves. */
export default function SalarySection({ user, code }: { user: Me; code: string }) {
  const q = useQuery({ queryKey: ["salary", code], queryFn: () => api.salary(code) });
  const [open, setOpen] = useState(false);
  const [sent, setSent] = useState("");
  const canPropose = user.permissions.includes("compensation.propose") && code !== user.employee_code;
  const head = (
    <div className="row-head">
      <h3 id="salary-title">Salary <span className="muted">(BDT a month)</span></h3>
      {canPropose && q.data && <button onClick={() => { setSent(""); setOpen(true); }}>Propose a pay change</button>}
    </div>
  );
  if (q.isPending) return <section aria-labelledby="salary-title">{head}<Loading /></section>;
  if (q.isError) return <section aria-labelledby="salary-title">{head}<p className="error" role="alert">{errorText(q.error)}</p></section>;
  const s = q.data;
  return (
    <section aria-labelledby="salary-title">
      {head}
      {sent && <p className="ui-callout info" role="status">{sent}</p>}
      {s.current ? (
        <dl className="facts ui-num">
          <div><dt>Gross</dt><dd>{money(s.current.gross)}</dd></div><div><dt>Basic</dt><dd>{money(s.current.basic)}</dd></div>
          <div><dt>House rent</dt><dd>{money(s.current.house_rent)}</dd></div><div><dt>Medical</dt><dd>{money(s.current.medical)}</dd></div>
          <div><dt>Conveyance</dt><dd>{money(s.current.conveyance)}</dd></div><div><dt>Since</dt><dd>{s.current.effective_from}</dd></div>
          <div><dt>Pay band ({s.designation})</dt><dd>{money(s.pay_band.min)} to {money(s.pay_band.max)}</dd></div>
        </dl>
      ) : <EmptyState title="No salary in force today" />}
      {s.scheduled.map((x) => (
        <p key={x.effective_date} className="ui-callout info" role="status">
          Scheduled from <span className="ui-num">{x.effective_date}</span>: gross <span className="ui-num">{money(x.new_gross)}</span>{x.reason ? ` (${x.reason})` : ""}
        </p>
      ))}
      {s.history.length > 0 && (
        <>
          <h4>Changes</h4>
          <div className="table-wrap"><table className="grid"><thead><tr><th>From</th><th className="num">Old gross</th><th className="num">New gross</th><th>Reason</th></tr></thead>
            <tbody>{s.history.map((h, i) => <tr key={i}><td>{h.effective_date}</td><td className="num">{money(h.old_gross)}</td><td className="num">{money(h.new_gross)}</td><td>{h.reason}</td></tr>)}</tbody></table></div>
        </>
      )}
      {canPropose && (
        <Drawer open={open} title="Propose a pay change" onClose={() => setOpen(false)}>
          <Revise code={code} band={s.pay_band} onSent={(m) => { setOpen(false); setSent(m); }} />
        </Drawer>
      )}
    </section>
  );
}

function Revise({ code, band, onSent }: { code: string; band: { min: number; max: number }; onSent: (msg: string) => void }) {
  const qc = useQueryClient();
  const [f, setF] = useState({ new_gross: "", effective_date: "", reason: "" });
  const go = useMutation({
    mutationFn: () => api.proposeRevision(code, { new_gross: Number(f.new_gross), effective_date: f.effective_date, reason: f.reason.trim() }),
    onSuccess: (r) => {
      qc.invalidateQueries({ queryKey: ["approvals"] }); setF({ new_gross: "", effective_date: "", reason: "" });
      onSent(`Request #${r.approval_id} is waiting for the HR manager. Pay changes only when it is approved.`);
    },
  });
  return (
    <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); go.mutate(); }}>
      <label>New gross (BDT)<input required type="number" min={band.min} max={band.max} value={f.new_gross} onChange={(e) => setF({ ...f, new_gross: e.target.value })} /></label>
      <p className="ui-help">Within the pay band: <span className="ui-num">{money(band.min)}</span> to <span className="ui-num">{money(band.max)}</span>.</p>
      <label>From month (starts on the 1st)<input required type="month" value={f.effective_date.slice(0, 7)} onChange={(e) => setF({ ...f, effective_date: e.target.value ? `${e.target.value}-01` : "" })} /></label>
      <label>Reason<input required minLength={3} maxLength={80} placeholder="Annual increment" value={f.reason} onChange={(e) => setF({ ...f, reason: e.target.value })} /></label>
      <div className="buttons"><button className="primary" disabled={go.isPending}>Send to the HR manager</button></div>
      {go.isError && <p className="error" role="alert">{errorText(go.error)}</p>}
    </form>
  );
}
