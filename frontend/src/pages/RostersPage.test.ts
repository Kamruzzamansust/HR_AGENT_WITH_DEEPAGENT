import { describe, expect, it } from "vitest";
import { weekStart } from "./RostersPage";

describe("weekStart", () => {
  it("gives the Monday of the week", () => {
    expect(weekStart(new Date(2026, 11, 4))).toBe("2026-11-30"); // Friday -> Monday in the month before
    expect(weekStart(new Date(2026, 10, 30))).toBe("2026-11-30"); // Monday stays
    expect(weekStart(new Date(2026, 11, 6))).toBe("2026-11-30"); // Sunday belongs to the week before
  });
});
