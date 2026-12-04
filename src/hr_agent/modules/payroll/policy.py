"""The company's pay policy: its salary structure, which benefits it offers and how each is worked out. Every company differs (this product is sold
to many), so every formula is data: a base (basic or gross) and an amount in months or percent. Nothing is offered until the HR manager turns it on.

- Salary structure: how a gross splits into basic, house rent, medical and conveyance. Either percentages of gross, or fixed allowances with
  house rent as a percent of basic (basic = (gross - fixed allowances) / (1 + house rent %), the minimum-wage style).
- Provident fund: a percent of the base deducted each month, and the company's share. A leaver takes their own share (and its returns),
  and the company's share once they have served the vesting years. Yearly fund returns are credited in `fund.py`.
- Gratuity: paid at exit, months of the last base per completed year; the tier the person reaches applies to all their years (for example
  1 month a year, 1.5 from 10 years). A part year longer than `count_part_year_over_months` counts as a year.
- Festival, performance and profit bonus: months of the base (performance by final review rating); profit bonus may instead share a pool
  equally. The payroll screen works the amounts out and sends them as an adjustment request.
- Separation pay: months of the base by how the person left (for example 2 months for a termination).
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

    @model_validator(mode="after")
    def _check(self):
        if any(not 0 <= v <= 24 for v in self.separation_pay_months.values()):
            raise ValueError("Separation pay is 0 to 24 months.")
        if len({t.from_years for t in self.gratuity.tiers}) != len(self.gratuity.tiers):
            raise ValueError("Each gratuity tier starts at a different number of years.")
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
    },
    "labour_act_style": {
        "salary_structure": {"method": "fixed_allowances", "house_rent_percent_of_basic": 50, "fixed_medical": 750, "fixed_conveyance": 1700},
        "provident_fund": {"enabled": True, "base": "basic", "employee_percent": 8, "employer_percent": 8, "employer_share_vests_after_years": 3},
        "gratuity": {"enabled": True, "base": "basic", "tiers": [{"from_years": 0, "months_per_year": 1}, {"from_years": 10, "months_per_year": 1.5}],
                     "min_service_years": 1, "count_part_year_over_months": 6},
        "festival_bonus": {"enabled": True, "base": "basic", "months": 1, "min_service_months": 12},
        "separation_pay_base": "basic", "separation_pay_months": {"termination": 4, "retirement": 1, "death": 1},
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
