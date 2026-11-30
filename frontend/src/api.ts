import { parseSSE } from "./sse";
import type { Me, Notice, StreamEvent, ThreadItem, ThreadState, VoiceToken } from "./types";

/**
 * The access token lives in sessionStorage: it is gone when the tab closes, and never in localStorage.
 * Any script on the page can read it, so the page loads no third-party scripts and renders no raw HTML.
 * Production sign-in is the company OIDC provider; the dev login below only works when the server sets ALLOW_DEV_LOGIN.
 */
const KEY = "hr_agent_token";
export const getToken = (): string | null => { try { return sessionStorage.getItem(KEY); } catch { return null; } };
const setToken = (t: string | null) => { try { t ? sessionStorage.setItem(KEY, t) : sessionStorage.removeItem(KEY); } catch { /* storage blocked: the session lasts until reload */ } };
export const signOut = () => setToken(null);

export class ApiError extends Error {
  constructor(public status: number, message: string, public retryAfter?: number) { super(message); }
}

const BASE = import.meta.env.VITE_API_BASE ?? "";

async function request(path: string, init: RequestInit = {}): Promise<Response> {
  const token = getToken();
  const res = await fetch(BASE + path, {
    ...init,
    headers: { ...(init.body ? { "Content-Type": "application/json" } : {}), ...(token ? { Authorization: `Bearer ${token}` } : {}), ...init.headers },
  });
  if (res.ok) return res;
  if (res.status === 401) { setToken(null); window.dispatchEvent(new Event("hr:unauthorized")); }
  const retry = Number(res.headers.get("Retry-After")) || undefined;
  let detail = res.statusText;
  try { const b = await res.json(); detail = typeof b.detail === "string" ? b.detail : b.message ?? detail; } catch { /* no JSON body */ }
  throw new ApiError(res.status, detail, retry);
}

const json = async <T>(path: string, init?: RequestInit): Promise<T> => (await request(path, init)).json();

export async function devLogin(email: string): Promise<void> {
  const out = await json<{ access_token: string }>("/api/v1/auth/dev-token", { method: "POST", body: JSON.stringify({ email }) });
  setToken(out.access_token);
}
export const me = () => json<Me>("/api/v1/me");
export const listThreads = () => json<ThreadItem[]>("/api/v1/threads");
export const createThread = () => json<{ thread_id: string }>("/api/v1/threads", { method: "POST" });
export const threadState = (id: string) => json<ThreadState>(`/api/v1/threads/${encodeURIComponent(id)}`);
export const voiceToken = () => json<VoiceToken>("/api/v1/voice/token", { method: "POST" });
export const notices = () => json<Notice[]>("/api/v1/notifications");
export const markAllRead = () => json<{ marked: number }>("/api/v1/notifications/read", { method: "POST", body: JSON.stringify({}) });

/** POST and read the server-sent events as they arrive (EventSource cannot send a body or a token header). */
export async function stream(path: string, body: unknown, onEvent: (e: StreamEvent) => void, signal?: AbortSignal): Promise<void> {
  const res = await request(path, { method: "POST", body: JSON.stringify(body), signal });
  if (!res.body) throw new ApiError(res.status, "No response stream");
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    const { events, rest } = parseSSE(buffer + decoder.decode(value, { stream: true }));
    buffer = rest;
    events.forEach(onEvent);
  }
}
export const sendMessage = (id: string, text: string, on: (e: StreamEvent) => void, signal?: AbortSignal) => stream(`/api/v1/threads/${encodeURIComponent(id)}/messages`, { text }, on, signal);
export const resume = (id: string, decisions: object[], on: (e: StreamEvent) => void, signal?: AbortSignal) => stream(`/api/v1/threads/${encodeURIComponent(id)}/resume`, { decisions }, on, signal);

/** Report files need the signed-in session, so a plain link cannot open them: fetch with the token and open the blob. */
export async function openProtected(path: string): Promise<void> {
  const res = await request(path);
  const url = URL.createObjectURL(await res.blob());
  window.open(url, "_blank", "noopener");
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}
