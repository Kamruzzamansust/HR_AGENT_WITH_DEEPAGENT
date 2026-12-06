import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText } from "../format";
import EmptyState from "../components/ui/EmptyState";

/** The provident fund's yearly return. Where the company invests the fund is its own business; here payroll enters the year's rate once the
 *  income year (July to June) is over and its runs are handed to Finance. An HR manager approves it, then every member's balance is credited. */
export default function PfReturns() {
  const qc = useQueryClient();
  const list = useQuery({ queryKey: ["payroll", "pf-returns"], queryFn: api.pfReturns });
  const [f, setF] = useState({ year: "", rate: "" });
  const go = useMutation({
    mutationFn: () => api.proposePfReturn(f.year.trim(), Number(f.rate)),
    onSuccess: () => { setF({ year: "", rate: "" }); qc.invalidateQueries({ queryKey: ["payroll", "pf-returns"] }); },
  });
  return (
    <section>
      <h3>Provident fund returns</h3>
      {list.isError ? <p className="error">{errorText(list.error)}</p> : list.data?.length ? (
        <div className="table-wrap"><table className="grid"><thead><tr><th>Income year</th><th>Return</th><th className="num">Members</th><th className="num">Credited (BDT)</th><th>Status</th><th>Entered by</th></tr></thead>
          <tbody>{list.data.map((r) => <tr key={r.fund_year}><td>{r.fund_year}</td><td>{r.rate}%</td><td className="num">{r.status === "pending" ? "" : r.members}</td><td className="num">{r.status === "pending" ? "" : r.total.toLocaleString("en-BD")}</td><td>{r.status === "pending" ? "Waiting for the HR manager" : "Credited"}</td>
            <td className="muted">{r.credited_by} {r.credited_at?.slice(0, 10)}</td></tr>)}</tbody></table></div>
      ) : <EmptyState title="No return credited yet." />}
      <form className="form" onSubmit={(e) => { e.preventDefault(); go.mutate(); }}>
        <label>Income year<input required pattern="\d{4}-\d{2}" placeholder="2025-26" value={f.year} onChange={(e) => setF({ ...f, year: e.target.value })} /></label>
        <label>Return (% for the year)<input required type="number" min={0.01} max={30} step={0.01} value={f.rate} onChange={(e) => setF({ ...f, rate: e.target.value })} /></label>
        <div className="buttons"><button className="primary" disabled={go.isPending}>Send for approval</button></div>
        {go.isError && <p className="error wide">{errorText(go.error)}</p>}
        {go.isSuccess && <p className="wide" role="status">Sent to the HR manager: {go.data.rate}% for {go.data.members} member(s), {go.data.total.toLocaleString("en-BD")} BDT. It is credited once approved.</p>}
      </form>
    </section>
  );
}
