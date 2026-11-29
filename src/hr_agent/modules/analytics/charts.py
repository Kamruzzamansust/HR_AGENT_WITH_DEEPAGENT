"""Static SVG charts for the monthly report (no JavaScript, no external libraries).

Follows the data-viz method: one hue for magnitude, fixed categorical slots (never cycled), an ordinal one-hue ramp for funnel stages, 4px rounded data ends
on the baseline, hairline grid, text in ink tokens (never the series colour), a legend whenever there are two series, a hover title on every mark, and a table
next to every chart (the report adds it). Light and dark are separate selected steps. theme="auto" uses CSS variables (HTML report); "light" writes literal
colours (PDF, which has no CSS variables).
"""
import math
from xml.sax.saxutils import escape

LIGHT = {"surface": "#ffffff", "ink": "#191919", "ink2": "#666666", "grid": "#e7e7e7", "axis": "#c2c2c2", "s1": "#257de0", "s2": "#f47230",
         "o1": "#84b9f3", "o2": "#519ced", "o3": "#2370cd", "o4": "#1757ac"}
DARK = {"surface": "#191919", "ink": "#efefef", "ink2": "#9c9c9c", "grid": "#303030", "axis": "#474747", "s1": "#338ced", "s2": "#e76624",
        "o1": "#84b9f3", "o2": "#519ced", "o3": "#2370cd", "o4": "#1757ac"}  # the same 4 steps validate on both surfaces
FONT = 'system-ui, -apple-system, "Segoe UI", sans-serif'
FONT_PRINT = "Helvetica, Arial, sans-serif"  # the PDF renderer cannot parse the system-ui stack
W = 640
CHAR_PX = 6.6  # average glyph width at 12px, used only to size the label column


def fmt_int(v) -> str:
    return "-" if v is None else f"{int(round(v)):,}"


def fmt_pct(v) -> str:
    return "-" if v is None else f"{v:.1f}%"


def fmt_money(v) -> str:
    if v is None:
        return "-"
    v = float(v)
    return f"BDT {v / 1_000_000:.2f}M" if abs(v) >= 1_000_000 else f"BDT {v:,.0f}"


def nice_max(v: float) -> float:
    """Round a maximum up to 1, 2, 4, 6, 8 or 10 times a power of ten, so the half-way tick is a clean number."""
    if v <= 0:
        return 1.0
    mag = 10 ** math.floor(math.log10(v))
    for m in (1, 2, 4, 6, 8, 10):
        if v <= m * mag:
            return m * mag
    return 10 * mag


def _css(theme: str) -> str:
    def block(p):
        return ";".join(f"--{k}:{v}" for k, v in p.items())
    if theme == "light":
        return ""
    return (f"<style>svg.viz{{{block(LIGHT)}}}@media (prefers-color-scheme:dark){{svg.viz{{{block(DARK)}}}}}"
            f"svg.viz text{{font-family:{FONT}}}</style>")


def _c(theme: str, key: str) -> str:
    return LIGHT[key] if theme == "light" else f"var(--{key})"


def _open(theme: str, height: int, title: str, desc: str) -> str:
    return (f'<svg class="viz" xmlns="http://www.w3.org/2000/svg" width="{W}" height="{height}" viewBox="0 0 {W} {height}" role="img" aria-label="{escape(title)}">'
            f"<title>{escape(title)}</title><desc>{escape(desc)}</desc>{_css(theme)}")


def _finish(svg: str, theme: str) -> str:
    """Put the font on every text element: the PDF renderer ignores a font set on the root."""
    font = FONT_PRINT if theme == "light" else "system-ui, -apple-system, sans-serif"
    return svg.replace("<text ", f'<text font-family="{font}" ')


def _clip(label: str, limit: int) -> str:
    return label if len(label) <= limit else label[: limit - 1] + "…"


def _rbar(x, y, w, h, fill, tip) -> str:
    """Bar anchored to the baseline at x: square at the baseline, 4px rounded data end (right)."""
    r = min(4, w / 2, h / 2)
    if w <= 0:
        return ""
    d = f"M{x},{y} H{x + w - r} A{r},{r} 0 0 1 {x + w},{y + r} V{y + h - r} A{r},{r} 0 0 1 {x + w - r},{y + h} H{x} Z"
    return f'<path d="{d}" fill="{fill}"><title>{escape(tip)}</title></path>'


def hbar(title: str, labels: list[str], values: list, fmt=fmt_int, theme: str = "auto", ramp: bool = False, desc: str = "") -> str:
    """Ranked horizontal bars (one hue). `ramp=True` colours each bar with the ordinal step for its position (funnel stages)."""
    n = len(labels)
    lab_w = min(max((len(x) for x in labels), default=0) * CHAR_PX + 14, 210)
    bar_h, gap, top = 18, 8, 34
    h = top + n * (bar_h + gap) + 8
    vmax = max([v for v in values if v is not None] + [1])
    plot_w = W - lab_w - 90
    ink, ink2, grid, axis = (_c(theme, k) for k in ("ink", "ink2", "grid", "axis"))
    out = [_open(theme, h, title, desc or f"{title}: " + "; ".join(f"{a} {fmt(b)}" for a, b in zip(labels, values))),
           f'<text x="0" y="16" font-size="13" font-weight="600" fill="{ink}">{escape(title)}</text>']
    for t in (0.25, 0.5, 0.75, 1.0):  # hairline grid
        gx = lab_w + plot_w * t
        out.append(f'<line x1="{gx:.1f}" y1="{top - 6}" x2="{gx:.1f}" y2="{h - 8}" stroke="{grid}" stroke-width="1"/>')
    for i, (lab, v) in enumerate(zip(labels, values)):
        y = top + i * (bar_h + gap)
        w = 0 if v is None else plot_w * (float(v) / vmax)
        fill = _c(theme, f"o{min(i, 3) + 1}") if ramp else _c(theme, "s1")
        out.append(f'<text x="{lab_w - 8}" y="{y + 13}" font-size="12" text-anchor="end" fill="{ink2}">{escape(_clip(lab, int((lab_w - 14) / CHAR_PX)))}</text>')
        out.append(_rbar(lab_w, y, w, bar_h, fill, f"{lab}: {fmt(v)}"))
        out.append(f'<text x="{lab_w + w + 6:.1f}" y="{y + 13}" font-size="12" fill="{ink}">{escape(fmt(v))}</text>')
    out.append(f'<line x1="{lab_w}" y1="{top - 6}" x2="{lab_w}" y2="{h - 8}" stroke="{axis}" stroke-width="1"/>')  # baseline
    return _finish("".join(out) + "</svg>", theme)


def columns(title: str, categories: list[str], series: list[tuple[str, list]], theme: str = "auto", desc: str = "") -> str:
    """Grouped columns, up to two series in fixed slots 1 and 2, with a legend. Values live in the table beside the chart."""
    slots = ["s1", "s2"]
    assert len(series) <= 2
    n, k = len(categories), len(series)
    left, top, bottom = 34, 46, 34
    h = 250
    plot_h = h - top - bottom
    vmax = nice_max(max([float(v) for _, vals in series for v in vals if v is not None] + [1]))
    step = 1
    ink, ink2, grid, axis = (_c(theme, c) for c in ("ink", "ink2", "grid", "axis"))
    out = [_open(theme, h, title, desc or f"{title}: " + "; ".join(f"{c}: " + ", ".join(f"{s} {fmt_int(v[i])}" for s, v in series) for i, c in enumerate(categories))),
           f'<text x="0" y="16" font-size="13" font-weight="600" fill="{ink}">{escape(title)}</text>']
    lx = 0
    for (name, _), slot in zip(series, slots):  # legend (identity is never colour alone)
        out.append(f'<rect x="{lx}" y="26" width="10" height="10" rx="2" fill="{_c(theme, slot)}"/><text x="{lx + 15}" y="35" font-size="12" fill="{ink2}">{escape(name)}</text>')
        lx += 15 + len(name) * CHAR_PX + 18
    for t in (0, 0.5, 1.0):
        gy = top + plot_h * (1 - t)
        out.append(f'<line x1="{left}" y1="{gy:.1f}" x2="{W}" y2="{gy:.1f}" stroke="{axis if t == 0 else grid}" stroke-width="1"/>')
        out.append(f'<text x="{left - 6}" y="{gy + 4:.1f}" font-size="11" text-anchor="end" fill="{ink2}">{vmax * t:g}</text>')
    slot_w = (W - left) / max(n, 1)
    bw = min(16, (slot_w - 6) / k - 2)
    for i, cat in enumerate(categories):
        cx = left + slot_w * i + slot_w / 2
        for j, ((name, vals), slot) in enumerate(zip(series, slots)):
            v = vals[i]
            bh = 0 if v is None else plot_h * float(v) / vmax
            x = cx - (k * bw + (k - 1) * 2) / 2 + j * (bw + 2)  # 2px surface gap between bars
            y = top + plot_h - bh
            r = min(4, bw / 2, bh)
            if bh > 0:
                d = f"M{x:.1f},{top + plot_h:.1f} V{y + r:.1f} A{r},{r} 0 0 1 {x + r:.1f},{y:.1f} H{x + bw - r:.1f} A{r},{r} 0 0 1 {x + bw:.1f},{y + r:.1f} V{top + plot_h:.1f} Z"
                out.append(f'<path d="{d}" fill="{_c(theme, slot)}"><title>{escape(cat)} - {escape(name)}: {fmt_int(v)}</title></path>')
        if n <= 14 or i % step == 0:
            out.append(f'<text x="{cx:.1f}" y="{h - 14}" font-size="11" text-anchor="middle" fill="{ink2}">{escape(cat)}</text>')
    return _finish("".join(out) + "</svg>", theme)


def line(title: str, categories: list[str], values: list, fmt=fmt_pct, theme: str = "auto", desc: str = "") -> str:
    """One series over time: a 2px line, 8px end marker with a surface ring, the last value labelled directly."""
    n = len(categories)
    left, top, bottom, right = 40, 34, 34, 70
    h = 230
    plot_h, plot_w = h - top - bottom, W - left - right
    vals = [float(v) if v is not None else None for v in values]
    vmax = nice_max(max([v for v in vals if v is not None] + [1.0]))
    ink, ink2, grid, axis, s1, surf = (_c(theme, c) for c in ("ink", "ink2", "grid", "axis", "s1", "surface"))
    pts = [(left + (plot_w * i / max(n - 1, 1)), top + plot_h * (1 - (v / vmax if v is not None else 0))) for i, v in enumerate(vals)]
    out = [_open(theme, h, title, desc or f"{title}: " + "; ".join(f"{c} {fmt(v)}" for c, v in zip(categories, values))),
           f'<text x="0" y="16" font-size="13" font-weight="600" fill="{ink}">{escape(title)}</text>']
    for t in (0, 0.5, 1.0):
        gy = top + plot_h * (1 - t)
        out.append(f'<line x1="{left}" y1="{gy:.1f}" x2="{left + plot_w}" y2="{gy:.1f}" stroke="{axis if t == 0 else grid}" stroke-width="1"/>')
        out.append(f'<text x="{left - 6}" y="{gy + 4:.1f}" font-size="11" text-anchor="end" fill="{ink2}">{vmax * t:g}</text>')
    out.append(f'<polyline fill="none" stroke="{s1}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" points="' + " ".join(f"{x:.1f},{y:.1f}" for x, y in pts) + '"/>')
    for (x, y), c, v in zip(pts, categories, values):  # large invisible hit targets carry the hover title
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="9" fill="none" pointer-events="all"><title>{escape(c)}: {escape(fmt(v))}</title></circle>')
    if pts:
        x, y = pts[-1]
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{s1}" stroke="{surf}" stroke-width="2"/>')
        out.append(f'<text x="{x + 10:.1f}" y="{y + 4:.1f}" font-size="12" fill="{ink}">{escape(fmt(values[-1]))}</text>')
    for i, c in enumerate(categories):
        if n <= 8 or i % 2 == 0 or i == n - 1:
            out.append(f'<text x="{pts[i][0]:.1f}" y="{h - 14}" font-size="11" text-anchor="middle" fill="{ink2}">{escape(c)}</text>')
    return _finish("".join(out) + "</svg>", theme)
