import { describe, expect, it } from "vitest";
import type { Me } from "../types";
import { navFor, routesFor } from "./nav";

const me = (over: Partial<Me>): Me => ({
  user_id: "1", employee_id: 1, role: "employee", email: "a@example.test", employee_code: "E1", full_name: "Test Person",
  department: null, permissions: [], can_use_assistant: true, ...over,
});

describe("navFor", () => {
  it("shows a section only when the person holds its permission", () => {
    expect(navFor(me({ permissions: [] })).map((i) => i.to)).toEqual(["/", "/assistant"]);
    expect(navFor(me({ permissions: ["leave.read_self", "approval.read_self"] })).map((i) => i.to)).toEqual(["/", "/leave", "/approvals", "/assistant"]);
  });

  it("offers the assistant only to people who may use it", () => {
    expect(navFor(me({ role: "sysadmin", can_use_assistant: false })).map((i) => i.to)).toEqual(["/"]);
  });

  it("opens recruiting to HR or to a hiring manager", () => {
    expect(navFor(me({ permissions: ["recruit.read_assigned"] })).map((i) => i.to)).toContain("/recruitment");
    expect(navFor(me({ permissions: ["recruit.read_all"] })).map((i) => i.to)).toContain("/recruitment");
    expect(navFor(me({ permissions: [] })).map((i) => i.to)).not.toContain("/recruitment");
  });

  it("groups the menu into sections and opens administration only with its permissions", () => {
    const items = navFor(me({ permissions: ["leave.read_self", "ticket.read_self", "audit.read", "user.manage"] }));
    expect(items.map((i) => i.section)).toEqual(["", "Me", "Help and policies", "Administration", "Administration", "Assistant"]);
    expect(navFor(me({ permissions: ["leave.read_self"] })).map((i) => i.to)).not.toContain("/admin/audit");
  });

  it("gives everyone their review, reviewers the review form, and HR the cycles", () => {
    const staff = me({ permissions: ["performance.self_review", "performance.evaluate"] });
    expect(navFor(staff).map((i) => i.to)).toContain("/reviews");
    expect(routesFor(staff)).toContain("/reviews/forms/:id");
    expect(routesFor(staff)).not.toContain("/reviews/cycles");
    expect(navFor(me({ permissions: ["performance.cycle_manage"] })).map((i) => i.to)).toContain("/reviews/cycles");
  });

  it("keeps detail pages out of the menu but routable, and the new-hire form for HR only", () => {
    const staff = me({ permissions: ["directory.read"] });
    expect(navFor(staff).map((i) => i.to)).not.toContain("/people/:code");
    expect(routesFor(staff)).toContain("/people/:code");
    expect(routesFor(staff)).not.toContain("/people/new");
    expect(routesFor(me({ permissions: ["directory.read", "employee.create"] }))).toContain("/people/new");
  });

  it("shows Reports in the Insight section to people who may query analytics", () => {
    const item = navFor(me({ permissions: ["analytics.query"] })).find((i) => i.to === "/reports");
    expect(item?.section).toBe("Insight");
    expect(routesFor(me({ permissions: ["report.monthly"] }))).not.toContain("/reports");
  });
});
