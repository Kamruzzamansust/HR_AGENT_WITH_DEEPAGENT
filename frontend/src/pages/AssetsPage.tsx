import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { Asset } from "../types";
import Drawer from "../components/ui/Drawer";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import { Status } from "../components/ui/StatusBadge";

const CATEGORIES = ["laptop", "phone", "id_card", "access_card", "licence", "other"];

export default function AssetsPage() {
  const qc = useQueryClient();
  const [status, setStatus] = useState("");
  const list = useQuery({ queryKey: ["assets", status], queryFn: () => api.assets({ status }) });
  const [f, setF] = useState({ asset_tag: "", category: "laptop", description: "", serial_no: "" });
  const [open, setOpen] = useState(false);
  const [done, setDone] = useState("");
  const add = useMutation({
    mutationFn: () => api.registerAsset({ ...f, serial_no: f.serial_no || undefined }),
    onSuccess: () => {
      setDone(`Asset ${f.asset_tag} registered and in stock.`); setOpen(false);
      setF({ ...f, asset_tag: "", description: "", serial_no: "" }); qc.invalidateQueries({ queryKey: ["assets"] });
    },
  });
  const register = () => { add.reset(); setDone(""); setOpen(true); };

  return (
    <div className="page">
      <PageHeader title="Assets" description="Company equipment and cards: who holds what, and what is in stock."
        actions={<button className="primary" onClick={register}>Register an asset</button>} />
      {done && <p className="ui-callout info" role="status">{done}</p>}
      <div className="ui-toolbar">
        <label>Status<select value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">All</option><option value="in_stock">In stock</option><option value="assigned">Assigned</option><option value="retired">Retired</option><option value="lost">Lost</option></select></label>
      </div>
      {list.isPending ? <Loading /> : list.isError ? <p className="error" role="alert">{errorText(list.error)}</p> : list.data.length === 0
        ? <EmptyState title={status ? "No assets with this status" : "No assets yet"} action={<button onClick={register}>Register an asset</button>} /> : (
        <div className="table-wrap"><table className="grid"><thead><tr><th>Tag</th><th>Category</th><th>Description</th><th>Serial number</th><th>Status</th><th>Held by</th><th><span className="sr-only">Actions</span></th></tr></thead>
          <tbody>{list.data.map((a) => <AssetRow key={a.id} asset={a} />)}</tbody></table></div>
      )}
      <Drawer open={open} title="Register an asset" onClose={() => setOpen(false)}>
        <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); add.mutate(); }}>
          <label>Asset tag<input required minLength={2} maxLength={30} pattern="[A-Za-z0-9_\-]+" value={f.asset_tag} onChange={(e) => setF({ ...f, asset_tag: e.target.value })} /></label>
          <label>Category<select value={f.category} onChange={(e) => setF({ ...f, category: e.target.value })}>{CATEGORIES.map((c) => <option key={c} value={c}>{humanize(c)}</option>)}</select></label>
          <label>Description<input required minLength={2} maxLength={120} value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} /></label>
          <label>Serial number (optional)<input maxLength={60} value={f.serial_no} onChange={(e) => setF({ ...f, serial_no: e.target.value })} /></label>
          <div className="buttons"><button className="primary" disabled={add.isPending}>Register asset</button><button type="button" onClick={() => setOpen(false)}>Cancel</button></div>
          {add.isError && <p className="error wide" role="alert">{errorText(add.error)}</p>}
        </form>
      </Drawer>
    </div>
  );
}

function AssetRow({ asset }: { asset: Asset }) {
  const qc = useQueryClient();
  const [to, setTo] = useState("");
  const [back, setBack] = useState({ condition: "good" as "good" | "damaged" | "lost", note: "" });
  const act = useMutation({
    mutationFn: (what: "assign" | "return" | "retire") =>
      what === "assign" ? api.assignAsset(asset.id, to.trim().toUpperCase()) : what === "return" ? api.returnAsset(asset.id, { condition: back.condition, note: back.note.trim() || undefined }) : api.retireAsset(asset.id),
    onSuccess: () => { setTo(""); setBack({ condition: "good", note: "" }); qc.invalidateQueries({ queryKey: ["assets"] }); },
  });
  return (
    <tr>
      <td>{asset.asset_tag}</td><td>{humanize(asset.category)}</td><td>{asset.description}</td><td className="ui-num">{asset.serial_no ?? ""}</td>
      <td><Status value={asset.status} /></td>
      <td>{asset.holder_code ? <><Link to={`/people/${asset.holder_code}`}>{asset.holder_name}</Link> <span className="muted ui-num">since {asset.assigned_on}</span></> : ""}</td>
      <td className="actions">
        {asset.status === "in_stock" && (
          <form className="inline-form" onSubmit={(e) => { e.preventDefault(); act.mutate("assign"); }}>
            <input aria-label={`Employee code to give ${asset.asset_tag} to`} required pattern="[Ee][Mm][Pp]-[0-9]{1,6}" placeholder="EMP-012" value={to} onChange={(e) => setTo(e.target.value)} />
            <button disabled={act.isPending}>Hand out</button>
            <button type="button" disabled={act.isPending} onClick={() => act.mutate("retire")}>Retire</button>
          </form>
        )}
        {asset.status === "assigned" && (
          <form className="inline-form" onSubmit={(e) => { e.preventDefault(); act.mutate("return"); }}>
            <select aria-label={`Condition of ${asset.asset_tag}`} value={back.condition} onChange={(e) => setBack({ ...back, condition: e.target.value as typeof back.condition })}>
              <option value="good">Good</option><option value="damaged">Damaged</option><option value="lost">Lost</option></select>
            <input aria-label={`Note on ${asset.asset_tag}`} placeholder={back.condition === "good" ? "Note (optional)" : "What happened"} required={back.condition !== "good"}
              maxLength={200} value={back.note} onChange={(e) => setBack({ ...back, note: e.target.value })} />
            <button disabled={act.isPending}>{back.condition === "lost" ? "Record as lost" : "Take back"}</button>
          </form>
        )}
        {act.isError && <p className="error" role="alert">{errorText(act.error)}</p>}
      </td>
    </tr>
  );
}
