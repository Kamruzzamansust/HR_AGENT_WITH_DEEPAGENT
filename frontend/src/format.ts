import { ApiError } from "./api";

/** "leave_request" -> "Leave request" */
export const humanize = (s: string) => (s.charAt(0).toUpperCase() + s.slice(1)).replaceAll("_", " ");

export const errorText = (e: unknown) => (e instanceof ApiError ? e.message : "Something went wrong. Please try again.");

/** YYYY-MM-DD in the browser's local time (not UTC), for date inputs. */
export const isoDay = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;

/** One CSV cell. A leading =, +, -, @, tab or CR is prefixed with ' so a spreadsheet shows it as text instead of running it as a formula. */
export function csvCell(v: unknown): string {
  let s = v == null ? "" : String(v);
  if (/^[=+\-@\t\r]/.test(s)) s = `'${s}`;
  return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

/** Save rows (the first is the header) as a CSV file. */
export function saveCsv(name: string, rows: unknown[][]): void {
  const url = URL.createObjectURL(new Blob([rows.map((r) => r.map(csvCell).join(",")).join("\n")], { type: "text/csv" }));
  Object.assign(document.createElement("a"), { href: url, download: name }).click();
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}

/** "the HR manager", but "their reporting manager" as is. */
export const approverText = (a: string) => (a.startsWith("their") ? a : `the ${a}`);
