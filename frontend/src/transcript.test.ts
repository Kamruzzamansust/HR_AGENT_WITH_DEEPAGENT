import { describe, expect, it } from "vitest";
import { upsert } from "./transcript";

describe("upsert", () => {
  it("adds a new segment and replaces a known one in place", () => {
    const a = { id: "1", who: "you" as const, text: "Hel" };
    const b = { id: "2", who: "you" as const, text: "Other" };
    expect(upsert([a], b)).toEqual([a, b]);
    expect(upsert([a, b], { ...a, text: "Hello there" })).toEqual([{ ...a, text: "Hello there" }, b]);
  });
});
