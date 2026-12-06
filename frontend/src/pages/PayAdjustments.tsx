import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { approverText, errorText, humanize } from "../format";
import Drawer from "../components/ui/Drawer";
import EmptyState from "../components/ui/EmptyState";
import { Status } from "../components/ui/StatusBadge";

const KINDS = ["festival_bonus", "performance_bonus", "profit_bonus", "arrear", "leave_encashment", "other_earning", "recovery"];
const money = (n: number) => n.toLocaleString("en-BD");

/** Parses "EMP-010 5000" lines (space, tab, comma or semicolon between code and amount). Thousands commas are allowed in the
 * amount ("5,000", "1,00,000"); anything else on the line makes the amount NaN, so the form refuses it instead of sending a wrong number. */
export function parseLines(text: string): { employee_code: string; amount: number }[] {
  return text.split("\n").map((l) => l.trim()).filter(Boolean).map((l) => {
    const m = l.match(/^(\S+?)[\s,;]+(\d+(?:,\d+)*)$/);
    return m ? { employee_code: m[1].toUpperCase(), amount: Number(m[2].replace(/,/g, "")) } : { employee_code: (l.split(/[\s,;]/)[0] ?? "").toUpperCase(), amount: NaN };
  });
}

/** One month's adjustments: ask for one (the HR manager approves) and see each line's status. */
export default function PayAdjustments({ year, month, open }: { year: number; month: number; open: boolean }) {
  const qc = useQueryClient();
  const list = useQuery({ queryKey: ["payroll", "adjustments", year, month], queryFn: () => api.adjustments(year, month) });
  const [f, setF] = useState({ kind: "arrear", note: "", lines: "" });
  const [drawer, setDrawer] = useState(false);
  const bad = parseLines(f.lines).filter((x) => !Number.isInteger(x.amount) || x.amount < 1).map((x) => x.employee_code || "?");
  const go = useMutation({
    mutationFn: () => api.proposeAdjustment({ year, month, kind: f.kind, note: f.note.trim(), lines: parseLines(f.lines) }),
    onSuccess: () => { setF({ ...f, note: "", lines: "" }); setDrawer(false); qc.invalidateQueries({ queryKey: ["payroll"] }); },
  });
  return (
    <section aria-labelledby="adj-title">
      <div className="row-head"><h4 id="adj-title">Adjustments</h4>{open && <button onClick={() => { go.reset(); setDrawer(true); }}>Add an adjustment</button>}</div>
      {go.isSuccess && <p className="ui-callout info" role="status">{go.data.status === "approved"
        ? `Recorded: ${go.data.people} people, ${money(go.data.total)} BDT, within the approval limit. Recalculate the draft.`
        : `Sent: ${go.data.people} people, ${money(go.data.total)} BDT, to ${approverText(go.data.approver ?? "HR manager")}. Recalculate the draft once approved.`}</p>}
      {list.data?.length ? (
        <div className="table-wrap"><table className="grid"><thead><tr><th>Employee</th><th>Kind</th><th className="num">Amount (BDT)</th><th>Reason</th><th>Status</th></tr></thead>
          <tbody>{list.data.map((a) => (
            <tr key={a.id}><td>{a.employee_code} <span className="muted">{a.employee_name}</span></td><td>{humanize(a.kind)}</td>
              <td className="num">{a.deduction ? "−" : "+"}{money(a.amount)}</td><td>{a.note}</td><td><Status value={a.status} /></td></tr>
          ))}</tbody></table></div>
      ) : list.isError ? <p className="error">{errorText(list.error)}</p> : <EmptyState title="No adjustments for this month" />}
      {open ? (
        <Drawer open={drawer} title="Add an adjustment" onClose={() => setDrawer(false)}>
        <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); if (!bad.length) go.mutate(); }}>
          <label>Kind<select value={f.kind} onChange={(e) => setF({ ...f, kind: e.target.value })}>{KINDS.map((k) => <option key={k} value={k}>{humanize(k)}</option>)}</select></label>
          <label className="wide">Reason<input required minLength={3} maxLength={200} value={f.note} onChange={(e) => setF({ ...f, note: e.target.value })} /></label>
          <label className="wide">People and amounts in BDT, one per line (for example: EMP-010 5000)
            <textarea required rows={4} value={f.lines} onChange={(e) => setF({ ...f, lines: e.target.value })} /></label>
          <div className="buttons"><button className="primary" disabled={go.isPending || bad.length > 0}>Send adjustment</button></div>
          {bad.length > 0 && <p className="error wide">Check the amount on: {bad.join(", ")}. Write one code and one whole amount per line, for example EMP-010 5,000.</p>}
          {go.isError && <p className="error wide">{errorText(go.error)}</p>}
        </form>
        </Drawer>
      ) : <p className="ui-help">This month's run is past draft: adjustments go in a later month.</p>}
    </section>
  );
}
