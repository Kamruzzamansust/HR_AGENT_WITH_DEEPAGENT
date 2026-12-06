import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import * as api from "../api";
import { errorText, humanize } from "../format";
import Drawer from "../components/ui/Drawer";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import StatusBadge from "../components/ui/StatusBadge";

type Method = "bank" | "bkash" | "nagad" | "rocket";
const BLANK = { method: "bank" as Method, routing: "", account: "", wallet: "", reason: "" };

/** How the person's salary is paid. Numbers show to the last four only. A change is a request the HR manager approves; nobody changes their own. */
export default function PaymentDetailsSection({ code, self }: { code: string; self: boolean }) {
  const d = useQuery({ queryKey: ["payment-details", code], queryFn: () => api.paymentDetails(code) });
  const [open, setOpen] = useState(false);
  const [sent, setSent] = useState(false);
  const title = useId();
  const v = d.data;
  const canChange = !self && v && !v.pending_approval_id;
  return (
    <section aria-labelledby={title}>
      <div className="row-head">
        <h3 id={title} className="title-row">Salary payment {v?.pending_approval_id && <StatusBadge tone="warn">Change waiting for approval</StatusBadge>}</h3>
        {canChange && <button onClick={() => { setSent(false); setOpen(true); }}>Change payment details</button>}
      </div>
      {sent && <p className="ui-callout info" role="status">Sent to the HR manager for approval.</p>}
      {d.isPending ? <Loading lines={2} /> : d.isError ? <p className="error" role="alert">{errorText(d.error)}</p> : v && (
        v.method ? (
          <dl className="facts ui-num">
            <div><dt>Paid by</dt><dd>{humanize(v.method)}</dd></div>
            {v.method === "bank" ? <>
              <div><dt>Routing number</dt><dd>{v.routing_number ?? "—"}</dd></div>
              <div><dt>Account number</dt><dd>{v.account_number ?? "—"}</dd></div>
            </> : <div><dt>Wallet number</dt><dd>{v.wallet_number ?? "—"}</dd></div>}
          </dl>
        ) : <EmptyState title="No payment details on record">This person is left out of the payment files until details are added.</EmptyState>
      )}
      {canChange && (
        <Drawer open={open} title="Change payment details" onClose={() => setOpen(false)}>
          <ChangeForm code={code} onSent={() => { setOpen(false); setSent(true); }} />
        </Drawer>
      )}
    </section>
  );
}

function ChangeForm({ code, onSent }: { code: string; onSent: () => void }) {
  const qc = useQueryClient();
  const [f, setF] = useState(BLANK);
  const send = useMutation({
    mutationFn: () => api.changePaymentDetails(code, f.method === "bank"
      ? { method: "bank", routing_number: f.routing.trim(), account_number: f.account.replace(/\s/g, "") || undefined, reason: f.reason.trim() }
      : { method: f.method, wallet_number: f.wallet.trim(), reason: f.reason.trim() }),
    onSuccess: () => { setF(BLANK); ["payment-details", "approvals"].forEach((k) => qc.invalidateQueries({ queryKey: [k] })); onSent(); },
  });
  return (
    <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); send.mutate(); }}>
      <p className="ui-help">Confirm the change with the person directly (not by email alone) before sending. They are told when it is approved.</p>
      <label>Paid by<select value={f.method} onChange={(e) => setF({ ...f, method: e.target.value as Method })}>
        <option value="bank">Bank transfer (BEFTN)</option><option value="bkash">bKash</option><option value="nagad">Nagad</option><option value="rocket">Rocket</option></select></label>
      {f.method === "bank" ? <>
        <label>Branch routing number<input required inputMode="numeric" pattern="\d{9}" maxLength={9} value={f.routing} onChange={(e) => setF({ ...f, routing: e.target.value })} /></label>
        <label>New account number (leave empty to keep)<input autoComplete="off" pattern="[0-9A-Za-z\- ]{6,34}" maxLength={34} value={f.account} onChange={(e) => setF({ ...f, account: e.target.value })} /></label>
      </> : <label>Wallet number<input required autoComplete="off" inputMode="numeric" pattern="01[3-9]\d{8}" maxLength={11} value={f.wallet} onChange={(e) => setF({ ...f, wallet: e.target.value })} /></label>}
      <label>Reason<input required minLength={5} maxLength={200} value={f.reason} onChange={(e) => setF({ ...f, reason: e.target.value })} /></label>
      <div className="buttons"><button className="primary" disabled={send.isPending}>Send for approval</button></div>
      {send.isError && <p className="error" role="alert">{errorText(send.error)}</p>}
    </form>
  );
}
