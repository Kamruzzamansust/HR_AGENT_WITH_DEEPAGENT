import { describe, expect, it } from "vitest";
import { dayChoices, emptyForm, formatCell, formFromSpec, HIDDEN_TEXT, lastRunBadge, numericColumns, opsFor, paramSpec, scheduleText, shareText, specFromForm, typedValue } from "./reports";
import type { AnalyticsView } from "./types";

const view: AnalyticsView = {
  view: "v_example", description: "Example view.",
  columns: [
    { name: "month", type: "date", meaning: "" }, { name: "department", type: "text", meaning: "" },
    { name: "employees", type: "int", meaning: "" }, { name: "rate", type: "numeric", meaning: "" }, { name: "active", type: "bool", meaning: "" },
  ],
};

describe("specFromForm", () => {
  it("builds a typed spec in the view's column order", () => {
    const out = specFromForm({
      view: "v_example", columns: ["employees", "department"],
      filters: [
        { column: "employees", op: "ge", value: " 5 " }, { column: "active", op: "eq", value: "true" },
        { column: "department", op: "in", value: "Sales, Finance" }, { column: "month", op: "not_null", value: "" },
      ],
      sort: [{ column: "employees", desc: true }, { column: "month", desc: false }], limit: "50",
    }, view);
    expect(out).toEqual({ spec: {
      view: "v_example", columns: ["department", "employees"],
      filters: [
        { column: "employees", op: "ge", value: 5 }, { column: "active", op: "eq", value: true },
        { column: "department", op: "in", value: ["Sales", "Finance"] }, { column: "month", op: "not_null" },
      ],
      sort: [{ column: "employees", desc: true }], limit: 50,
    } });
  });

  it("says what to fix instead of sending a bad spec", () => {
    const base = emptyForm(view);
    expect(specFromForm({ ...base, columns: [] }, view)).toEqual({ error: "Choose at least one column." });
    expect(specFromForm(base, undefined)).toEqual({ error: "Choose a view." });
    expect(specFromForm({ ...base, filters: [{ column: "employees", op: "eq", value: "abc" }] }, view)).toEqual({ error: "employees: give a whole number." });
    expect(specFromForm({ ...base, filters: [{ column: "rate", op: "contains", value: "1" }] }, view)).toHaveProperty("error");
    expect(specFromForm({ ...base, limit: "501" }, view)).toEqual({ error: "Limit is 1 to 500 rows." });
    expect(specFromForm({ ...base, filters: [{ column: "month", op: "eq", value: "05/12/2026" }] }, view)).toEqual({ error: "month: give a date as YYYY-MM-DD." });
  });

  it("omits an empty limit", () => {
    const out = specFromForm(emptyForm(view), view);
    expect(out).toEqual({ spec: { view: "v_example", columns: ["month", "department", "employees", "rate", "active"], filters: [], sort: [] } });
  });
});

describe("formFromSpec", () => {
  it("opens a library spec with every column when it lists none, and round-trips", () => {
    const form = formFromSpec({ view: "v_example", columns: null, filters: [{ column: "department", op: "in", value: ["A", "B"] }], sort: [{ column: "month", desc: true }] }, view);
    expect(form.columns).toHaveLength(5);
    expect(form.filters[0].value).toBe("A, B");
    expect(form.limit).toBe("");
    const back = specFromForm(form, view);
    expect("spec" in back && back.spec.filters).toEqual([{ column: "department", op: "in", value: ["A", "B"] }]);
  });
});

describe("typedValue and opsFor", () => {
  it("types values by column", () => {
    expect(typedValue("numeric", "2.5", "rate")).toEqual({ ok: true, value: 2.5 });
    expect(typedValue("bool", "false", "active")).toEqual({ ok: true, value: false });
    expect(typedValue("text", "  ", "department").ok).toBe(false);
  });
  it("offers contains only for text and no ordering for true/false", () => {
    expect(opsFor("text")).toContain("contains");
    expect(opsFor("int")).not.toContain("contains");
    expect(opsFor("bool")).not.toContain("lt");
  });
});

describe("paramSpec", () => {
  it("sends whole-number year and month for person-level reports", () => {
    expect(paramSpec(["year", "month"], { year: "2026", month: "11" })).toEqual({ spec: { year: 2026, month: 11 } });
    expect(paramSpec([], { year: "", month: "" })).toEqual({ spec: {} });
    expect(paramSpec(["month"], { year: "2026", month: "13" })).toEqual({ error: "Month is 1 to 12." });
  });
});

describe("formatCell", () => {
  it("shows hidden aggregate values as hidden, never 0", () => {
    expect(formatCell(null, false)).toEqual({ text: HIDDEN_TEXT, muted: true });
    expect(formatCell(null, true)).toEqual({ text: "—", muted: true });
    expect(formatCell(0, false)).toEqual({ text: "0", muted: false });
    expect(formatCell(1234.5, false).text).toBe("1,234.5");
    expect(formatCell(true, false).text).toBe("Yes");
    expect(formatCell("2026-12-05T14:30:00", true).text).toBe("2026-12-05 14:30");
  });
  it("right-aligns columns whose values are all numbers", () => {
    expect(numericColumns(["dept", "n", "rate"], [["A", 3, null], ["B", null, null]])).toEqual([false, true, false]);
  });
});

describe("schedule and sharing text", () => {
  it("describes when a schedule runs", () => {
    expect(scheduleText("weekly", 0)).toBe("Every Monday");
    expect(scheduleText("monthly", 15)).toBe("Monthly on day 15");
    expect(dayChoices("weekly")).toHaveLength(7);
    expect(dayChoices("monthly").at(-1)).toEqual([28, "28"]);
  });
  it("labels the last run and the sharing", () => {
    expect(lastRunBadge("ok")).toEqual({ tone: "good", text: "Succeeded" });
    expect(lastRunBadge("Paused: role changed").tone).toBe("warn");
    expect(lastRunBadge("Failed; will try again next time").tone).toBe("bad");
    expect(lastRunBadge(null).text).toBe("Not run yet");
    expect(shareText("hr_manager")).toBe("Shared with hr manager");
    expect(shareText(null)).toBe("Private");
  });
});
