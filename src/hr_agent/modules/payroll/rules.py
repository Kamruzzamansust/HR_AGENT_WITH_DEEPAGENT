"""Pay rules as data and small pure functions, so every number can be recomputed and tested.

FICTIONAL RULES for the demo company: the overtime multiplier, the tax-free band and the tax rate are placeholders. Before real use, Finance must approve them and
HR/legal must confirm they meet the Bangladesh Labour Act and the income-tax rules, and `RULES_VERSION` must change when they do (each payroll run records the version).
"""
RULES_VERSION = "FICTIONAL-2026.1"

OVERTIME_MULTIPLIER = 2          # times the hourly basic rate
MONTHLY_WORK_HOURS = 208         # hourly basic = basic / 208
DAYS_IN_PAY_MONTH = 30           # one day's pay = gross / 30
TAX_FREE_ANNUAL = 350_000        # BDT; simplified, not the real slab table
TAX_RATE = 0.05


def split_gross(gross: int, structure=None) -> tuple[int, int, int, int]:
    """Basic, house rent, medical, conveyance under the company's salary structure (`policy.SalaryStructure`; None = 60 / 30 / 5 / the rest).
    Fixed allowances: basic = (gross - medical - conveyance) / (1 + house rent % of basic). The parts always add up to the gross."""
    if structure is not None and structure.method == "fixed_allowances":
        fixed = structure.fixed_medical + structure.fixed_conveyance
        basic = max(round((gross - fixed) / (1 + structure.house_rent_percent_of_basic / 100)), 0)
        medical = min(structure.fixed_medical, gross - basic)
        house = min(round(basic * structure.house_rent_percent_of_basic / 100), gross - basic - medical)
        return basic, house, medical, gross - basic - house - medical
    b, h, m = (structure.basic_percent, structure.house_rent_percent, structure.medical_percent) if structure is not None else (60, 30, 5)
    basic, house, medical = round(gross * b / 100), round(gross * h / 100), round(gross * m / 100)
    return basic, house, medical, gross - basic - house - medical


def overtime_pay(gross: int, minutes: int, structure=None) -> int:
    return round(minutes / 60 * (split_gross(gross, structure)[0] / MONTHLY_WORK_HOURS) * OVERTIME_MULTIPLIER)


def absence_deduction(gross: int, days_unpaid: float) -> int:
    return round(gross / DAYS_IN_PAY_MONTH * days_unpaid)


def monthly_tax(gross: int) -> int:
    annual = gross * 12
    return round((annual - TAX_FREE_ANNUAL) * TAX_RATE / 12) if annual > TAX_FREE_ANNUAL else 0


def net_pay(gross: int, overtime: int, absence: int, tax: int, other: int = 0, additions: int = 0, pf_employee: int = 0) -> int:
    return gross + overtime + additions - absence - tax - pf_employee - other


def percent_of(amount: int, percent: float) -> int:
    return round(amount * percent / 100)


def completed_years(start, end) -> int:
    return end.year - start.year - ((end.month, end.day) < (start.month, start.day))


def service_years(start, end, count_part_year_over_months: int | None = None) -> int:
    """Completed years; with `count_part_year_over_months`, a part year longer than that many months counts as a whole year."""
    years = completed_years(start, end)
    if count_part_year_over_months:
        months = (end.year - start.year) * 12 + end.month - start.month - (end.day < start.day) - years * 12
        years += months > count_part_year_over_months
    return years


def gratuity(base: int, years: int, tiers: list) -> int:
    """Months of the base per year; the highest tier the person has reached applies to all their years."""
    reached = [t for t in tiers if years >= t.from_years]
    return round(base * max(reached, key=lambda t: t.from_years).months_per_year * years) if reached and years > 0 else 0


def fiscal_year(year: int, month: int) -> str:
    """Bangladesh's income year runs July to June: July 2026 to June 2027 is '2026-27'."""
    start = year if month >= 7 else year - 1
    return f"{start}-{(start + 1) % 100:02d}"


def fiscal_months(code: str) -> list[tuple[int, int]]:
    """The (year, month) pairs of an income year, July first."""
    start = int(code[:4])
    if len(code) != 7 or code[4] != "-" or int(code[5:]) != (start + 1) % 100:
        raise ValueError("An income year is written like 2026-27.")
    return [(start, m) for m in range(7, 13)] + [(start + 1, m) for m in range(1, 7)]


# Paid with salary but not income: claim reimbursements and loan money (`adjustments.NON_TAXABLE`). Records keep them inside `additions`
# (and so inside the run's hash), so taxable income subtracts the month's approved ones. Needs aliases `p` (payroll_records) and `u` (payroll_runs).
NON_TAXABLE = ("reimbursement", "loan_disbursement")
UNTAXED_SQL = ("(select coalesce(sum(a.amount),0)::int from hr.payroll_adjustments a where a.employee_id=p.employee_id and a.year=u.year "
               f"and a.month=u.month and a.status='approved' and a.kind in ({', '.join(repr(k) for k in NON_TAXABLE)}))")
TAXABLE_SQL = f"(p.gross + p.overtime_pay + p.additions - {UNTAXED_SQL} - p.absence_deduction)"
