import { describe, expect, it } from "vitest";
import { codeFromPath, publicPage } from "./interviewCode";

describe("codeFromPath", () => {
  it("reads the personal code from the interview path", () => {
    expect(codeFromPath("/interview/12.abcDEF_ghi-123")).toBe("12.abcDEF_ghi-123");
    expect(codeFromPath("/interview/12.abcDEF_ghi-123/")).toBe("12.abcDEF_ghi-123");
  });
  it("ignores every other path, short codes and odd characters", () => {
    for (const p of ["/", "/interview", "/interview/", "/interview/short", "/interview/a b c d e f g h i", "/chat", "/interview/../etc/passwd"]) expect(codeFromPath(p)).toBeNull();
  });
});

describe("publicPage", () => {
  it("routes the public pages and leaves everything else to the HR app", () => {
    expect(publicPage("/offer/12.abcdefghijklmnop")).toEqual({ kind: "offer", code: "12.abcdefghijklmnop" });
    expect(publicPage("/careers")).toEqual({ kind: "careers" });
    expect(publicPage("/careers/confirm/7.abcdefghijklmnop")).toEqual({ kind: "careers-confirm", code: "7.abcdefghijklmnop" });
    expect(publicPage("/interview/5.abcdefghijklmnop")).toEqual({ kind: "interview", code: "5.abcdefghijklmnop" });
    expect(publicPage("/people")).toBeNull();
    expect(publicPage("/offer/short")).toBeNull();
    expect(publicPage("/careers/x")).toBeNull();
  });
});
