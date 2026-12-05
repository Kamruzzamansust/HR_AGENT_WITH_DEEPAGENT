import { ApiError } from "./api";

/** "leave_request" -> "Leave request" */
export const humanize = (s: string) => (s.charAt(0).toUpperCase() + s.slice(1)).replaceAll("_", " ");

export const errorText = (e: unknown) => (e instanceof ApiError ? e.message : "Something went wrong. Please try again.");

/** YYYY-MM-DD in the browser's local time (not UTC), for date inputs. */
export const isoDay = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;

/** "2026-12-05T14:30:00" -> "2026-12-05 14:30"; empty for no value. */
export const when = (iso?: string | null) => iso?.replace("T", " ").slice(0, 16) ?? "";

/** A signature's kind for people: a "charge" signature is the receipt of a show-cause notice. */
export const kindLabel = (kind: string) => (kind === "charge" ? "Notice receipt" : humanize(kind));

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

const RECEIPT_TYPES = ["application/pdf", "image/png", "image/jpeg"];
/** Why a receipt cannot be sent (PDF, PNG or JPEG, up to 5 MB), or null. The server checks again. */
export const receiptProblem = (f: { type: string; size: number }) =>
  !RECEIPT_TYPES.includes(f.type) ? "The receipt must be a PDF, PNG or JPEG file." : f.size > 5 * 1024 * 1024 ? "The receipt must be 5 MB or smaller." : null;

/** Only a claim's own receipt link becomes a download button; any other value stays text. */
export const isReceipt = (v: unknown): v is string => typeof v === "string" && /^\/api\/v1\/claims\/\d+\/receipt$/.test(v);
