import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { MyRecord } from "../types";

const CODED = new Set<keyof MyRecord>(["status", "employment_type"]); // stored as codes such as "full_time"
const show = (k: keyof MyRecord, v: string | null) => (!v ? "—" : CODED.has(k) ? humanize(v) : v);
const SHOWN: (keyof MyRecord)[] = ["employee_code", "full_name", "email", "department", "designation", "manager", "work_location", "join_date", "employment_type", "status"];

export default function ProfilePage() {
  const q = useQuery({ queryKey: ["profile"], queryFn: api.myRecord });
  return (
    <div className="page">
      <h2>My profile</h2>
      {q.isPending ? <p className="muted">Loading…</p> : q.isError ? <p className="error">{errorText(q.error)}</p> : (
        <>
          <dl className="facts">{SHOWN.map((k) => <div key={k}><dt>{humanize(k)}</dt><dd>{show(k, q.data[k])}</dd></div>)}</dl>
          <PhoneForm key={q.data.phone ?? ""} current={q.data.phone ?? ""} />
          <MyAssets />
          <p className="muted">To change your name, bank details or other records, raise a request in the help desk.</p>
        </>
      )}
    </div>
  );
}

function MyAssets() {
  const q = useQuery({ queryKey: ["assets", "mine"], queryFn: api.myAssets });
  if (!q.data?.length) return null;
  return (
    <section>
      <h3>Company assets I hold</h3>
      <ul>{q.data.map((a) => <li key={a.id}>{a.asset_tag} · {humanize(a.category)} · {a.description} <span className="muted">since {a.assigned_on}</span></li>)}</ul>
    </section>
  );
}

function PhoneForm({ current }: { current: string }) {
  const qc = useQueryClient();
  const [phone, setPhone] = useState(current);
  const save = useMutation({ mutationFn: api.updatePhone, onSuccess: (r) => qc.setQueryData(["profile"], r) });
  return (
    <form className="form" onSubmit={(e) => { e.preventDefault(); save.mutate(phone); }}>
      <label>Phone<input type="tel" inputMode="tel" maxLength={20} value={phone} onChange={(e) => setPhone(e.target.value)} /></label>
      <div className="buttons"><button className="primary" disabled={save.isPending || phone === current}>Save</button></div>
      {save.isError && <p className="error wide">{errorText(save.error)}</p>}
      {save.isSuccess && <p className="wide" role="status">Saved.</p>}
    </form>
  );
}
