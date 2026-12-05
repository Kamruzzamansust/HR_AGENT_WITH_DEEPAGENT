import { describe, expect, it } from "vitest";
import { kindLabel } from "../format";
import { evidenceResult } from "./SignatureRecordsPage";

describe("evidenceResult", () => {
  it("says plainly whether the file still matches what was signed", () => {
    expect(evidenceResult(true)).toEqual({ ok: true, text: "File unchanged since signing" });
    expect(evidenceResult(false)).toEqual({ ok: false, text: "File differs from what was signed" });
  });
});

describe("kindLabel", () => {
  it("calls a charge signature a notice receipt", () => {
    expect(kindLabel("charge")).toBe("Notice receipt");
    expect(kindLabel("letter")).toBe("Letter");
  });
});
