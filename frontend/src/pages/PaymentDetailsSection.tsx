import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, humanize } from "../format";

type Method = "bank" | "bkash" | "nagad" | "rocket";
const BLANK = { method: "bank" as Method, routing: "", account: "", wallet: "", reason: "" };

/** How the person's salary is paid. Numbers show to the last four only. A change is a request the HR manager approves; nobody changes their own. */
export default function PaymentDetailsSection({ code, self }: { code: string; self: boolean }) {
  const qc = useQueryClient();
  const d = useQuery({ queryKey: ["payment-details", code], queryFn: () => api.paymentDetails(code) });
  const [f, setF] = useState(BLANK);
  const send = useMutation({
    mutationFn: () => api.changePaymentDetails(code, f.method === "bank"
      ? { method: "bank", routing_number: f.routing.trim(), account_number: f.account.replace(/\s/g, "") || undefined, reason: f.reason.trim() }
      : { method: f.method, wallet_number: f.wallet.trim(), reason: f.reason.trim() }),
    onSuccess: () => { setF(BLANK); ["payment-details", "approvals"].forEach((k) => qc.invalidateQueries({ queryKey: [k] })); },
  });
  const v = d.data;
  return (
    <section>
      <h3>Salary payment</h3>
      {d.isPending ? <p className="muted">Loading…</p> : d.isError ? <p className="error">{errorText(d.error)}</p> : v && (
        <p>{v.method ? <>{humanize(v.method)}{v.method === "bank" ? ` · routing ${v.routing_number ?? "-"} · account ${v.account_number ?? "-"}` : ` · wallet ${v.wallet_number ?? "-"}`}</>
          : <span className="muted">No payment details on record: this person is left out of the payment files.</span>}
          {v.pending_approval_id && <span className="muted"> · a change is waiting for approval</span>}</p>
      )}
      {!self && v && !v.pending_approval_id && (
        <form className="form" onSubmit={(e) => { e.preventDefault(); send.mutate(); }}>
          <label>Paid by<select value={f.method} onChange={(e) => setF({ ...f, method: e.target.value as Method })}>
            <option value="bank">Bank transfer (BEFTN)</option><option value="bkash">bKash</option><option value="nagad">Nagad</option><option value="rocket">Rocket</option></select></label>
          {f.method === "bank" ? <>
            <label>Branch routing number<input required inputMode="numeric" pattern="\d{9}" maxLength={9} value={f.routing} onChange={(e) => setF({ ...f, routing: e.target.value })} /></label>
            <label>New account number (empty = keep)<input autoComplete="off" pattern="[0-9A-Za-z\- ]{6,34}" maxLength={34} value={f.account} onChange={(e) => setF({ ...f, account: e.target.value })} /></label>
          </> : <label>Wallet number<input required autoComplete="off" inputMode="numeric" pattern="01[3-9]\d{8}" maxLength={11} value={f.wallet} onChange={(e) => setF({ ...f, wallet: e.target.value })} /></label>}
          <label className="wide">Reason<input required minLength={5} maxLength={200} value={f.reason} onChange={(e) => setF({ ...f, reason: e.target.value })} /></label>
          <div className="buttons"><button className="primary" disabled={send.isPending}>Send for approval</button></div>
          <p className="muted wide">Confirm the change with the person directly (not by email alone) before sending. They are told when it is approved.</p>
        </form>
      )}
      {send.isError && <p className="error">{errorText(send.error)}</p>}
      {send.isSuccess && <p role="status">Sent to the HR manager for approval.</p>}
    </section>
  );
}
