import { describe, expect, it } from "vitest";
import { humanize, isoDay } from "./format";

describe("format", () => {
  it("humanizes snake case and formats a local date", () => {
    expect(humanize("leave_request")).toBe("Leave request");
    expect(isoDay(new Date(2026, 0, 5))).toBe("2026-01-05");
  });
});
