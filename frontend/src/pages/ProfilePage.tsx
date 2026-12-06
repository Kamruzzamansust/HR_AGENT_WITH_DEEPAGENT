import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { MyRecord } from "../types";
import Drawer from "../components/ui/Drawer";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import { Status } from "../components/ui/StatusBadge";

const CODED = new Set<keyof MyRecord>(["status", "employment_type"]); // stored as codes such as "full_time"
const show = (k: keyof MyRecord, v: string | null) => (!v ? "—" : CODED.has(k) ? humanize(v) : v);
const SHOWN: (keyof MyRecord)[] = ["employee_code", "full_name", "email", "phone", "department", "designation", "manager", "work_location", "join_date", "employment_type", "status"];

export default function ProfilePage() {
  const q = useQuery({ queryKey: ["profile"], queryFn: api.myRecord });
  const [editing, setEditing] = useState(false);
  const [saved, setSaved] = useState(false);
  const d = q.data;
  return (
    <div className="page">
      <PageHeader title="My profile" description="Your record as HR holds it."
        meta={d && <>{d.status && <Status value={d.status} />}{d.employee_code && <span className="ui-num">{d.employee_code}</span>}{d.designation && <span>{d.designation}</span>}</>}
        actions={d && <button onClick={() => { setSaved(false); setEditing(true); }}>Change my phone number</button>} />
      {saved && <p className="ui-callout info" role="status">Phone number saved.</p>}
      {q.isPending ? <Loading /> : q.isError ? <p className="error" role="alert">{errorText(q.error)}</p> : (
        <>
          <section aria-labelledby="record-title">
            <h3 id="record-title">Record</h3>
            <dl className="facts">{SHOWN.map((k) => <div key={k}><dt>{humanize(k)}</dt><dd>{show(k, q.data[k])}</dd></div>)}</dl>
            <p className="ui-help">To change your name, bank details or other records, raise a request in the help desk.</p>
          </section>
          <MyAssets />
          <Drawer open={editing} title="Change my phone number" onClose={() => setEditing(false)}>
            <PhoneForm current={q.data.phone ?? ""} onSaved={() => { setEditing(false); setSaved(true); }} />
          </Drawer>
        </>
      )}
    </div>
  );
}

function MyAssets() {
  const q = useQuery({ queryKey: ["assets", "mine"], queryFn: api.myAssets });
  if (!q.data?.length) return null;
  return (
    <section aria-labelledby="assets-title">
      <h3 id="assets-title">Company assets I hold</h3>
      <div className="table-wrap"><table className="grid">
        <thead><tr><th>Tag</th><th>Category</th><th>Description</th><th>Since</th></tr></thead>
        <tbody>{q.data.map((a) => (
          <tr key={a.id}><td className="ui-num">{a.asset_tag}</td><td>{humanize(a.category)}</td><td>{a.description}</td><td>{a.assigned_on}</td></tr>
        ))}</tbody>
      </table></div>
    </section>
  );
}

function PhoneForm({ current, onSaved }: { current: string; onSaved: () => void }) {
  const qc = useQueryClient();
  const [phone, setPhone] = useState(current);
  const save = useMutation({ mutationFn: api.updatePhone, onSuccess: (r) => { qc.setQueryData(["profile"], r); onSaved(); } });
  return (
    <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); save.mutate(phone); }}>
      <label>Phone<input type="tel" inputMode="tel" maxLength={20} value={phone} onChange={(e) => setPhone(e.target.value)} /></label>
      <div className="buttons"><button className="primary" disabled={save.isPending || phone === current}>Save the phone number</button></div>
      {save.isError && <p className="error" role="alert">{errorText(save.error)}</p>}
    </form>
  );
}
