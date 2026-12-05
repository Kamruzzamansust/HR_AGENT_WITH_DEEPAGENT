/** Pure helpers for the report screens: builder form <-> spec, value formatting, schedule wording. The server checks everything again. */
import type { AnalyticsView, BuilderSpec, ColumnType, FilterOp, ShareRole } from "./types";

export interface FilterRow { column: string; op: FilterOp; value: string }
export interface SortRow { column: string; desc: boolean }
/** What the builder form holds; values stay text until `specFromForm` types them by column. */
export interface BuilderForm { view: string; columns: string[]; filters: FilterRow[]; sort: SortRow[]; limit: string }

export const MAX_SORT = 3;
export const MAX_FILTERS = 10;
export const MAX_LIMIT = 500;
/** How an aggregate report shows a value the view hid (a group under 5 people). */
export const HIDDEN_TEXT = "hidden (under 5)";
export const PEOPLE_NOTE = "This report lists people. Opening and exporting it is recorded.";

export const OP_LABEL: Record<FilterOp, string> = {
  eq: "is", ne: "is not", lt: "less than", le: "at most", gt: "more than", ge: "at least",
  in: "one of", contains: "contains", is_null: "is empty", not_null: "is not empty",
};

/** The operators that make sense for a column type (the server refuses `contains` on non-text columns). */
export function opsFor(type: ColumnType | string): FilterOp[] {
  if (type === "text") return ["eq", "ne", "in", "contains", "is_null", "not_null"];
  if (type === "bool") return ["eq", "ne", "is_null", "not_null"];
  return ["eq", "ne", "lt", "le", "gt", "ge", "in", "is_null", "not_null"];
}

export const needsValue = (op: FilterOp) => op !== "is_null" && op !== "not_null";

export const emptyForm = (view?: AnalyticsView): BuilderForm =>
  ({ view: view?.view ?? "", columns: view ? view.columns.map((c) => c.name) : [], filters: [], sort: [], limit: "" });

/** The form for a saved or library spec. `columns: null` means every column of the view. */
export function formFromSpec(spec: BuilderSpec, view: AnalyticsView | undefined): BuilderForm {
  const all = view?.columns.map((c) => c.name) ?? [];
  return {
    view: spec.view,
    columns: spec.columns?.length ? [...spec.columns] : all,
    filters: (spec.filters ?? []).map((f) => ({
      column: f.column, op: f.op,
      value: f.value == null ? "" : Array.isArray(f.value) ? f.value.map(String).join(", ") : String(f.value),
    })),
    sort: (spec.sort ?? []).slice(0, MAX_SORT).map((s) => ({ column: s.column, desc: !!s.desc })),
    limit: spec.limit == null ? "" : String(spec.limit),
  };
}

type Typed = { ok: true; value: unknown } | { ok: false; error: string };

/** One filter value typed for its column: a number, true/false, a YYYY-MM-DD date, or trimmed text. */
export function typedValue(type: ColumnType | string, raw: string, column: string): Typed {
  const s = raw.trim();
  if (!s) return { ok: false, error: `${column}: give a value.` };
  if (type === "int" || type === "numeric") {
    const n = Number(s);
    if (!Number.isFinite(n) || (type === "int" && !Number.isInteger(n))) return { ok: false, error: `${column}: give a ${type === "int" ? "whole " : ""}number.` };
    return { ok: true, value: n };
  }
  if (type === "bool") {
    if (s !== "true" && s !== "false") return { ok: false, error: `${column}: choose true or false.` };
    return { ok: true, value: s === "true" };
  }
  if (type === "date" && !/^\d{4}-\d{2}-\d{2}$/.test(s)) return { ok: false, error: `${column}: give a date as YYYY-MM-DD.` };
  return { ok: true, value: s };
}

/** The builder spec for a form, or the first problem a person can fix. Columns keep the view's order; sort keeps only chosen columns. */
export function specFromForm(form: BuilderForm, view: AnalyticsView | undefined): { spec: BuilderSpec } | { error: string } {
  if (!view || view.view !== form.view) return { error: "Choose a view." };
  const types = new Map(view.columns.map((c) => [c.name, c.type]));
  const columns = view.columns.map((c) => c.name).filter((c) => form.columns.includes(c));
  if (!columns.length) return { error: "Choose at least one column." };
  if (form.filters.length > MAX_FILTERS) return { error: `At most ${MAX_FILTERS} filters.` };
  const filters: BuilderSpec["filters"] = [];
  for (const f of form.filters) {
    const type = types.get(f.column);
    if (!type) return { error: "Each filter needs a column." };
    if (!opsFor(type).includes(f.op)) return { error: `${f.column}: "${OP_LABEL[f.op]}" does not apply to this column.` };
    if (!needsValue(f.op)) { filters.push({ column: f.column, op: f.op }); continue; }
    if (f.op === "in") {
      const parts = f.value.split(",").map((p) => p.trim()).filter(Boolean);
      if (!parts.length || parts.length > 50) return { error: `${f.column}: list 1 to 50 values, separated by commas.` };
      const typed = parts.map((p) => typedValue(type, p, f.column));
      const bad = typed.find((t) => !t.ok);
      if (bad && !bad.ok) return { error: bad.error };
      filters.push({ column: f.column, op: "in", value: typed.map((t) => (t as { value: unknown }).value) });
      continue;
    }
    const t = typedValue(type, f.value, f.column);
    if (!t.ok) return { error: t.error };
    filters.push({ column: f.column, op: f.op, value: t.value });
  }
  const sort = form.sort.filter((s) => s.column && columns.includes(s.column)).slice(0, MAX_SORT);
  const spec: BuilderSpec = { view: view.view, columns, filters, sort };
  if (form.limit.trim()) {
    const n = Number(form.limit);
    if (!Number.isInteger(n) || n < 1 || n > MAX_LIMIT) return { error: `Limit is 1 to ${MAX_LIMIT} rows.` };
    spec.limit = n;
  }
  return { spec };
}

/** Person-level options (year, month) as whole numbers, or the first problem. */
export function paramSpec(params: string[], values: { year: string; month: string }): { spec: Record<string, number> } | { error: string } {
  const spec: Record<string, number> = {};
  for (const p of params) {
    const raw = p === "year" ? values.year : p === "month" ? values.month : "";
    const n = Number(raw);
    if (!raw || !Number.isInteger(n)) return { error: `Give the ${p}.` };
    if (p === "month" && (n < 1 || n > 12)) return { error: "Month is 1 to 12." };
    if (p === "year" && (n < 2000 || n > 2100)) return { error: "Give a year such as 2026." };
    spec[p] = n;
  }
  return { spec };
}

const NUM = new Intl.NumberFormat("en-BD", { maximumFractionDigits: 2 });

/** One result cell as text. Null is "hidden (under 5)" in aggregate reports (never 0) and a dash in person-level ones. */
export function formatCell(v: unknown, people: boolean): { text: string; muted: boolean } {
  if (v === null || v === undefined) return people ? { text: "—", muted: true } : { text: HIDDEN_TEXT, muted: true };
  if (typeof v === "number") return { text: NUM.format(v), muted: false };
  if (typeof v === "boolean") return { text: v ? "Yes" : "No", muted: false };
  if (typeof v === "string") return { text: /^\d{4}-\d{2}-\d{2}T/.test(v) ? v.replace("T", " ").slice(0, 16) : v, muted: false };
  return { text: JSON.stringify(v), muted: false };
}

/** Per column: true when every present value is a number (those columns are right-aligned). */
export function numericColumns(columns: string[], rows: unknown[][]): boolean[] {
  return columns.map((_, j) => {
    const present = rows.map((r) => r[j]).filter((v) => v !== null && v !== undefined);
    return present.length > 0 && present.every((v) => typeof v === "number");
  });
}

const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
/** "Every Monday" / "Monthly on day 5". Weekly days are 0 = Monday to 6 = Sunday; monthly days 1 to 28. */
export const scheduleText = (frequency: string, day: number) => (frequency === "weekly" ? `Every ${DAYS[day] ?? "?"}` : `Monthly on day ${day}`);
export const dayChoices = (frequency: string): [number, string][] =>
  frequency === "weekly" ? DAYS.map((d, i) => [i, d]) : Array.from({ length: 28 }, (_, i) => [i + 1, String(i + 1)]);

export const SHARE_ROLES: ShareRole[] = ["hr_executive", "hr_manager", "payroll_officer"];
export const shareText = (role: string | null) => (role ? `Shared with ${role.replaceAll("_", " ")}` : "Private");

/** A schedule's last outcome as a badge: "ok" ran, "Paused: why" stopped it, "Failed; ..." will retry. */
export function lastRunBadge(status: string | null): { tone: "good" | "warn" | "bad" | "neutral"; text: string } {
  if (!status) return { tone: "neutral", text: "Not run yet" };
  if (status === "ok") return { tone: "good", text: "Succeeded" };
  if (status.startsWith("Paused")) return { tone: "warn", text: status };
  if (status.startsWith("Failed")) return { tone: "bad", text: status };
  return { tone: "neutral", text: status };
}

export const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
