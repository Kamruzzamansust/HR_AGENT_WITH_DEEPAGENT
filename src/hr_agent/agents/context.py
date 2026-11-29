from dataclasses import dataclass


@dataclass(frozen=True)
class HRRequestContext:
    """Run-scoped identity, built from the verified JWT. The model can never set these."""
    tenant_id: str
    user_id: str
    employee_id: int
    role: str  # employee|manager|hr_executive|hr_manager|payroll_officer|sysadmin
    department_id: int | None
    email: str
