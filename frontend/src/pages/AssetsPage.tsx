import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { Asset } from "../types";

const CATEGORIES = ["laptop", "phone", "id_card", "access_card", "other"];

export default function AssetsPage() {
  const qc = useQueryClient();
  const [status, setStatus] = useState("");
  const list = useQuery({ queryKey: ["assets", status], queryFn: () => api.assets({ status }) });
  const [f, setF] = useState({ asset_tag: "", category: "laptop", description: "", serial_no: "" });
  const add = useMutation({
    mutationFn: () => api.registerAsset({ ...f, serial_no: f.serial_no || undefined }),
    onSuccess: () => { setF({ ...f, asset_tag: "", description: "", serial_no: "" }); qc.invalidateQueries({ queryKey: ["assets"] }); },
  });

  return (
    <div className="page">
      <h2>Assets</h2>
      <form className="form" onSubmit={(e) => { e.preventDefault(); add.mutate(); }}>
        <label>Asset tag<input required minLength={2} maxLength={30} pattern="[A-Za-z0-9_\-]+" value={f.asset_tag} onChange={(e) => setF({ ...f, asset_tag: e.target.value })} /></label>
        <label>Category<select value={f.category} onChange={(e) => setF({ ...f, category: e.target.value })}>{CATEGORIES.map((c) => <option key={c} value={c}>{humanize(c)}</option>)}</select></label>
        <label>Description<input required minLength={2} maxLength={120} value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} /></label>
        <label>Serial number<input maxLength={60} value={f.serial_no} onChange={(e) => setF({ ...f, serial_no: e.target.value })} /></label>
        <div className="buttons"><button className="primary" disabled={add.isPending}>Register asset</button></div>
        {add.isError && <p className="error wide">{errorText(add.error)}</p>}
      </form>
      <label className="inline">Show<select value={status} onChange={(e) => setStatus(e.target.value)}>
        <option value="">All</option><option value="in_stock">In stock</option><option value="assigned">Assigned</option><option value="retired">Retired</option></select></label>
      {list.isPending ? <p className="muted">Loading…</p> : list.isError ? <p className="error">{errorText(list.error)}</p> : list.data.length === 0 ? <p className="muted">No assets.</p> : (
        <table className="grid"><thead><tr><th>Tag</th><th>Category</th><th>Description</th><th>Status</th><th>Held by</th><th></th></tr></thead>
          <tbody>{list.data.map((a) => <AssetRow key={a.id} asset={a} />)}</tbody></table>
      )}
    </div>
  );
}

function AssetRow({ asset }: { asset: Asset }) {
  const qc = useQueryClient();
  const [to, setTo] = useState("");
  const act = useMutation({
    mutationFn: (what: "assign" | "return" | "retire") =>
      what === "assign" ? api.assignAsset(asset.id, to.trim().toUpperCase()) : what === "return" ? api.returnAsset(asset.id) : api.retireAsset(asset.id),
    onSuccess: () => { setTo(""); qc.invalidateQueries({ queryKey: ["assets"] }); },
  });
  return (
    <tr>
      <td>{asset.asset_tag}</td><td>{humanize(asset.category)}</td><td>{asset.description}{asset.serial_no && <span className="muted"> · {asset.serial_no}</span>}</td>
      <td>{humanize(asset.status)}</td>
      <td>{asset.holder_code ? <><Link to={`/people/${asset.holder_code}`}>{asset.holder_name}</Link> <span className="muted">since {asset.assigned_on}</span></> : ""}</td>
      <td>
        {asset.status === "in_stock" && (
          <form className="inline-form" onSubmit={(e) => { e.preventDefault(); act.mutate("assign"); }}>
            <input aria-label={`Employee code to give ${asset.asset_tag} to`} required pattern="[Ee][Mm][Pp]-[0-9]{1,6}" placeholder="EMP-012" value={to} onChange={(e) => setTo(e.target.value)} />
            <button disabled={act.isPending}>Hand out</button>
            <button type="button" disabled={act.isPending} onClick={() => act.mutate("retire")}>Retire</button>
          </form>
        )}
        {asset.status === "assigned" && <button disabled={act.isPending} onClick={() => act.mutate("return")}>Take back</button>}
        {act.isError && <p className="error">{errorText(act.error)}</p>}
      </td>
    </tr>
  );
}
