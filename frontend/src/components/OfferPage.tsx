import { useEffect, useState } from "react";
import * as api from "../api";
import type { OfferInfo } from "../types";
import Loading from "./ui/Loading";

const friendly = (e: unknown) =>
  e instanceof api.ApiError && [404, 409].includes(e.status) ? e.message
  : e instanceof api.ApiError && e.status === 429 ? "Too many attempts. Please try again in a minute."
  : "Something went wrong. Please try again, or reply to the offer email.";

/** The candidate's offer link: read the letter, then accept or decline (final). Public; the personal code is the only credential. */
export default function OfferPage({ code }: { code: string }) {
  const [info, setInfo] = useState<OfferInfo | null>(null);
  const [error, setError] = useState("");
  const [sure, setSure] = useState(false);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    window.history.replaceState(null, "", "/offer"); // the code stays in memory only, not in the address bar or history
    api.offerInfo(code).then(setInfo).catch((e) => setError(friendly(e)));
  }, [code]);
  const answer = async (accept: boolean) => {
    if (!accept && !window.confirm("Decline this offer? This cannot be undone.")) return;
    setBusy(true); setError("");
    try {
      const r = await api.offerRespond(code, accept);
      setInfo((i) => i && { ...i, state: r.state as OfferInfo["state"] });
    } catch (e) { setError(friendly(e)); }
    setBusy(false);
  };
  return (
    <main className="interview">
      <h1>Your offer{info ? `: ${info.vacancy_title}` : ""}</h1>
      {error && <p role="alert" className="error">{error}</p>}
      {!info && !error && <Loading />}
      {info?.state === "accepted" && <p role="status">You have accepted this offer. Thank you: our HR team will contact you about your first day and the documents to bring.</p>}
      {info?.state === "declined" && <p role="status">You have declined this offer. Thank you for letting us know.</p>}
      {info?.state === "expired" && <p>The answer period for this offer ended on {info.respond_by}. Please reply to the offer email if you are still interested.</p>}
      {info?.state === "closed" && <p>This offer is no longer open. Please reply to the offer email if you have questions.</p>}
      {info?.letter && <pre className="letter">{info.letter}</pre>}
      {info?.state === "open" && (
        <section aria-label="Your answer">
          <p>Please answer by {info.respond_by}. Your answer is final.</p>
          <label className="check"><input type="checkbox" checked={sure} onChange={(e) => setSure(e.target.checked)} /> I have read the offer and its conditions.</label>
          <div className="buttons">
            <button className="primary" disabled={!sure || busy} onClick={() => void answer(true)}>Accept the offer</button>
            <button disabled={busy} onClick={() => void answer(false)}>Decline</button>
          </div>
        </section>
      )}
    </main>
  );
}
