import { useSearchParams } from "react-router-dom";

/** The open tab, kept in the address (?tab=) so a refresh, a shared link or Back returns to it. Unknown values fall back to the first tab. */
export default function useTab(ids: string[]): [string, (id: string) => void] {
  const [params, setParams] = useSearchParams();
  const asked = params.get("tab") ?? "";
  const active = ids.includes(asked) ? asked : ids[0];
  const set = (id: string) => setParams((p) => { const n = new URLSearchParams(p); n.set("tab", id); return n; }, { replace: true });
  return [active, set];
}
