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


def split_gross(gross: int) -> tuple[int, int, int, int]:
    """Basic, house rent, medical, conveyance (60 / 30 / 5 percent and the remainder)."""
    basic, house, medical = round(gross * 0.6), round(gross * 0.3), round(gross * 0.05)
    return basic, house, medical, gross - basic - house - medical


def overtime_pay(gross: int, minutes: int) -> int:
    return round(minutes / 60 * (split_gross(gross)[0] / MONTHLY_WORK_HOURS) * OVERTIME_MULTIPLIER)


def absence_deduction(gross: int, days_unpaid: int) -> int:
    return round(gross / DAYS_IN_PAY_MONTH * days_unpaid)


def monthly_tax(gross: int) -> int:
    annual = gross * 12
    return round((annual - TAX_FREE_ANNUAL) * TAX_RATE / 12) if annual > TAX_FREE_ANNUAL else 0


def net_pay(gross: int, overtime: int, absence: int, tax: int, other: int = 0) -> int:
    return gross + overtime - absence - tax - other
