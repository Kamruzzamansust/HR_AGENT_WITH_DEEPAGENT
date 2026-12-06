import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, kindLabel, when } from "../format";
import type { SignatureOut } from "../types";
import Drawer from "../components/ui/Drawer";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import { Status } from "../components/ui/StatusBadge";

/** The short form of a file's SHA-256 fingerprint shown to people: its first 12 characters. */
export const fingerprint = (sha256: string) => sha256.slice(0, 12);

/** Waiting ones first, then signed ones; otherwise the server's order. */
export const pendingFirst = (rows: SignatureOut[]) => [...rows].sort((a, b) => Number(a.status !== "pending") - Number(b.status !== "pending"));

/** Letters and policies sent to the person for an e-signature: read the file, get a one-time code, type your name and the code. */
export default function SignPage() {
  const q = useQuery({ queryKey: ["signatures"], queryFn: api.mySignatures });
  const open = useMutation({ mutationFn: (id: number) => api.downloadProtected(api.signaturePath(id), `sign-${id}`) });
  const [signing, setSigning] = useState<SignatureOut | null>(null);
  const [signed, setSigned] = useState("");
  return (
    <div className="page">
      <PageHeader title="Sign" description={<>Letters and policies sent to you for your e-signature. Read each one before you sign it.</>} />
      {signed && <p className="ui-callout info" role="status">{signed}</p>}
      {open.isError && <p className="error" role="alert">{errorText(open.error)}</p>}
      {q.isPending ? <Loading /> : q.isError ? <p className="error" role="alert">{errorText(q.error)}</p> : q.data.length === 0 ? <EmptyState title="Nothing to sign">Letters and policies sent to you for signing appear here.</EmptyState> : (
        <div className="table-wrap"><table className="grid">
          <thead><tr><th>Document</th><th>Kind</th><th>Sent</th><th>Fingerprint</th><th>Status</th><th>Signed</th><th><span className="sr-only">Actions</span></th></tr></thead>
          <tbody>{pendingFirst(q.data).map((r) => (
            <tr key={r.id}>
              <td>{r.title}</td><td>{kindLabel(r.kind)}</td><td className="ui-num">{r.created_at.slice(0, 10)}</td>
              <td><code>{fingerprint(r.document_sha256)}</code></td><td><Status value={r.status} /></td>
              <td>{r.status === "signed" ? <>{r.signed_name} <span className="muted ui-num">{when(r.signed_at)}</span></> : ""}</td>
              <td className="actions"><span className="row-actions">
                <button disabled={open.isPending} onClick={() => open.mutate(r.id)} aria-label={`${r.status === "pending" ? "Read" : "Open"} ${r.title}`}>{r.status === "pending" ? "Read it first" : "Open"}</button>
                {r.status === "pending" && <button className="primary" onClick={() => { setSigned(""); setSigning(r); }} aria-label={`Sign ${r.title}`}>Sign</button>}
              </span></td>
            </tr>
          ))}</tbody>
        </table></div>
      )}
      <Drawer open={!!signing} title={signing ? `Sign ${signing.title}` : ""} onClose={() => setSigning(null)}>
        {signing && <SignForm r={signing} onSigned={() => { setSigning(null); setSigned(`Signed "${signing.title}".`); }} />}
      </Drawer>
    </div>
  );
}

function SignForm({ r, onSigned }: { r: SignatureOut; onSigned: () => void }) {
  const qc = useQueryClient();
  const [name, setName] = useState("");
  const [code, setCode] = useState("");
  const read = useMutation({ mutationFn: () => api.downloadProtected(api.signaturePath(r.id), `sign-${r.id}`) });
  const send = useMutation({ mutationFn: () => api.sendSignCode(r.id) });
  const sign = useMutation({
    mutationFn: () => api.sign(r.id, name.trim(), code.trim()),
    onSuccess: () => { ["signatures", "letters", "library", "dashboard"].forEach((k) => qc.invalidateQueries({ queryKey: [k] })); onSigned(); },
  });
  return (
    <div className="form drawer-form">
      <p className="ui-help">{kindLabel(r.kind)}, sent <span className="ui-num">{r.created_at.slice(0, 10)}</span>, fingerprint <code>{fingerprint(r.document_sha256)}</code>.</p>
      <div className="buttons">
        <button disabled={read.isPending} onClick={() => read.mutate()}>Read it first</button>
        <button disabled={send.isPending} onClick={() => { sign.reset(); send.mutate(); }}>{send.isSuccess ? "Send a new code" : "Send me a code"}</button>
      </div>
      {read.isError && <p className="error" role="alert">{errorText(read.error)}</p>}
      {send.isSuccess && <p className="ui-callout info" role="status">Code sent. Look in your notifications for "Your signing code". It works for {send.data.expires_in_minutes} minutes.</p>}
      {send.isError && <p className="error" role="alert">{errorText(send.error)}</p>}
      <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); sign.mutate(); }}>
        <label>Your full name<input required minLength={2} maxLength={100} autoComplete="name" value={name} onChange={(e) => setName(e.target.value)} /></label>
        <label>6-digit code<input required inputMode="numeric" pattern="\d{6}" maxLength={6} autoComplete="one-time-code" value={code} onChange={(e) => setCode(e.target.value)} /></label>
        <p className="ui-help">Signing records your typed name, the time and a fingerprint (SHA-256) of this exact file. It confirms receipt or acceptance as the document says.</p>
        <div className="buttons"><button className="primary" disabled={sign.isPending}>Sign the document</button></div>
        {sign.isError && <p className="error" role="alert">{errorText(sign.error)}</p>}
      </form>
    </div>
  );
}
