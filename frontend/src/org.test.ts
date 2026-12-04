import { describe, expect, it } from "vitest";
import { buildTree } from "./org";

const n = (code: string, mgr: string | null) => ({ employee_code: code, full_name: code, designation: null, department: null, manager_code: mgr });

describe("buildTree", () => {
  it("nests people under their manager and makes unknown managers roots", () => {
    const tree = buildTree([n("CEO", null), n("A", "CEO"), n("B", "A"), n("X", "GONE")]);
    expect(tree.map((t) => t.employee_code)).toEqual(["CEO", "X"]);
    expect(tree[0].reports[0].reports[0].employee_code).toBe("B");
    expect(tree[0].reports[0].reports[0].depth).toBe(2);
  });

  it("does not loop on a reporting cycle", () => {
    expect(() => buildTree([n("R", null), n("A", "B"), n("B", "A")])).not.toThrow();
  });
});
