/** Pure chart maths for the small SVG charts (no DOM): scales, ticks, paths and labels. */

/** A widget value as a number, or null when the server hid it (a group under 5) or sent something else. Never 0 for a hidden value. */
export const chartValue = (v: unknown): number | null => (typeof v === "number" && Number.isFinite(v) ? v : null);

/** Round tick values covering [min, max] (about `count` steps; 0 always inside when the data does not cross it). */
export function niceTicks(min: number, max: number, count = 4): number[] {
  if (!Number.isFinite(min) || !Number.isFinite(max)) return [0, 1];
  if (min === max) {
    if (min === 0) return [0, 1];
    [min, max] = min > 0 ? [0, min] : [min, 0];
  }
  const raw = (max - min) / Math.max(1, count);
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw) ?? 10 * mag;
  const lo = Math.floor(min / step) * step;
  const hi = Math.ceil(max / step) * step;
  const out: number[] = [];
  for (let v = lo; v <= hi + step / 2; v += step) out.push(Number(v.toFixed(10)));
  return out;
}

/** The value domain for marks that grow from 0: [min(0, data), max(0, data)], widened to round ticks. */
export function zeroDomain(values: (number | null)[]): { ticks: number[]; domain: [number, number] } {
  const nums = values.filter((v): v is number => v !== null);
  const ticks = niceTicks(Math.min(0, ...nums), Math.max(0, ...nums));
  return { ticks, domain: [ticks[0], ticks[ticks.length - 1]] };
}

/** A linear map from `domain` to `range`. A flat domain maps to the range start. */
export function scaleLinear([d0, d1]: [number, number], [r0, r1]: [number, number]): (v: number) => number {
  const span = d1 - d0;
  return (v) => (span === 0 ? r0 : r0 + ((v - d0) / span) * (r1 - r0));
}

/** Axis tick text: in full under 10,000 (1,500), compact above (12K, 3.4M). */
export function tickLabel(v: number): string {
  const a = Math.abs(v);
  if (a < 10_000) return v.toLocaleString("en-US", { maximumFractionDigits: 2 });
  const [d, s] = a >= 1e9 ? [1e9, "B"] : a >= 1e6 ? [1e6, "M"] : [1e3, "K"];
  return `${Number((v / d).toFixed(1))}${s}`;
}

/**
 * A horizontal bar from the baseline x0 to x1, `h` tall at top y: a 4px rounded data end, square at the baseline.
 * Works for negative values (x1 < x0); a bar shorter than the radius gets a smaller radius.
 */
export function barPath(x0: number, x1: number, y: number, h: number, radius = 4): string {
  const w = Math.abs(x1 - x0);
  if (w === 0) return "";
  const r = Math.min(radius, w, h / 2);
  const dir = x1 >= x0 ? 1 : -1;
  const e = x1 - dir * r; // where the rounding starts
  const sweep = dir === 1 ? 1 : 0;
  return [`M${x0},${y}`, `H${e}`, `A${r},${r} 0 0 ${sweep} ${x1},${y + r}`, `V${y + h - r}`, `A${r},${r} 0 0 ${sweep} ${e},${y + h}`, `H${x0}`, "Z"].join(" ");
}

/** SVG path data for a line through the values, broken at nulls (a hidden value is a gap, never a dip to 0). One string per unbroken run. */
export function lineSegments(values: (number | null)[], x: (i: number) => number, y: (v: number) => number): string[] {
  const out: string[] = [];
  let cur: string[] = [];
  values.forEach((v, i) => {
    if (v === null) {
      if (cur.length) out.push(cur.join(" "));
      cur = [];
    } else cur.push(`${cur.length ? "L" : "M"}${round(x(i))},${round(y(v))}`);
  });
  if (cur.length) out.push(cur.join(" "));
  return out;
}

const round = (n: number) => Math.round(n * 10) / 10;

/** Which of `n` x-axis labels to print so at most `max` show: always the first and the last, the rest evenly spaced. */
export function labelIndices(n: number, max: number): number[] {
  if (n <= 0) return [];
  if (n <= max) return Array.from({ length: n }, (_, i) => i);
  if (max <= 1) return [n - 1];
  const step = (n - 1) / (max - 1);
  return [...new Set(Array.from({ length: max }, (_, k) => Math.round(k * step)))];
}

/** The data index nearest to pointer x, for points spread from x0 with `step` between them (the crosshair snaps to it). */
export function nearestIndex(px: number, n: number, x0: number, step: number): number {
  if (n <= 1 || step <= 0) return 0;
  return Math.min(n - 1, Math.max(0, Math.round((px - x0) / step)));
}

/** A label cut to `max` characters with an ellipsis (the full text stays in the tooltip and the table). */
export const clip = (s: string, max: number) => (s.length > max ? `${s.slice(0, Math.max(1, max - 1))}…` : s);

/** Widget rows ([label, value, ...]) as chart points; a non-number value (a hidden small group) stays null. */
export const toPoints = (rows: unknown[][]): { label: string; value: number | null }[] =>
  rows.map((r) => ({ label: r[0] == null ? "" : String(r[0]), value: chartValue(r[1]) }));
