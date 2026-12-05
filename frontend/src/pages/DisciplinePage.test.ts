import { describe, expect, it } from "vitest";
import type { CaseStatus } from "../types";
import { caseSteps, stepBody } from "./DisciplinePage";

type Over = { suspended?: boolean; outcome?: string | null; approval_status?: string | null; appeal_outcome?: string | null; can_hear_appeal?: boolean };
const c = (status: CaseStatus, over: Over = {}) => ({ status, suspended: false, outcome: null, approval_status: null, appeal_outcome: null, can_hear_appeal: false, ...over });

describe("caseSteps", () => {
  it("offers the HR manager only the steps the status allows", () => {
    expect(caseSteps(c("reported"), true)).toEqual(["assign", "close"]);
    expect(caseSteps(c("open"), true)).toEqual(["charge", "assign", "close"]);
    expect(caseSteps(c("charged"), true)).toEqual(["hearing", "suspend", "close"]);
    expect(caseSteps(c("hearing"), true)).toEqual(["report", "suspend"]);
    expect(caseSteps(c("enquired"), true)).toEqual(["decide", "suspend", "close"]);
    expect(caseSteps(c("closed"), true)).toEqual([]);
  });
  it("lets a dismissal or demotion be decided again only when its approval did not go through and there was no appeal", () => {
    expect(caseSteps(c("decided"), true)).toEqual([]);
    expect(caseSteps(c("decided", { outcome: "dismissal", approval_status: "pending" }), true)).toEqual([]);
    for (const a of ["rejected", "expired", "cancelled"]) {
      expect(caseSteps(c("decided", { outcome: "dismissal", approval_status: a }), true)).toEqual(["decide"]);
      expect(caseSteps(c("decided", { outcome: "demotion", approval_status: a }), true)).toEqual(["decide"]);
    }
    expect(caseSteps(c("decided", { outcome: "warning", approval_status: "rejected" }), true)).toEqual([]);
    expect(caseSteps(c("decided", { outcome: "demotion", approval_status: "rejected", appeal_outcome: "upheld" }), true)).toEqual([]);
  });
  it("offers only the appeal decision on an appealed case, and only to someone who may hear it", () => {
    expect(caseSteps(c("appealed", { can_hear_appeal: true, suspended: true }), true)).toEqual(["appeal-decision"]);
    expect(caseSteps(c("appealed"), true)).toEqual([]);
  });
  it("offers lift instead of suspend while suspended", () => {
    expect(caseSteps(c("charged", { suspended: true }), true)).toEqual(["hearing", "lift-suspension", "close"]);
  });
  it("gives an HR executive only charge, hearing and report", () => {
    expect(caseSteps(c("reported"), false)).toEqual([]);
    expect(caseSteps(c("open"), false)).toEqual(["charge"]);
    expect(caseSteps(c("charged", { suspended: true }), false)).toEqual(["hearing"]);
    expect(caseSteps(c("hearing"), false)).toEqual(["report"]);
    expect(caseSteps(c("decided", { outcome: "dismissal", approval_status: "rejected" }), false)).toEqual([]);
  });
});

describe("stepBody", () => {
  it("trims text, sends numbers as numbers and leaves out empty optional ones", () => {
    expect(stepBody("charge", { charge_text: "  Late to work on five days in a row. ", reply_days: "" })).toEqual({ charge_text: "Late to work on five days in a row.", reply_days: undefined });
    expect(stepBody("suspend", { start: "2026-12-07", days: "10" })).toEqual({ start: "2026-12-07", days: 10 });
    expect(stepBody("assign", { officer_code: "emp-042 " })).toEqual({ officer_code: "EMP-042" });
  });
  it("sends penalty days only for a suspension and the last day only for a dismissal", () => {
    const v = { outcome: "warning", note: "A written warning is given.", penalty_days: "5", last_working_day: "2026-12-31" };
    expect(stepBody("decide", v)).toEqual({ outcome: "warning", note: "A written warning is given.", penalty_days: undefined, last_working_day: undefined });
    expect(stepBody("decide", { ...v, outcome: "suspension" })).toMatchObject({ penalty_days: 5, last_working_day: undefined });
    expect(stepBody("decide", { ...v, outcome: "dismissal" })).toMatchObject({ penalty_days: undefined, last_working_day: "2026-12-31" });
  });
  it("sends hold months only for a withheld increment, and the new job only for a demotion", () => {
    const v = { outcome: "withheld_increment", note: "Pay rises are held for six months.", hold_months: "6", new_designation: "Officer", new_gross: "40000", effective_date: "2027-01-01" };
    const held = stepBody("decide", v);
    expect(held).toMatchObject({ hold_months: 6 });
    expect(held).not.toHaveProperty("new_designation");
    expect(stepBody("decide", { ...v, outcome: "demotion", new_designation: " Officer " }))
      .toMatchObject({ outcome: "demotion", hold_months: undefined, new_designation: "Officer", new_gross: 40000, effective_date: "2027-01-01" });
  });
  it("sends a lighter outcome only when the appeal reduces the decision", () => {
    const v = { result: "upheld", note: "The decision stands on the evidence.", new_outcome: "warning" };
    expect(stepBody("appeal-decision", v)).toEqual({ result: "upheld", note: v.note, new_outcome: undefined });
    expect(stepBody("appeal-decision", { ...v, result: "reduced" })).toEqual({ result: "reduced", note: v.note, new_outcome: "warning" });
  });
});
