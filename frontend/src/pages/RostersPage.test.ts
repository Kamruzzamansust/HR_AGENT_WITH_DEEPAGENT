import { describe, expect, it } from "vitest";
import { weekStart } from "./RostersPage";

describe("weekStart", () => {
  it("gives the Sunday of the week (Sunday to Thursday is the work week)", () => {
    expect(weekStart(new Date(2026, 11, 4))).toBe("2026-11-29"); // Friday -> Sunday in the month before
    expect(weekStart(new Date(2026, 10, 29))).toBe("2026-11-29"); // Sunday stays
    expect(weekStart(new Date(2026, 11, 5))).toBe("2026-11-29"); // Saturday ends the same week
  });
});
