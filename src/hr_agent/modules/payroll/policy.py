"""The company's pay policy: its salary structure, which benefits it offers and how each is worked out. Every company differs (this product is sold
to many), so every formula is data: a base (basic or gross) and an amount in months or percent. Nothing is offered until the HR manager turns it on.

- Salary structure: how a gross splits into basic, house rent, medical and conveyance. Either percentages of gross, or fixed allowances with
  house rent as a percent of basic (basic = (gross - fixed allowances) / (1 + house rent %), the minimum-wage style).
- Provident fund: a percent of the base deducted each month, and the company's share. A leaver takes their own share (and its returns),
  and the company's share once they have served the vesting years. Yearly fund returns are credited in `fund.py`.
- Gratuity: paid at exit, months of the last base per completed year (a month is 30 days, so 30 days = 1, 45 days = 1.5, 14 days = 14/30);
  the tier the person reaches applies to all their years (for example 1 month a year, 1.5 from 10 years). A part year longer than
  `count_part_year_over_months` counts as a year. `by_separation` gives a separation type its own scale (for example resignation: nothing
  under 5 years, 14 days a year from 5, 30 days from 10); other types use `tiers`, and `not_for` types get nothing. The monthly provision
  uses `tiers` (people assumed to leave normally).
- Festival, performance and profit bonus: months of the base (performance by final review rating); profit bonus may instead share a pool
  equally. The payroll screen works the amounts out and sends them as an adjustment request.
- Separation pay: months of the base by how the person left (for example 2 months for a termination).
- Claims: expense and medical claims with policy limits, paid with salary (`modules/benefits`). Loans: interest-free, repaid from salary (`loans.py`).
- Adjustments above `adjustment_approval_above` (per person) need the HR manager's approval; smaller ones count at once.

Only the HR manager changes the policy. Each change is a new version (the old ones stay); runs and settlements record the version they used.
The numbers are the company's decision: HR/legal confirm them against the Bangladesh Labour Act before real use. `PRESETS` are starting points only.
"""
from typing import Literal

from pydantic import BaseModel, Field, model_validator
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac
from hr_agent.core.errors import NotFound
from hr_agent.modules.audit.models import AuditEvent

SEPARATIONS = ("resignation", "termination", "dismissal", "retirement", "death", "contract_end")
Base = Literal["basic", "gross"]


class SalaryStructure(BaseModel):
    method: Literal["percent_of_gross", "fixed_allowances"] = "percent_of_gross"
    basic_percent: float = Field(60, gt=0, le=100)  # percent_of_gross
    house_rent_percent: float = Field(30, ge=0, le=100)
    medical_percent: float = Field(5, ge=0, le=100)  # conveyance is the rest
    house_rent_percent_of_basic: float = Field(50, ge=0, le=200)  # fixed_allowances
    fixed_medical: int = Field(750, ge=0)
    fixed_conveyance: int = Field(1700, ge=0)  # transport and food

    @model_validator(mode="after")
    def _adds_up(self):
        if self.method == "percent_of_gross" and self.basic_percent + self.house_rent_percent + self.medical_percent > 100:
            raise ValueError("Basic, house rent and medical cannot be more than 100% of gross.")
        return self


class ProvidentFund(BaseModel):
    enabled: bool = False
    base: Base = "basic"
    employee_percent: float = Field(10, ge=0, le=20)
    employer_percent: float = Field(10, ge=0, le=20)
    employer_share_vests_after_years: int = Field(3, ge=0, le=10)
    members: Literal["all", "confirmed"] = "confirmed"  # confirmed = not on probation


class GratuityTier(BaseModel):
    from_years: int = Field(ge=0, le=40)
    months_per_year: float = Field(gt=0, le=6)


class Gratuity(BaseModel):
    enabled: bool = False
    base: Base = "basic"
    tiers: list[GratuityTier] = Field(default_factory=lambda: [GratuityTier(from_years=0, months_per_year=1)], min_length=1, max_length=5)
    min_service_years: int = Field(1, ge=0, le=10)
    count_part_year_over_months: int | None = Field(None, ge=1, le=11)  # e.g. 6: a part year longer than 6 months counts as a year
    not_for: list[Literal[SEPARATIONS]] = ["dismissal"]  # type: ignore[valid-type]
    by_separation: dict[Literal[SEPARATIONS], list[GratuityTier]] = {}  # type: ignore[valid-type]  # a type's own scale; others use `tiers`

    def tiers_for(self, separation: str | None) -> list[GratuityTier]:
        return self.by_separation.get(separation) or self.tiers


class FestivalBonus(BaseModel):
    enabled: bool = False
    base: Base = "basic"
    months: float = Field(1, gt=0, le=3)  # per festival
    min_service_months: int = Field(0, ge=0, le=24)


class PerformanceBonus(BaseModel):
    enabled: bool = False
    base: Base = "basic"
    months_by_rating: dict[Literal["1", "2", "3", "4", "5"], float] = {"5": 2, "4": 1.5, "3": 1}  # final review rating; missing = none


class ProfitBonus(BaseModel):
    enabled: bool = False
    method: Literal["months_of_base", "equal_share_of_pool"] = "months_of_base"
    base: Base = "basic"
    months: float = Field(1, gt=0, le=12)
    min_service_months: int = Field(0, ge=0, le=24)


FileField = Literal["employee_code", "account_name", "account_number", "routing_number", "wallet_provider", "wallet_number", "amount", "reference"]


class FileColumn(BaseModel):
    header: str = Field(min_length=1, max_length=40, pattern=r"^[A-Za-z0-9 _./()#-]+$")
    field: FileField


class PaymentFiles(BaseModel):
    """Column layout of the salary payment files. Each bank asks for its own format, so the company sets it; the defaults follow the usual
    BEFTN fields (9-digit branch routing number, account number and name, amount)."""
    delimiter: Literal[",", ";", "|", "tab"] = ","
    header_row: bool = True
    reference: str = Field("Salary {period}", min_length=1, max_length=40, pattern=r"^[A-Za-z0-9 _./(){}#-]+$")  # {period} becomes 2026-08
    bank_columns: list[FileColumn] = Field(default_factory=lambda: [
        FileColumn(header="Routing Number", field="routing_number"), FileColumn(header="Account Number", field="account_number"),
        FileColumn(header="Account Name", field="account_name"), FileColumn(header="Amount", field="amount"), FileColumn(header="Reference", field="reference"),
        FileColumn(header="Employee Code", field="employee_code")], min_length=2, max_length=12)
    wallet_columns: list[FileColumn] = Field(default_factory=lambda: [
        FileColumn(header="Provider", field="wallet_provider"), FileColumn(header="Wallet Number", field="wallet_number"),
        FileColumn(header="Name", field="account_name"), FileColumn(header="Amount", field="amount"), FileColumn(header="Reference", field="reference"),
        FileColumn(header="Employee Code", field="employee_code")], min_length=2, max_length=12)

    @model_validator(mode="after")
    def _has_amount(self):
        for cols in (self.bank_columns, self.wallet_columns):
            if not any(c.field == "amount" for c in cols):
                raise ValueError("Each payment file needs an amount column.")
        return self


class JournalAccounts(BaseModel):
    """General-ledger account codes for the payroll journal; the company's chart of accounts decides them."""
    salary_expense: str = Field("5100", min_length=1, max_length=20)
    employer_pf_expense: str = Field("5110", min_length=1, max_length=20)
    net_pay_payable: str = Field("2100", min_length=1, max_length=20)
    tax_payable: str = Field("2110", min_length=1, max_length=20)
    pf_payable: str = Field("2120", min_length=1, max_length=20)
    other_deductions: str = Field("2130", min_length=1, max_length=20)
    reimbursement_expense: str = Field("5120", min_length=1, max_length=20)  # expense and medical claims
    staff_loans_receivable: str = Field("1150", min_length=1, max_length=20)  # loans paid out less instalments recovered
    benefit_premiums_payable: str = Field("2140", min_length=1, max_length=20)  # employees' share of insurance premiums, owed to the insurer
    gratuity_expense: str = Field("5130", min_length=1, max_length=20)  # the month's change in the gratuity provision
    gratuity_liability: str = Field("2150", min_length=1, max_length=20)


class Wppf(BaseModel):
    """Workers' Profit Participation Fund (Labour Act chapter XV) for companies that are covered: a percent of the year's net profit, split
    into the participation fund, the welfare fund and the government's welfare foundation fund. Part of the participation fund is paid in cash
    in equal shares to people with the minimum service; the rest is invested. HR/legal confirm every number against the current Act."""
    enabled: bool = False
    percent_of_profit: float = Field(5, gt=0, le=20)
    participation_percent: float = Field(80, ge=0, le=100)
    welfare_percent: float = Field(10, ge=0, le=100)
    foundation_percent: float = Field(10, ge=0, le=100)
    cash_percent_of_participation: float = Field(round(200 / 3, 2), ge=0, le=100)  # two-thirds in cash, one-third invested
    min_service_months: int = Field(9, ge=0, le=24)
    excluded_codes: list[str] = Field(default_factory=list, max_length=200)  # owners, partners and directors on the payroll

    @model_validator(mode="after")
    def _adds_up(self):
        if abs(self.participation_percent + self.welfare_percent + self.foundation_percent - 100) > 0.01:
            raise ValueError("The participation, welfare and foundation parts must add up to 100%.")
        self.excluded_codes = sorted({c.strip().upper() for c in self.excluded_codes if c.strip()})
        return self


class Overtime(BaseModel):
    """Overtime pay (S1). Off: nothing is paid for overtime. Eligible: designation level at or below `max_level` (1 staff ... 5 head of
    company). Hourly rate: the base (basic or gross) divided by `hours_per_month`, times `multiplier`. Caps: minutes per day and per
    week (0: no cap). With `requires_approval`, only overtime a manager approved is paid. HR/legal confirm against the Labour Act."""
    enabled: bool = False
    max_level: int = Field(2, ge=1, le=5)
    base: Base = "basic"
    multiplier: float = Field(2, ge=1, le=4)
    hours_per_month: int = Field(208, ge=100, le=300)
    daily_cap_minutes: int = Field(180, ge=0, le=720)
    weekly_cap_minutes: int = Field(720, ge=0, le=4000)
    requires_approval: bool = True


class LeaveEncashment(BaseModel):
    """Yearly leave encashment (S1). At the end of a leave year, unused days of `leave_type` above what carries forward may be paid,
    up to `max_days`, at the base (basic or gross) divided by `days_per_month` per day. Paid through payroll as an adjustment the HR
    manager approves. Off: those days are lost as before. HR/legal confirm against the Labour Act."""
    enabled: bool = False
    leave_type: str = Field("annual", min_length=1, max_length=20)
    max_days: int = Field(10, ge=0, le=60)
    base: Base = "basic"
    days_per_month: int = Field(30, ge=26, le=31)


class Claims(BaseModel):
    """Expense and medical claims (`modules/benefits`): paid with salary as a non-taxable reimbursement once approved."""
    enabled: bool = False
    hr_approval_above: int = Field(5_000, ge=0)  # BDT per claim; above this the HR manager approves after the line manager
    expense_max_per_claim: int = Field(20_000, ge=1, le=1_000_000)
    medical_yearly_cap: int = Field(30_000, ge=0, le=5_000_000)  # per employee and calendar year, shared with registered dependants
    claim_within_days: int = Field(60, ge=7, le=365)  # a claim must be made this soon after the money was spent


class Loans(BaseModel):
    """Staff loans and salary advances (`payroll/loans.py`): confirmed staff only, interest-free, repaid in equal monthly deductions."""
    enabled: bool = False
    max_multiple_of_basic: float = Field(3, gt=0, le=12)
    max_months: int = Field(12, ge=1, le=36)
    max_instalment_percent_of_gross: float = Field(25, gt=0, le=50)  # HR/legal confirm against the Labour Act limit on deductions from wages


class Policy(BaseModel):
    salary_structure: SalaryStructure = SalaryStructure()
    provident_fund: ProvidentFund = ProvidentFund()
    gratuity: Gratuity = Gratuity()
    festival_bonus: FestivalBonus = FestivalBonus()
    performance_bonus: PerformanceBonus = PerformanceBonus()
    profit_bonus: ProfitBonus = ProfitBonus()
    separation_pay_base: Base = "basic"
    separation_pay_months: dict[Literal[SEPARATIONS], float] = {}  # type: ignore[valid-type]  # missing = none
    adjustment_approval_above: int = Field(10_000, ge=0)  # BDT per person; 0 = every adjustment needs approval
    payment_files: PaymentFiles = PaymentFiles()
    journal_accounts: JournalAccounts = JournalAccounts()
    wppf: Wppf = Wppf()
    overtime: Overtime = Overtime()
    leave_encashment: LeaveEncashment = LeaveEncashment()
    claims: Claims = Claims()
    loans: Loans = Loans()

    @model_validator(mode="after")
    def _check(self):
        if any(not 0 <= v <= 24 for v in self.separation_pay_months.values()):
            raise ValueError("Separation pay is 0 to 24 months.")
        for scale in (self.gratuity.tiers, *self.gratuity.by_separation.values()):
            if not 1 <= len(scale) <= 5 or len({t.from_years for t in scale}) != len(scale):
                raise ValueError("A gratuity scale has 1 to 5 tiers, each starting at a different number of years.")
        return self


def base_amount(gross: int, base: str, structure: SalaryStructure) -> int:
    from hr_agent.modules.payroll.rules import split_gross  # rules is pure; imported here to keep it free of this module
    return gross if base == "gross" else split_gross(gross, structure)[0]


# Starting points a company can load and then change. Figures are common practice, not law: HR/legal confirm them.
PRESETS: dict[str, dict] = {
    "nothing_offered": {},
    "typical_private_company": {
        "salary_structure": {"method": "percent_of_gross", "basic_percent": 60, "house_rent_percent": 30, "medical_percent": 5},
        "provident_fund": {"enabled": True, "base": "basic", "employee_percent": 10, "employer_percent": 10, "employer_share_vests_after_years": 3},
        "gratuity": {"enabled": True, "base": "basic", "tiers": [{"from_years": 0, "months_per_year": 1}], "min_service_years": 5},
        "festival_bonus": {"enabled": True, "base": "basic", "months": 1, "min_service_months": 6},
        "performance_bonus": {"enabled": True, "base": "basic", "months_by_rating": {"5": 2, "4": 1.5, "3": 1}},
        "separation_pay_base": "basic", "separation_pay_months": {"termination": 4, "retirement": 1},
        "overtime": {"enabled": True, "max_level": 2, "base": "basic", "multiplier": 2, "hours_per_month": 208, "daily_cap_minutes": 180, "weekly_cap_minutes": 720},
        "leave_encashment": {"enabled": True, "max_days": 10, "base": "basic"},
    },
    "labour_act_style": {
        "salary_structure": {"method": "fixed_allowances", "house_rent_percent_of_basic": 50, "fixed_medical": 750, "fixed_conveyance": 1700},
        "provident_fund": {"enabled": True, "base": "basic", "employee_percent": 8, "employer_percent": 8, "employer_share_vests_after_years": 3},
        "gratuity": {"enabled": True, "base": "basic", "tiers": [{"from_years": 0, "months_per_year": 1}, {"from_years": 10, "months_per_year": 1.5}],
                     "min_service_years": 1, "count_part_year_over_months": 6},
        "festival_bonus": {"enabled": True, "base": "basic", "months": 1, "min_service_months": 12},
        "separation_pay_base": "basic", "separation_pay_months": {"termination": 4, "retirement": 1, "death": 1},
        "overtime": {"enabled": True, "max_level": 2, "base": "basic", "multiplier": 2, "hours_per_month": 208, "daily_cap_minutes": 120, "weekly_cap_minutes": 720},
        "leave_encashment": {"enabled": True, "max_days": 10, "base": "basic"},
    },
}


async def current(s: AsyncSession) -> tuple[int, Policy]:
    """(version, policy) in force. Version 0 is the built-in default: nothing offered."""
    r = (await s.execute(text("select version, policy from hr.pay_policies order by version desc limit 1"))).first()
    return (r[0], Policy.model_validate(r[1])) if r else (0, Policy())


async def at_version(s: AsyncSession, version: int | None) -> Policy:
    """The policy a run or settlement was made with (version 0 or missing: the default)."""
    r = (await s.execute(text("select policy from hr.pay_policies where version=:v"), {"v": version})).scalar() if version else None
    return Policy.model_validate(r) if r else Policy()


def preset(name: str) -> Policy:
    if name not in PRESETS:
        raise NotFound("No such preset")
    return Policy.model_validate(PRESETS[name])


def _can_read(ctx: HRRequestContext) -> None:
    if not (rbac.can(ctx, "payroll.policy") or rbac.can(ctx, "payroll.preview")):
        rbac.authorize(ctx, "payroll.policy")


def read_preset(ctx: HRRequestContext, name: str) -> dict:
    """A starting point to load into the editor; nothing is saved until the HR manager saves it."""
    _can_read(ctx)
    return preset(name).model_dump()


async def read(ctx: HRRequestContext) -> dict:
    _can_read(ctx)
    async with db.session() as s:
        version, p = await current(s)
        who = (await s.execute(text("select e.full_name, p.created_at from hr.pay_policies p join hr.employees e on e.id=p.set_by_id where p.version=:v"), {"v": version})).first()
    return {"version": version, "policy": p.model_dump(), "presets": list(PRESETS), "set_by": who[0] if who else None, "set_at": who[1].isoformat() if who else None}


async def save(ctx: HRRequestContext, p: Policy) -> dict:
    rbac.authorize(ctx, "payroll.policy")
    async with db.session() as s, s.begin():
        await s.execute(text("lock table hr.pay_policies in exclusive mode"))  # two saves at once must not take the same version
        version, old = await current(s)
        if old == p:
            return {"version": version, "changed": False}
        version += 1
        await s.execute(text("insert into hr.pay_policies (version, policy, set_by_id, created_at) values (:v, cast(:p as jsonb), :b, :n)"),
                        {"v": version, "p": p.model_dump_json(), "b": ctx.employee_id, "n": clock.now()})
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="payroll.policy", target=f"pay_policy:{version}", status="ok",
                         meta={"before": old.model_dump(), "after": p.model_dump()}))
    return {"version": version, "changed": True}
