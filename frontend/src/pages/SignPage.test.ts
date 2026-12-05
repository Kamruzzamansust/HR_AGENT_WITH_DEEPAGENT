import { describe, expect, it } from "vitest";
import type { SignatureOut } from "../types";
import { fingerprint, pendingFirst } from "./SignPage";

const row = (id: number, status: "pending" | "signed"): SignatureOut =>
  ({ id, kind: "letter", subject_id: id, title: `Test letter ${id}`, document_sha256: "ab".repeat(32), status, created_at: "2026-12-01T09:00:00" });

describe("fingerprint", () => {
  it("shows the first 12 characters of the SHA-256", () => {
    expect(fingerprint("0123456789abcdef".repeat(4))).toBe("0123456789ab");
  });
});

describe("pendingFirst", () => {
  it("puts waiting requests before signed ones and keeps the order within each", () => {
    expect(pendingFirst([row(1, "signed"), row(2, "pending"), row(3, "signed"), row(4, "pending")]).map((r) => r.id)).toEqual([2, 4, 1, 3]);
  });
});
