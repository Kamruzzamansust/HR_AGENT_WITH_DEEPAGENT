import { describe, expect, it } from "vitest";
import { humanize, isoDay, receiptProblem, isReceipt } from "./format";

describe("format", () => {
  it("humanizes snake case and formats a local date", () => {
    expect(humanize("leave_request")).toBe("Leave request");
    expect(isoDay(new Date(2026, 0, 5))).toBe("2026-01-05");
  });
  it("accepts a PDF, PNG or JPEG receipt up to 5 MB only", () => {
    expect(receiptProblem({ type: "application/pdf", size: 5 * 1024 * 1024 })).toBeNull();
    expect(receiptProblem({ type: "image/jpeg", size: 5 * 1024 * 1024 + 1 })).toMatch(/5 MB/);
    expect(receiptProblem({ type: "image/gif", size: 10 })).toMatch(/PDF, PNG or JPEG/);
  });
});

describe("isReceipt", () => {
  it("accepts only a claim receipt path", () => {
    expect(isReceipt("/api/v1/claims/12/receipt")).toBe(true);
    expect(isReceipt("/api/v1/claims/12/receipt?x=1")).toBe(false);
    expect(isReceipt("https://evil.example/api/v1/claims/1/receipt")).toBe(false);
    expect(isReceipt(12)).toBe(false);
  });
});
