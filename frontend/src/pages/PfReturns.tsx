import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText } from "../format";

/** The provident fund's yearly return. Where the company invests the fund is its own business; here HR or payroll enters the year's
 *  rate once the income year (July to June) is over, and every member's balance is credited with it. Once per year. */
export default function PfReturns() {
  const qc = useQueryClient();
  const list = useQuery({ queryKey: ["payroll", "pf-returns"], queryFn: api.pfReturns });
  const [f, setF] = useState({ year: "", rate: "" });
  const go = useMutation({
    mutationFn: () => api.creditPfReturn(f.year.trim(), Number(f.rate)),
    onSuccess: () => { setF({ year: "", rate: "" }); qc.invalidateQueries({ queryKey: ["payroll", "pf-returns"] }); },
  });
  return (
    <section>
      <h3>Provident fund returns</h3>
      {list.isError ? <p className="error">{errorText(list.error)}</p> : list.data?.length ? (
        <table className="grid"><thead><tr><th>Income year</th><th>Return</th><th>Members</th><th>Credited (BDT)</th><th>By</th></tr></thead>
          <tbody>{list.data.map((r) => <tr key={r.fund_year}><td>{r.fund_year}</td><td>{r.rate}%</td><td>{r.members}</td><td>{r.total.toLocaleString("en-BD")}</td>
            <td className="muted">{r.credited_by} {r.credited_at?.slice(0, 10)}</td></tr>)}</tbody></table>
      ) : <p className="muted">No return credited yet.</p>}
      <form className="form" onSubmit={(e) => { e.preventDefault(); if (window.confirm(`Credit ${f.rate}% for ${f.year} to every member? This is done once and cannot be changed here.`)) go.mutate(); }}>
        <label>Income year<input required pattern="\d{4}-\d{2}" placeholder="2025-26" value={f.year} onChange={(e) => setF({ ...f, year: e.target.value })} /></label>
        <label>Return (% for the year)<input required type="number" min={0.01} max={30} step={0.01} value={f.rate} onChange={(e) => setF({ ...f, rate: e.target.value })} /></label>
        <div className="buttons"><button className="primary" disabled={go.isPending}>Credit the return</button></div>
        {go.isError && <p className="error wide">{errorText(go.error)}</p>}
        {go.isSuccess && <p className="wide" role="status">Credited {go.data.rate}% to {go.data.members} member(s): {go.data.total.toLocaleString("en-BD")} BDT.</p>}
      </form>
    </section>
  );
}
