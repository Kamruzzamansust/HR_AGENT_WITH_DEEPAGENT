/** Company sign-in: OpenID Connect authorization code flow with PKCE, written against the browser's own crypto (no third-party script).

start(): make a one-time verifier, state and nonce, keep them in sessionStorage, and go to the IdP.
finish(): on /auth/callback, check the state, and send the code, verifier and nonce to the API, which exchanges them with the IdP and
verifies the ID token. The browser never sees a client secret.
*/
import type { AuthConfig } from "./api";

const KEY = "hr.oidc";
export const CALLBACK_PATH = "/auth/callback";

function random(bytes = 32): string {
  return b64url(crypto.getRandomValues(new Uint8Array(bytes)));
}

function b64url(data: Uint8Array): string {
  return btoa(String.fromCharCode(...data)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

async function challenge(verifier: string): Promise<string> {
  return b64url(new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(verifier))));
}

export async function start(cfg: NonNullable<AuthConfig["oidc"]>): Promise<void> {
  const pending = { verifier: random(48), state: random(), nonce: random() };
  sessionStorage.setItem(KEY, JSON.stringify(pending));
  const q = new URLSearchParams({
    response_type: "code", client_id: cfg.client_id, redirect_uri: cfg.redirect_uri, scope: cfg.scope,
    state: pending.state, nonce: pending.nonce, code_challenge: await challenge(pending.verifier), code_challenge_method: "S256",
  });
  window.location.assign(`${cfg.authorization_endpoint}?${q}`);
}

/** The code, verifier and nonce for the API, or an error message. Clears the one-time values and the code from the address bar. */
export function readCallback(): { code: string; verifier: string; nonce: string } | { error: string } {
  const params = new URLSearchParams(window.location.search);
  let pending: { verifier: string; state: string; nonce: string } | null = null;
  try { pending = JSON.parse(sessionStorage.getItem(KEY) ?? "null"); } catch { /* unreadable: treated as missing */ }
  sessionStorage.removeItem(KEY);
  window.history.replaceState(null, "", "/"); // the code is single-use; do not leave it in history
  if (params.get("error")) return { error: params.get("error_description") || "The company sign-in was cancelled or refused." };
  const code = params.get("code");
  if (!pending || !code || params.get("state") !== pending.state) return { error: "This sign-in link is not from this browser. Sign in again." };
  return { code, verifier: pending.verifier, nonce: pending.nonce };
}
