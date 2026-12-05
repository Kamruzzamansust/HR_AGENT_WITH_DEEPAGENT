import { describe, expect, it } from "vitest";
import { letterFields, signatureText } from "./LettersPage";

describe("letterFields", () => {
  const fields = [{ name: "salary_note", label: "Salary note" }, { name: "start_on", label: "Start date" }];
  it("sends one trimmed value per template field and drops anything else", () => {
    expect(letterFields(fields, { salary_note: "  As agreed ", start_on: "1 January", old_field: "x" })).toEqual({ salary_note: "As agreed", start_on: "1 January" });
  });
  it("sends an empty value for a field not filled in (the server says which one is missing)", () => {
    expect(letterFields(fields, {})).toEqual({ salary_note: "", start_on: "" });
    expect(letterFields([], { a: "b" })).toEqual({});
  });
});

describe("signatureText", () => {
  it("says whether a signature is needed, waited for or done", () => {
    expect(signatureText({ requires_signature: false })).toBe("Not needed");
    expect(signatureText({ requires_signature: true, signature_status: "pending" })).toBe("Waiting for signature");
    expect(signatureText({ requires_signature: true, signature_status: "signed", signed_at: "2026-12-03T10:15:00" })).toBe("Signed 2026-12-03");
    expect(signatureText({ requires_signature: true, signature_status: null })).toBe("Asked for");
  });
});
