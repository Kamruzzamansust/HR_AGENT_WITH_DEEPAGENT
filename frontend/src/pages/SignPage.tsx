import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, kindLabel, when } from "../format";
import type { SignatureOut } from "../types";

/** The short form of a file's SHA-256 fingerprint shown to people: its first 12 characters. */
export const fingerprint = (sha256: string) => sha256.slice(0, 12);

/** Waiting ones first, then signed ones; otherwise the server's order. */
export const pendingFirst = (rows: SignatureOut[]) => [...rows].sort((a, b) => Number(a.status !== "pending") - Number(b.status !== "pending"));

/** Letters and policies sent to the person for an e-signature: read the file, get a one-time code, type your name and the code. */
export default function SignPage() {
  const q = useQuery({ queryKey: ["signatures"], queryFn: api.mySignatures });
  const open = useMutation({ mutationFn: (id: number) => api.downloadProtected(api.signaturePath(id), `sign-${id}`) });
  return (
    <div className="page">
      <h2>Sign</h2>
      <p className="muted">Letters and policies sent to you for your e-signature. Read each one before you sign it.</p>
      {open.isError && <p className="error">{errorText(open.error)}</p>}
      {q.isPending ? <p className="muted">Loading…</p> : q.isError ? <p className="error">{errorText(q.error)}</p> : q.data.length === 0 ? <p className="muted">Nothing to sign.</p> : (
        <ul className="stack">{pendingFirst(q.data).map((r) => (
          <li key={r.id} className="card">
            <strong>{r.title}</strong>
            <span className="muted">{kindLabel(r.kind)} · sent {r.created_at.slice(0, 10)} · fingerprint <code>{fingerprint(r.document_sha256)}</code></span>
            {r.status === "signed" && <span>Signed as {r.signed_name} on {when(r.signed_at)}</span>}
            <div className="buttons"><button disabled={open.isPending} onClick={() => open.mutate(r.id)}>{r.status === "pending" ? "Read it first" : "Open"}</button></div>
            {r.status === "pending" && <SignForm r={r} />}
          </li>
        ))}</ul>
      )}
    </div>
  );
}

function SignForm({ r }: { r: SignatureOut }) {
  const qc = useQueryClient();
  const [name, setName] = useState("");
  const [code, setCode] = useState("");
  const send = useMutation({ mutationFn: () => api.sendSignCode(r.id) });
  const sign = useMutation({
    mutationFn: () => api.sign(r.id, name.trim(), code.trim()),
    onSuccess: () => ["signatures", "letters", "library", "dashboard"].forEach((k) => qc.invalidateQueries({ queryKey: [k] })),
  });
  return (
    <>
      <div className="buttons"><button disabled={send.isPending} onClick={() => { sign.reset(); send.mutate(); }}>{send.isSuccess ? "Send a new code" : "Send me a code"}</button></div>
      {send.isSuccess && <p role="status">Code sent. Look in your notifications for "Your signing code". It works for {send.data.expires_in_minutes} minutes.</p>}
      {send.isError && <p className="error">{errorText(send.error)}</p>}
      <form className="inline-form" onSubmit={(e) => { e.preventDefault(); sign.mutate(); }}>
        <label>Your full name<input required minLength={2} maxLength={100} autoComplete="name" value={name} onChange={(e) => setName(e.target.value)} /></label>
        <label>6-digit code<input required inputMode="numeric" pattern="\d{6}" maxLength={6} autoComplete="one-time-code" value={code} onChange={(e) => setCode(e.target.value)} /></label>
        <button className="primary" disabled={sign.isPending}>Sign</button>
      </form>
      <p className="muted">Signing records your typed name, the time and a fingerprint (SHA-256) of this exact file. It confirms receipt or acceptance as the document says.</p>
      {sign.isError && <p className="error">{errorText(sign.error)}</p>}
    </>
  );
}
