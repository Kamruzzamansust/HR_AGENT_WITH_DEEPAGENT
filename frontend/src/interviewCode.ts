/** The personal code in `/interview/<code>`, or null for any other path. */
export const codeFromPath = (path: string): string | null => {
  const m = /^\/interview\/([A-Za-z0-9._-]{10,80})\/?$/.exec(path);
  return m ? m[1] : null;
};

export type PublicPage = { kind: "interview" | "offer" | "careers-confirm"; code: string } | { kind: "careers" };

/** The public (no sign-in) page a path belongs to, or null for the signed-in HR app. Codes are checked by shape only; the server checks them. */
export const publicPage = (path: string): PublicPage | null => {
  const code = codeFromPath(path);
  if (code) return { kind: "interview", code };
  const offer = /^\/offer\/([A-Za-z0-9._-]{10,80})\/?$/.exec(path);
  if (offer) return { kind: "offer", code: offer[1] };
  const confirm = /^\/careers\/confirm\/([A-Za-z0-9._-]{10,80})\/?$/.exec(path);
  if (confirm) return { kind: "careers-confirm", code: confirm[1] };
  return /^\/careers\/?$/.test(path) ? { kind: "careers" } : null;
};
