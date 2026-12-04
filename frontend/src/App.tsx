import { useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useState } from "react";
import { BrowserRouter } from "react-router-dom";
import * as api from "./api";
import Login from "./components/Login";
import { CALLBACK_PATH } from "./oidc";
import AppShell from "./layout/AppShell";
import type { Me } from "./types";

/** Sign-in gate. Once the person is known, the HRIS shell takes over. */
// Back from the company sign-in: a new sign-in replaces whatever session this tab had, so the one-time code is never left unused in the URL.
if (window.location.pathname === CALLBACK_PATH) api.signOut();

export default function App() {
  const [user, setUser] = useState<Me | null>(null);
  const [checking, setChecking] = useState(!!api.getToken());
  const [offline, setOffline] = useState(false); // the token may still be valid: the server or network failed
  const queries = useQueryClient();

  const logout = useCallback(() => { api.signOut(); queries.clear(); setUser(null); }, [queries]); // cached data belongs to the person who signed out
  const load = useCallback(() => {
    setChecking(true); setOffline(false);
    // a 401 signs out through "hr:unauthorized"; anything else keeps the token and offers a retry
    api.me().then(setUser).catch((e) => setOffline(!(e instanceof api.ApiError && e.status === 401))).finally(() => setChecking(false));
  }, []);
  useEffect(() => { if (api.getToken()) load(); }, [load]);
  useEffect(() => { window.addEventListener("hr:unauthorized", logout); return () => window.removeEventListener("hr:unauthorized", logout); }, [logout]);

  if (checking) return <p className="center">Loading…</p>;
  if (offline && api.getToken()) return <p className="center">The HR system cannot be reached right now. <button onClick={load}>Try again</button></p>;
  if (!user) return <Login onSignedIn={setUser} />;
  return <BrowserRouter><AppShell user={user} onSignOut={logout} /></BrowserRouter>;
}
