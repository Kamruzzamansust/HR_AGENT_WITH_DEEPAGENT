import { useState } from "react";
import * as api from "../api";
import type { Me } from "../types";

export default function Login({ onSignedIn }: { onSignedIn: (m: Me) => void }) {
  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true); setError("");
    try {
      await api.devLogin(email.trim());
      onSignedIn(await api.me());
    } catch (err) {
      const s = err instanceof api.ApiError ? err.status : 0;
      setError(s === 404 ? "Development sign-in is switched off on this server. Sign in with your company account."
        : s === 401 || s === 403 ? "No active employee has this email in the HR database."
        : "Could not reach the server. Is the API running on port 8000?");
    } finally { setBusy(false); }
  };

  return (
    <main className="login">
      <form onSubmit={submit}>
        <h1>HR Assistant</h1>
        <p className="muted">Development sign-in. In production you sign in with your company account.</p>
        <label>Work email
          <input type="email" required autoFocus autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} />
        </label>
        {error && <p role="alert" className="error">{error}</p>}
        <button className="primary" disabled={busy || !email}>{busy ? "Signing in…" : "Sign in"}</button>
      </form>
    </main>
  );
}
