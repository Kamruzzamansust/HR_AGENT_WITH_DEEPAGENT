import type { OrgNode } from "./types";

export interface OrgTree extends OrgNode { depth: number; reports: OrgTree[] }

/** Flat rows with a manager code -> a forest. People whose manager is not in the list (or who have none) become roots. Cycles cannot hang it. */
export function buildTree(rows: OrgNode[]): OrgTree[] {
  const byManager = new Map<string | null, OrgNode[]>();
  const codes = new Set(rows.map((r) => r.employee_code));
  for (const r of rows) {
    const key = r.manager_code && codes.has(r.manager_code) ? r.manager_code : null;
    byManager.set(key, [...(byManager.get(key) ?? []), r]);
  }
  const seen = new Set<string>();
  const grow = (n: OrgNode, depth: number): OrgTree => {
    seen.add(n.employee_code);
    const kids = (byManager.get(n.employee_code) ?? []).filter((k) => !seen.has(k.employee_code));
    return { ...n, depth, reports: kids.map((k) => grow(k, depth + 1)) };
  };
  return (byManager.get(null) ?? []).map((r) => grow(r, 0));
}
