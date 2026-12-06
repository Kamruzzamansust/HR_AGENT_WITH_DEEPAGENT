import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, humanize } from "../format";
import { Status } from "../components/ui/StatusBadge";

const money = (n: number) => n.toLocaleString("en-BD");
const pad = (m: number) => String(m).padStart(2, "0");

/** For a run handed to Finance: ask for the bank (BEFTN) or wallet file, the HR manager approves, the requester downloads it once.
 *  Account numbers are never shown on screen; they are only in the downloaded file. */
export default function PaymentFiles({ year, month }: { year: number; month: number }) {
  const qc = useQueryClient();
  const list = useQuery({ queryKey: ["payroll", "payment-files", year, month], queryFn: () => api.paymentFiles(year, month) });
  const ask = useMutation({
    mutationFn: (kind: "bank" | "wallet") => api.requestPaymentFile(year, month, kind),
    onSuccess: () => ["payroll", "approvals"].forEach((k) => qc.invalidateQueries({ queryKey: [k] })),
  });
  const get = useMutation({
    mutationFn: (id: number) => api.downloadProtected(api.paymentFilePath(id), `salary-${year}-${pad(month)}.csv`),
    onSettled: () => qc.invalidateQueries({ queryKey: ["payroll", "payment-files", year, month] }),
  });
  return (
    <>
      <h4>Payment files</h4>
      <p className="muted">The file goes to the bank or wallet provider through Finance. Each needs the HR manager's approval and downloads once, by whoever asked for it.</p>
      <div className="buttons">
        <button disabled={ask.isPending} onClick={() => ask.mutate("bank")}>Ask for the bank file</button>
        <button disabled={ask.isPending} onClick={() => ask.mutate("wallet")}>Ask for the wallet file</button>
      </div>
      {ask.isSuccess && <p role="status">Sent for approval: {ask.data.people} people, {money(ask.data.total)} BDT.
        {ask.data.exceptions.length > 0 && ` Not in this file (no usable details, or paid another way): ${ask.data.exceptions.join(", ")}.`}</p>}
      {(ask.error ?? get.error ?? list.error) && <p className="error">{errorText(ask.error ?? get.error ?? list.error)}</p>}
      {list.data && list.data.length > 0 && (
        <div className="table-wrap"><table className="grid"><thead><tr><th>File</th><th>Status</th><th className="num">People</th><th className="num">Total (BDT)</th><th>Asked by</th><th>SHA-256</th><th></th></tr></thead>
          <tbody>{list.data.map((f) => (
            <tr key={f.id}><td>{humanize(f.kind)}</td><td><Status value={f.status} /></td><td className="num">{f.people}</td><td className="num">{money(f.total)}</td><td>{f.requested_by}</td>
              <td className="muted">{f.sha256 ? `${f.sha256.slice(0, 12)}…` : ""}</td>
              <td>{f.mine && f.status === "approved" && <button className="link" disabled={get.isPending} onClick={() => get.mutate(f.id)}>Download</button>}</td></tr>
          ))}</tbody></table></div>
      )}
    </>
  );
}

/** Journal export and the parallel-run check against the old payroll (nothing is stored). */
export function JournalAndCheck({ year, month }: { year: number; month: number }) {
  const [file, setFile] = useState<File | null>(null);
  const [tolerance, setTolerance] = useState("0");
  const journal = useMutation({ mutationFn: () => api.downloadProtected(api.journalPath(year, month), `payroll-journal-${year}-${pad(month)}.csv`) });
  const check = useMutation({ mutationFn: async () => api.reconcile(year, month, await file!.text(), Number(tolerance) || 0) });
  const r = check.data;
  return (
    <>
      <h4>Accounting and checks</h4>
      <div className="buttons"><button disabled={journal.isPending} onClick={() => journal.mutate()}>Download journal (CSV)</button></div>
      {journal.isError && <p className="error">{errorText(journal.error)}</p>}
      <form className="form" onSubmit={(e) => { e.preventDefault(); check.mutate(); }}>
        <label className="wide">Old payroll's figures for {year}-{pad(month)} (CSV: employee_code and any of gross, tax, net_pay…)
          <input type="file" accept=".csv,text/csv" required onChange={(e) => { check.reset(); setFile(e.target.files?.[0] ?? null); }} /></label>
        <label>Tolerance (BDT)<input type="number" min={0} max={1000} value={tolerance} onChange={(e) => setTolerance(e.target.value)} /></label>
        <div className="buttons"><button disabled={!file || check.isPending}>Compare with this run</button></div>
      </form>
      {check.isError && <p className="error">{errorText(check.error)}</p>}
      {r && (
        <div role="status">
          <p className={r.reconciled ? "" : "error"}>{r.reconciled ? `Reconciled: ${r.compared} people match on ${r.fields.join(", ")}.`
            : `${r.people_with_differences} of ${r.compared} people differ.`}
            {r.only_in_old.length > 0 && ` Only in the old payroll: ${r.only_in_old.join(", ")}.`}
            {r.only_in_run.length > 0 && ` Only in this run: ${r.only_in_run.join(", ")}.`}</p>
          {r.differences.length > 0 && (
            <div className="table-wrap"><table className="grid"><thead><tr><th>Employee</th><th>Field</th><th className="num">Old</th><th className="num">This run</th><th className="num">Difference</th></tr></thead>
              <tbody>{r.differences.map((d) => (
                <tr key={`${d.employee_code}-${d.field}`}><td>{d.employee_code}</td><td>{humanize(d.field)}</td><td className="num">{money(d.old)}</td><td className="num">{money(d.run)}</td><td className="num">{money(d.difference)}</td></tr>
              ))}</tbody></table></div>
          )}
        </div>
      )}
    </>
  );
}
