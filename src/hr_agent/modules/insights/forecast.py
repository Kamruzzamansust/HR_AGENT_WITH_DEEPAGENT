"""Headcount and attrition forecast. Company-wide only (a department of under 5 people is never forecast) and built from the guarded `v_attrition_monthly` view.

Method, kept simple on purpose because there are few leavers: joiners and leavers per month are modelled as their recent average; the headcount path adds the expected joiners and
subtracts the expected leavers; the range is 1.96 standard deviations of the monthly net change, growing with the square root of the number of months ahead. Every forecast
carries a backtest (the same method run on data that ended three months earlier, compared with what really happened) so a reader can see how far to trust it.
It is a planning range for HR, not a prediction about any person.
"""
import math
import statistics
from datetime import date

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, rbac
from hr_agent.core.errors import Invalid
from hr_agent.modules.analytics import service as analytics

HISTORY = 12  # complete months used to estimate joiners and leavers
MAX_HORIZON = 12
BACKTEST_MONTHS = 3
MIN_MONTHS = 6


def _add_months(d: date, n: int) -> date:
    y, m = divmod(d.year * 12 + d.month - 1 + n, 12)
    return date(y, m + 1, 1)


def project(start_headcount: int, joiners: list[int], leavers: list[int], horizon: int) -> list[dict]:
    """Expected path for the next `horizon` months from the recent monthly joiners and leavers."""
    j, l_ = statistics.fmean(joiners), statistics.fmean(leavers)
    net = [a - b for a, b in zip(joiners, leavers)]
    sd = statistics.pstdev(net) if len(net) > 1 else 0.0
    out, h = [], float(start_headcount)
    for k in range(1, horizon + 1):
        h += j - l_
        band = 1.96 * sd * math.sqrt(k)
        out.append({"k": k, "headcount": round(h), "low": round(h - band), "high": round(h + band), "joiners": round(j, 1), "leavers": round(l_, 1)})
    return out


def backtest(series: list[tuple[date, int, int, int]], hold: int = BACKTEST_MONTHS) -> dict | None:
    """Forecast the last `hold` complete months from the data before them and compare. series rows: (month, headcount_start, joiners, leavers), oldest first."""
    if len(series) < MIN_MONTHS + hold:
        return None
    train, test = series[:-hold], series[-hold:]
    window = train[-HISTORY:]
    pred = project(train[-1][1] + train[-1][2] - train[-1][3], [r[2] for r in window], [r[3] for r in window], hold)
    errors = [abs(p["headcount"] - t[1] - t[2] + t[3]) for p, t in zip(pred, test)]  # actual headcount at the END of each held-out month
    inside = sum(1 for p, t in zip(pred, test) if p["low"] <= t[1] + t[2] - t[3] <= p["high"])
    return {"months_held_out": hold, "mean_abs_error_headcount": round(statistics.fmean(errors), 1), "actual_inside_range": f"{inside} of {hold}"}


async def forecast_headcount(ctx: HRRequestContext, months: int = 6, *, audited: bool = True) -> dict:
    rbac.authorize(ctx, "forecast.read")
    if not 1 <= months <= MAX_HORIZON:
        raise Invalid(f"months must be between 1 and {MAX_HORIZON}")
    first_of_month = clock.today().replace(day=1)
    res = await analytics.run_sql(ctx, "select month, headcount_start, joiners, leavers from v_attrition_monthly order by month", audited=audited)
    series = [(date.fromisoformat(m), h, j, l_) for m, h, j, l_ in res["rows"] if date.fromisoformat(m) < first_of_month]  # the current month is not complete yet
    if len(series) < MIN_MONTHS:
        raise Invalid(f"Not enough history to forecast: {len(series)} complete months, at least {MIN_MONTHS} needed.")
    window = series[-HISTORY:]
    last = series[-1]
    path = project(last[1] + last[2] - last[3], [r[2] for r in window], [r[3] for r in window], months)
    for p in path:
        p["month"] = _add_months(last[0], p.pop("k")).isoformat()[:7]
    expected_leavers = sum(p["leavers"] for p in path)
    return {"method": "recent monthly average of joiners and leavers over the last 12 complete months; range = 1.96 standard deviations, widening with the square root of the months ahead",
            "based_on_months": len(window), "as_of": f"{last[0].isoformat()[:7]} (last complete month)", "headcount_now": last[1] + last[2] - last[3], "forecast": path,
            "expected_leavers_in_period": round(expected_leavers, 1), "replacement_hires_to_hold_headcount": math.ceil(expected_leavers),
            "backtest": backtest(series), "caveat": "Few people leave each month, so the range is wide. This is a planning aid for HR, not a prediction about any person."}
