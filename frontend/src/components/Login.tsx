import { useEffect, useRef, useState } from "react";
import * as api from "../api";
import * as oidc from "../oidc";
import type { Me } from "../types";

/** Company sign-in when the server offers it; the development email sign-in only where the server allows it (never in production). */
export default function Login({ onSignedIn }: { onSignedIn: (m: Me) => void }) {
  const [cfg, setCfg] = useState<api.AuthConfig | null>(null);
  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.authConfig().then(setCfg).catch(() => setError("Could not reach the server. Is the API running?"));
  }, []);

  const handled = useRef(false); // the callback is single-use; React's development mode runs effects twice
  useEffect(() => { // back from the IdP
    if (window.location.pathname !== oidc.CALLBACK_PATH || handled.current) return;
    handled.current = true;
    const r = oidc.readCallback();
    if ("error" in r) { setError(r.error); return; }
    setBusy(true);
    api.oidcSignIn(r.code, r.verifier, r.nonce).then(api.me).then(onSignedIn)
      .catch((e) => setError(e instanceof api.ApiError && e.status === 403 ? e.message : "Sign-in failed. Try again."))
      .finally(() => setBusy(false));
  }, [onSignedIn]);

  const dev = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true); setError("");
    try {
      await api.devLogin(email.trim());
      onSignedIn(await api.me());
    } catch (err) {
      const s = err instanceof api.ApiError ? err.status : 0;
      setError(s === 404 ? "Development sign-in is switched off on this server." : s === 401 || s === 403 ? "No active employee has this email in the HR database."
        : "Could not reach the server. Is the API running on port 8000?");
    } finally { setBusy(false); }
  };

  return (
    <main className="login">
      <div>
        <h1>HR Assistant</h1>
        {cfg?.oidc && <button className="primary" disabled={busy} onClick={() => {
          setBusy(true); setError("");
          oidc.start(cfg.oidc!).catch(() => { setBusy(false); setError("This browser cannot start the company sign-in (it needs a secure https page and session storage)."); });
        }}>{busy ? "Signing in…" : "Sign in with your company account"}</button>}
        {cfg?.dev_login && (
          <form onSubmit={dev}>
            <p className="muted">Development sign-in (switched off in production).</p>
            <label>Work email
              <input type="email" required autoFocus={!cfg.oidc} autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} />
            </label>
            <button disabled={busy || !email}>{busy ? "Signing in…" : "Sign in"}</button>
          </form>
        )}
        {cfg && !cfg.oidc && !cfg.dev_login && <p className="error">No sign-in method is configured on this server.</p>}
        {error && <p role="alert" className="error">{error}</p>}
      </div>
    </main>
  );
}
