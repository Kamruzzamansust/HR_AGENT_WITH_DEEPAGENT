"""Monthly HR report (HTML and PDF). Every number comes from guarded queries on the analytics views: aggregates only, no write paths.

Sections depend on the caller's role: the base report for HR roles, plus payroll for HR manager and payroll officer, plus gender-by-department
for the HR manager. The variant is part of the file name, and a file can only be downloaded by a caller who may see every section in it.
"""
import re
from calendar import month_name
from datetime import date, datetime
from pathlib import Path

import pymupdf
from jinja2 import Environment, FileSystemLoader, select_autoescape

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, rbac
from hr_agent.core.config import settings
from hr_agent.core.errors import Invalid, NotFound
from hr_agent.modules.analytics import charts, service
from hr_agent.modules.analytics.catalog import MIN_GROUP
from hr_agent.modules.audit import service as audit

_MONTH = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")
_FILE = re.compile(r"^monthly_(\d{4}-\d{2})_(base|pay|div|pay-div)\.(html|pdf)$")
_env = Environment(loader=FileSystemLoader(Path(__file__).parent / "templates"), autoescape=select_autoescape(["html", "j2"]))
_DARK_CSS = ("<style>@media (prefers-color-scheme: dark){body{background:#191919;color:#efefef}th,.sub,.note,.kpi .l,.kpi .d{color:#9c9c9c}"
             "th{border-bottom-color:#474747}td{border-bottom-color:#303030}}</style>")


def sections_for(ctx: HRRequestContext) -> set[str]:
    rbac.authorize(ctx, "report.monthly")
    perms = rbac.PERMISSIONS.get(ctx.role, set())
    return {"base"} | ({"pay"} if "analytics.payroll" in perms else set()) | ({"div"} if "analytics.demographics" in perms else set())


def variant_of(sections: set[str]) -> str:
    extra = [x for x in ("pay", "div") if x in sections]  # canonical order, matches the download file pattern
    return "-".join(extra) if extra else "base"


def parse_month(month: str | None) -> tuple[int, int]:
    """'YYYY-MM'; default is the last full month. Future months are refused."""
    today = clock.today()
    if not month:
        y, m = (today.year, today.month - 1) if today.month > 1 else (today.year - 1, 12)
        return y, m
    mt = _MONTH.match(month.strip())
    if not mt:
        raise Invalid("Month must look like 2026-10.")
    y, m = int(mt.group(1)), int(mt.group(2))
    if (y, m) > (today.year, today.month):
        raise Invalid("That month is in the future.")
    if y < 2025:
        raise Invalid("No data before 2025.")
    return y, m


def _add_months(d: date, n: int) -> date:
    i = d.year * 12 + d.month - 1 + n
    return date(i // 12, i % 12 + 1, 1)


async def _q(ctx, sql: str) -> list[dict]:
    r = await service.run_sql(ctx, sql)
    return [dict(zip(r["columns"], row)) for row in r["rows"]]


def _n(v):
    return charts.fmt_int(v) if v is not None else "-"


def _short(d: str) -> str:
    return datetime.fromisoformat(d).strftime("%b %y")


async def collect(ctx: HRRequestContext, year: int, month: int, sections: set[str]) -> dict:
    first = date(year, month, 1)
    back12, back5 = _add_months(first, -11).isoformat(), _add_months(first, -5).isoformat()
    d = {"first": first}
    d["headcount"] = await _q(ctx, "select department, headcount, on_probation from v_headcount order by headcount desc")
    d["movement"] = await _q(ctx, f"select month, headcount_start, joiners, leavers, attrition_rate_pct from v_attrition_monthly where month >= date '{back12}' and month <= date '{first.isoformat()}' order by month")
    d["late_trend"] = await _q(ctx, f"select month, round(100.0 * sum(late_days) / nullif(sum(days_worked), 0), 2) as late_rate_pct, sum(overtime_hours) as overtime_hours from v_attendance_summary "
                                    f"where month >= date '{back5}' and month <= date '{first.isoformat()}' group by month order by month")
    d["attendance"] = await _q(ctx, f"select department, employees, days_worked, late_days, absent_days, missing_checkout_days, overtime_hours, late_rate_pct from v_attendance_summary "
                                    f"where month = date '{first.isoformat()}' order by late_rate_pct desc")
    d["leave"] = await _q(ctx, f"select leave_type, sum(days_entitled) as days_entitled, sum(days_used) as days_used, sum(days_pending_or_upcoming) as pending, "
                               f"round(100.0 * sum(days_used) / nullif(sum(days_entitled), 0), 2) as utilisation_pct from v_leave_utilisation where year = {year} group by leave_type order by 5 desc")
    d["recruitment"] = await _q(ctx, "select vacancy_code, vacancy_title, vacancy_status, applications, applied, shortlisted, interview, offered, rejected, screened, avg_match_score "
                                     "from v_recruitment_funnel order by vacancy_code")
    d["payroll"] = (await _q(ctx, f"select department, employees, total_gross, avg_net_pay, total_overtime_pay, total_tax, run_status from v_payroll_dept_aggregates "
                                  f"where year = {year} and month = {month} order by total_gross desc")) if "pay" in sections else None
    d["diversity"] = (await _q(ctx, "select department, gender, headcount from v_gender_headcount order by department, gender")) if "div" in sections else None
    return d


def _kpis(d: dict) -> tuple[list[dict], list[str]]:
    cur = d["movement"][-1] if d["movement"] else {}
    start, joiners, leavers = cur.get("headcount_start"), cur.get("joiners"), cur.get("leavers")
    end = None if start is None else start + (joiners or 0) - (leavers or 0)
    lt = d["late_trend"]
    late, late_prev = (lt[-1]["late_rate_pct"] if lt else None), (lt[-2]["late_rate_pct"] if len(lt) > 1 else None)
    ot = lt[-1]["overtime_hours"] if lt else None
    rec = d["recruitment"]
    open_v = [r for r in rec if r["vacancy_status"] == "open"]
    apps, screened = sum(r["applications"] for r in rec), sum(r["screened"] for r in rec)
    kpis = [
        {"label": "Headcount, end of month", "value": _n(end), "note": f"{_n(start)} at start"},
        {"label": "Joiners / leavers", "value": f"{_n(joiners)} / {_n(leavers)}", "note": f"attrition {charts.fmt_pct(cur.get('attrition_rate_pct'))} this month"},
        {"label": "Late arrivals", "value": charts.fmt_pct(late), "note": "of days worked" + ("" if late_prev is None else f", {charts.fmt_pct(late_prev)} last month")},
        {"label": "Overtime hours", "value": _n(ot), "note": "company total"},
        {"label": "Open vacancies", "value": _n(len(open_v)), "note": f"{_n(apps)} applications, {_n(screened)} screened"},
    ]
    notes = [f"Headcount ended the month at {_n(end)} ({_n(joiners)} joined, {_n(leavers)} left; monthly attrition {charts.fmt_pct(cur.get('attrition_rate_pct'))})."]
    if late is not None:
        trend = "" if late_prev is None else (" (unchanged)" if late == late_prev else f", {'up' if late > late_prev else 'down'} from {charts.fmt_pct(late_prev)} last month")
        notes.append(f"Late arrivals were {charts.fmt_pct(late)} of days worked{trend}.")
    if d["attendance"]:
        worst = max(d["attendance"], key=lambda r: r["late_rate_pct"] or 0)
        notes.append(f"Highest late rate: {worst['department']} at {charts.fmt_pct(worst['late_rate_pct'])}.")
    if d["payroll"]:
        tot = sum(r["total_gross"] or 0 for r in d["payroll"])
        kpis.append({"label": "Payroll gross (listed departments)", "value": charts.fmt_money(tot), "note": f"run status: {d['payroll'][0]['run_status']}"})
        notes.append(f"Payroll gross for the departments listed: {charts.fmt_money(tot)} across {_n(sum(r['employees'] for r in d['payroll']))} staff. Staff without a department and departments under {MIN_GROUP} are not included.")
    return kpis, notes


def _render_charts(d: dict, theme: str, as_img: bool, assets: dict) -> dict:
    def put(name: str, svg: str) -> str:
        if not as_img:
            return svg
        assets[f"{name}.svg"] = svg.encode()
        return f'<img src="{name}.svg" width="500"/>'

    hc = d["headcount"]
    out = {"headcount": put("headcount", charts.hbar("Headcount by department", [r["department"] for r in hc], [r["headcount"] for r in hc], theme=theme))}
    mv = d["movement"]
    cats = [_short(r["month"]) for r in mv]
    out["movement"] = put("movement", charts.columns("Joiners and leavers per month", cats, [("Joiners", [r["joiners"] for r in mv]), ("Leavers", [r["leavers"] for r in mv])], theme=theme))
    lt = d["late_trend"]
    out["late_trend"] = put("late_trend", charts.line("Late arrivals, % of days worked", [_short(r["month"]) for r in lt], [r["late_rate_pct"] for r in lt], theme=theme))
    at = d["attendance"]
    out["late_dept"] = put("late_dept", charts.hbar("Late rate by department", [r["department"] for r in at], [r["late_rate_pct"] for r in at], fmt=charts.fmt_pct, theme=theme))
    lv = d["leave"]
    out["leave"] = put("leave", charts.hbar("Leave days used by type", [r["leave_type"] for r in lv], [r["days_used"] for r in lv], theme=theme))
    rec = d["recruitment"]
    stages = [("Applied", "applied"), ("Shortlisted", "shortlisted"), ("Interview", "interview"), ("Offered", "offered")]
    out["funnel"] = put("funnel", charts.hbar("Applications by current stage, all vacancies", [s for s, _ in stages], [sum(r[k] for r in rec) for _, k in stages], theme=theme, ramp=True))
    if d["payroll"]:
        pr = d["payroll"]
        out["payroll"] = put("payroll", charts.hbar("Total gross pay by department", [r["department"] for r in pr], [r["total_gross"] for r in pr], fmt=charts.fmt_money, theme=theme))
    return out


def _context(d: dict, year: int, month: int, sections: set[str], theme: str, as_img: bool, assets: dict) -> dict:
    kpis, highlights = _kpis(d)
    f = charts.fmt_int
    dv = None
    if d["diversity"] is not None:
        by: dict[str, dict] = {}
        for r in d["diversity"]:
            by.setdefault(r["department"], {"department": r["department"], "female": "-", "male": "-"})[r["gender"]] = f(r["headcount"])
        dv = list(by.values())
    pay = d["payroll"]
    return {
        "title": f"Monthly HR report: {month_name[month]} {year}", "month_label": f"{month_name[month]} {year}", "year": year, "min_group": MIN_GROUP,
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"), "sections": sorted(sections), "kpis": kpis, "highlights": highlights,
        "headcount": [{"department": r["department"], "headcount": f(r["headcount"]), "on_probation": f(r["on_probation"])} for r in d["headcount"]],
        "movement": [{"month": _short(r["month"]), "start": f(r["headcount_start"]), "joiners": f(r["joiners"]), "leavers": f(r["leavers"]), "rate": charts.fmt_pct(r["attrition_rate_pct"])} for r in d["movement"]],
        "attendance": [{"department": r["department"], "employees": f(r["employees"]), "days_worked": f(r["days_worked"]), "late_days": f(r["late_days"]), "late_rate": charts.fmt_pct(r["late_rate_pct"]),
                        "absent_days": f(r["absent_days"]), "missing": f(r["missing_checkout_days"]), "overtime": f(r["overtime_hours"])} for r in d["attendance"]],
        "leave": [{"leave_type": r["leave_type"], "entitled": f(r["days_entitled"]), "used": f(r["days_used"]), "pending": f(r["pending"]), "pct": charts.fmt_pct(r["utilisation_pct"])} for r in d["leave"]],
        "recruitment": [{"vacancy": f"{r['vacancy_code']} {r['vacancy_title']}", "status": r["vacancy_status"], "applications": f(r["applications"]), "applied": f(r["applied"]), "shortlisted": f(r["shortlisted"]),
                         "interview": f(r["interview"]), "offered": f(r["offered"]), "rejected": f(r["rejected"]), "score": "-" if r["avg_match_score"] is None else f"{r['avg_match_score']:.1f}"} for r in d["recruitment"]],
        "payroll": None if pay is None else [{"department": r["department"], "employees": f(r["employees"]), "gross": charts.fmt_money(r["total_gross"]), "net": charts.fmt_money(r["avg_net_pay"]),
                                              "overtime": charts.fmt_money(r["total_overtime_pay"]), "tax": charts.fmt_money(r["total_tax"])} for r in pay],
        "payroll_status": pay[0]["run_status"] if pay else "", "diversity": dv,
        "charts": _render_charts(d, theme, as_img, assets), "extra_css": _DARK_CSS if not as_img else "",
    }


def _html_to_pdf(html: str, assets: dict, path: Path) -> None:
    archive = pymupdf.Archive()
    for name, data in assets.items():
        archive.add(data, name)
    story = pymupdf.Story(html=html, archive=archive)
    raw = path.with_suffix(".raw.pdf")
    writer = pymupdf.DocumentWriter(str(raw))
    page = pymupdf.paper_rect("a4")
    more = 1
    while more:
        dev = writer.begin_page(page)
        more, _ = story.place(page + (40, 40, -40, -40))
        story.draw(dev)
        writer.end_page()
    writer.close()
    doc = pymupdf.open(raw)  # Story embeds whole fonts uncompressed (5 MB); subset and compress them (about 170 KB)
    try:
        doc.subset_fonts()
    except Exception:  # fontTools missing or a font that cannot be subset: still compress
        pass
    doc.save(path, garbage=4, deflate=True, deflate_fonts=True)
    doc.close()
    raw.unlink()


async def generate(ctx: HRRequestContext, month: str | None = None) -> dict:
    """Build the report for `month` ('YYYY-MM', default last full month) for this caller's sections. Overwrites the same month and variant."""
    sections = sections_for(ctx)
    year, mon = parse_month(month)
    data = await collect(ctx, year, mon, sections)
    tpl = _env.get_template("monthly.html.j2")
    html = tpl.render(**_context(data, year, mon, sections, "auto", False, {}))
    assets: dict = {}
    pdf_html = tpl.render(**_context(data, year, mon, sections, "light", True, assets))
    out = Path(settings.REPORTS_DIR)
    out.mkdir(parents=True, exist_ok=True)
    stem = f"monthly_{year}-{mon:02d}_{variant_of(sections)}"
    (out / f"{stem}.html").write_text(html, encoding="utf-8")
    _html_to_pdf(pdf_html, assets, out / f"{stem}.pdf")
    kpis, highlights = _kpis(data)
    await audit.record(ctx, "report.monthly", target=stem, meta={"sections": sorted(sections)})
    return {"month": f"{year}-{mon:02d}", "variant": variant_of(sections), "sections": sorted(sections), "files": {"html": f"{stem}.html", "pdf": f"{stem}.pdf"},
            "links": {"html": f"/api/v1/reports/monthly/{stem}.html", "pdf": f"/api/v1/reports/monthly/{stem}.pdf"},
            "headline": {k["label"]: k["value"] for k in kpis}, "highlights": highlights}


async def open_file(ctx: HRRequestContext, name: str) -> tuple[Path, str]:
    """Resolve a report file for download. The name is validated (no paths), and the caller must be allowed every section in it."""
    mt = _FILE.match(name or "")
    if not mt:
        raise NotFound("Report not found")
    needed = set() if mt.group(2) == "base" else set(mt.group(2).split("-"))
    if not needed <= sections_for(ctx):
        raise NotFound("Report not found")  # do not reveal that a payroll or diversity variant exists
    path = Path(settings.REPORTS_DIR) / name
    if not path.is_file():
        raise NotFound("Report not found")
    await audit.record(ctx, "report.download", target=name)
    return path, ("application/pdf" if mt.group(3) == "pdf" else "text/html; charset=utf-8")
