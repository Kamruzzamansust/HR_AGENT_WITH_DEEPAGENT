import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent, type RefObject } from "react";
import { HIDDEN_TEXT } from "../../reports";
import { barPath, clip, labelIndices, lineSegments, nearestIndex, niceTicks, scaleLinear, tickLabel, zeroDomain } from "./chart";

/** One point: a category or month label and its value; null is a value the server hid (shown as a gap or "hidden", never 0). */
export interface Point { label: string; value: number | null }

const fmt = (v: number) => v.toLocaleString("en-BD", { maximumFractionDigits: 2 });

/** The element's width, kept current as the layout changes (the charts draw in real pixels so text never scales). */
function useWidth<T extends HTMLElement>(): [RefObject<T | null>, number] {
  const ref = useRef<T>(null);
  const [w, setW] = useState(0);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    setW(el.clientWidth);
    if (typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(([e]) => setW(Math.floor(e.contentRect.width)));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return [ref, w];
}

function Tooltip({ x, y, point }: { x: number; y: number; point: Point }) {
  return (
    <div className="ui-tooltip" style={{ left: x, top: y }}>
      <strong>{point.value === null ? HIDDEN_TEXT : fmt(point.value)}</strong>
      <span>{point.label}</span>
    </div>
  );
}

const ROW = 32, BAR = 20, AXIS = 24;

/** Horizontal bars in the accent hue, one per category, value at the tip. Each row is a hover and focus target. */
export function BarChart({ data, label }: { data: Point[]; label: string }) {
  const [ref, width] = useWidth<HTMLDivElement>();
  const [hover, setHover] = useState<number | null>(null);
  const W = Math.max(width, 240);
  const labelW = Math.min(160, Math.round(W * 0.34));
  const x0 = labelW + 8, x1 = W - 56;
  const { ticks, domain } = zeroDomain(data.map((d) => d.value));
  const x = scaleLinear(domain, [x0, x1]);
  const H = data.length * ROW + AXIS;
  const chars = Math.max(6, Math.floor(labelW / 7));
  return (
    <div className="ui-chart" ref={ref} onPointerLeave={() => setHover(null)}>
      {width > 0 && (
        <svg width={W} height={H} role="group" aria-label={label}>
          {ticks.map((t) => <line key={t} className={t === 0 ? "axis" : "grid"} x1={x(t)} x2={x(t)} y1={0} y2={H - AXIS + 4} />)}
          {ticks.map((t) => <text key={`t${t}`} x={x(t)} y={H - 6} textAnchor="middle">{tickLabel(t)}</text>)}
          {data.map((d, i) => {
            const y = i * ROW + (ROW - BAR) / 2;
            const neg = d.value !== null && d.value < 0;
            const tip = d.value === null ? x(0) : x(d.value);
            return (
              <g key={i}>
                <text className="label" x={labelW} y={y + BAR / 2} dy="0.35em" textAnchor="end">{clip(d.label, chars)}</text>
                {d.value === null
                  ? <text x={x(0) + 6} y={y + BAR / 2} dy="0.35em">hidden</text>
                  : <path className={hover !== null && hover !== i ? "mark dim" : "mark"} d={barPath(x(0), tip, y, BAR)} />}
                {d.value !== null && <text className="value" x={tip + (neg ? -6 : 6)} y={y + BAR / 2} dy="0.35em" textAnchor={neg ? "end" : "start"}>{fmt(d.value)}</text>}
                <rect className="hit" x={0} y={i * ROW} width={W} height={ROW} tabIndex={0} role="img"
                  aria-label={`${d.label}: ${d.value === null ? HIDDEN_TEXT : fmt(d.value)}`}
                  onPointerEnter={() => setHover(i)} onFocus={() => setHover(i)} onBlur={() => setHover(null)} />
              </g>
            );
          })}
        </svg>
      )}
      {hover !== null && data[hover] && (
        <Tooltip x={data[hover].value === null ? x(0) + 24 : x(data[hover].value as number)} y={hover * ROW + 4} point={data[hover]} />
      )}
    </div>
  );
}

const PAD = { top: 16, right: 24, bottom: 28, left: 48 };

/** A 2px line in the accent hue over months or other ordered labels; gaps where a value is hidden. A crosshair snaps to the nearest point. */
export function LineChart({ data, label, height = 220 }: { data: Point[]; label: string; height?: number }) {
  const [ref, width] = useWidth<HTMLDivElement>();
  const [idx, setIdx] = useState<number | null>(null);
  const W = Math.max(width, 240), H = height;
  const values = data.map((d) => d.value);
  const nums = values.filter((v): v is number => v !== null);
  const ticks = nums.length ? niceTicks(Math.min(...nums), Math.max(...nums)) : [0, 1];
  const y = scaleLinear([ticks[0], ticks[ticks.length - 1]], [H - PAD.bottom, PAD.top]);
  const n = data.length;
  const step = n > 1 ? (W - PAD.left - PAD.right) / (n - 1) : 0;
  const x = (i: number) => (n > 1 ? PAD.left + i * step : (PAD.left + W - PAD.right) / 2);
  const shown = labelIndices(n, Math.max(2, Math.floor((W - PAD.left - PAD.right) / 72)));
  const isolated = (i: number) => values[i] !== null && values[i - 1] == null && values[i + 1] == null;
  const lastIdx = values.map((v, i) => (v === null ? -1 : i)).reduce((a, b) => Math.max(a, b), -1);
  const onMove = (e: PointerEvent<SVGRectElement>) => {
    const box = (e.currentTarget.ownerSVGElement as SVGSVGElement).getBoundingClientRect();
    setIdx(nearestIndex(e.clientX - box.left, n, PAD.left, step));
  };
  const onKey = (e: KeyboardEvent) => {
    if (!n) return;
    const next = e.key === "ArrowRight" ? Math.min(n - 1, (idx ?? -1) + 1) : e.key === "ArrowLeft" ? Math.max(0, (idx ?? n) - 1)
      : e.key === "Home" ? 0 : e.key === "End" ? n - 1 : e.key === "Escape" ? null : undefined;
    if (next === undefined) return;
    e.preventDefault();
    setIdx(next);
  };
  return (
    <div className="ui-chart" ref={ref}>
      {width > 0 && (
        <svg width={W} height={H} role="group" tabIndex={0} onKeyDown={onKey} onBlur={() => setIdx(null)}
          aria-label={`${label}. Use the left and right arrow keys to read each point.`}>
          {ticks.map((t) => <line key={t} className="grid" x1={PAD.left} x2={W - PAD.right} y1={y(t)} y2={y(t)} />)}
          {ticks.map((t) => <text key={`t${t}`} x={PAD.left - 8} y={y(t)} dy="0.35em" textAnchor="end">{tickLabel(t)}</text>)}
          <line className="axis" x1={PAD.left} x2={W - PAD.right} y1={H - PAD.bottom} y2={H - PAD.bottom} />
          {shown.map((i) => <text key={`x${i}`} x={x(i)} y={H - 8} textAnchor={n > 1 && i === 0 ? "start" : n > 1 && i === n - 1 ? "end" : "middle"}>{clip(data[i].label, 10)}</text>)}
          {lineSegments(values, x, y).map((d, k) => <path key={k} className="line" d={d} />)}
          {idx !== null && <line className="cross" x1={x(idx)} x2={x(idx)} y1={PAD.top} y2={H - PAD.bottom} />}
          {values.map((v, i) => v !== null && (n <= 24 || isolated(i) || i === idx || i === lastIdx) &&
            <circle key={i} className="dot" cx={x(i)} cy={y(v)} r={i === idx ? 5 : 4} />)}
          {lastIdx >= 0 && idx === null && <text className="value" x={x(lastIdx)} y={y(values[lastIdx] as number) - 10} textAnchor="end">{fmt(values[lastIdx] as number)}</text>}
          <rect className="hit" x={PAD.left - step / 2} y={0} width={Math.max(0, W - PAD.left - PAD.right + step)} height={H - PAD.bottom}
            onPointerMove={onMove} onPointerLeave={() => setIdx(null)} />
        </svg>
      )}
      {idx !== null && data[idx] && <Tooltip x={x(idx)} y={values[idx] === null ? PAD.top + 8 : y(values[idx] as number) - 4} point={data[idx]} />}
    </div>
  );
}
