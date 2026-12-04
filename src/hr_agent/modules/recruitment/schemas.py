from datetime import date, datetime
from typing import Literal

from pydantic import Base64Bytes, BaseModel, Field


class Shortlist(BaseModel):
    shortlisted: bool


class ScreeningStarted(BaseModel):
    batch_id: int
    total: int
    status: str


class BatchStatus(BaseModel):
    batch_id: int
    vacancy: str
    status: str
    total: int
    done: int
    failed: int
    rubric_version: str


class ApplicationRow(BaseModel):
    """Screening facts about one application. References only: no candidate name, email or phone."""
    application_ref: str
    candidate_ref: str
    vacancy: str
    status: str
    score: int | None
    screened: bool
    skills: list[str]
    years: int | None
    degree: str | None
    missing_skills: list[str]
    flags: list[str]
    needs_human_review: bool


class ApplicationDetail(ApplicationRow):
    vacancy_title: str
    summary: str | None
    rubric_version: str | None
    advisory: str


class ShortlistOut(BaseModel):
    application_ref: str
    status: str


class VacancyRow(BaseModel):
    code: str
    title: str
    status: str
    openings: int
    required_skills: list[str]
    min_experience_years: int
    applications: int
    screened: int


class VacancyIn(BaseModel):
    title: str = Field(min_length=2, max_length=80)
    department_code: str = Field(max_length=10)
    hiring_manager_code: str = Field(pattern=r"^EMP-\d{1,6}$")
    openings: int = Field(ge=1, le=100)
    status: Literal["open", "on_hold", "closed"] = "open"
    required_skills: list[str] = Field(min_length=1, max_length=30)
    min_experience_years: int = Field(ge=0, le=40)
    salary_min: int = Field(ge=0)
    salary_max: int = Field(ge=0)


class BoardCard(BaseModel):
    application_ref: str
    candidate_ref: str
    score: int | None
    applied_on: str
    skills: list[str]
    needs_human_review: bool
    screened: bool


class VacancyDetail(BaseModel):
    """Pay range only for HR. The board is blind: references and screening facts, no names."""
    code: str
    title: str
    status: str
    openings: int
    required_skills: list[str]
    min_experience_years: int
    salary_min: int | None = None
    salary_max: int | None = None
    opened_on: str
    department_code: str
    department: str
    hiring_manager_code: str
    hiring_manager: str
    board: dict[str, list[BoardCard]]


class CandidateView(BaseModel):
    candidate_ref: str
    full_name: str
    email: str
    phone: str
    source: str
    has_cv: bool
    interviews: list[dict]
    ai_interviews: list[dict]


class ScheduleIn(BaseModel):
    start: datetime
    mode: Literal["onsite", "online"]


class AiInviteIn(BaseModel):
    start: datetime


class OfferTermsIn(BaseModel):
    designation_id: int
    monthly_gross: int = Field(ge=1, le=10_000_000)  # BDT; checked against the designation's band
    start_date: date
    probation_months: int = Field(ge=0, le=6)


class DecisionIn(BaseModel):
    decision: Literal["reject", "offer"]
    reason: str = Field(min_length=3, max_length=200)
    terms: OfferTermsIn | None = None  # required for an offer


class OfferView(BaseModel):
    offer_id: int
    status: str  # approved (email queued) | sent | accepted | declined | withdrawn | hired
    designation: str
    monthly_gross: int
    start_date: str
    probation_months: int
    respond_by: str
    sent_at: str | None
    responded_at: str | None
    employee_code: str | None
    letter: str


class WithdrawIn(BaseModel):
    reason: str = Field(min_length=3, max_length=200)


class HireIn(BaseModel):
    """What HR adds to the accepted offer: name, department, designation, manager and start date come from the offer and the vacancy."""
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=120)  # the work email
    phone: str | None = Field(default=None, min_length=7, max_length=30)  # empty: the candidate's phone
    gender: Literal["female", "male", "other"]
    date_of_birth: date
    shift_id: int | None = None
    work_location: str = Field(min_length=2, max_length=30)
    employment_type: Literal["permanent", "contract"]
    contract_end: date | None = None
    nid_number: str | None = Field(default=None, max_length=40)
    tin_number: str | None = Field(default=None, max_length=40)
    bank_account: str | None = Field(default=None, max_length=40)


class HiredOut(BaseModel):
    employee_code: str
    status: str
    warnings: list[str]
    next_step: str


class OfferCodeIn(BaseModel):
    code: str = Field(min_length=10, max_length=80)


class OfferRespondIn(OfferCodeIn):
    accept: bool


class OfferInfoOut(BaseModel):
    state: str  # open | accepted | declined | expired | closed
    vacancy_title: str
    respond_by: str
    letter: str


class FeedbackIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    feedback: str = Field(min_length=3, max_length=300)


class MyInterview(BaseModel):
    id: int
    application_ref: str
    vacancy: str
    vacancy_title: str
    scheduled_at: str
    mode: str
    status: str
    feedback_due: bool  # decided by the server's clock, not the browser's


class CandidateIn(BaseModel):
    """A new application. Everything travels in the request body, never the URL: proxies and access logs record URLs."""
    full_name: str = Field(min_length=2, max_length=100)
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=120)
    phone: str = Field(min_length=7, max_length=30)
    source: Literal["referral", "job_board", "website", "agency", "walk_in", "other"] = "other"
    cv: Base64Bytes  # the PDF or .docx file, base64 encoded


# ---- public careers page ---------------------------------------------------------------------------
class CareersVacancy(BaseModel):
    code: str
    title: str
    department: str
    openings: int
    required_skills: list[str]
    min_experience_years: int
    opened_on: str


class CareersApplyIn(BaseModel):
    """Everything in the body, never the URL. `website` is the hidden field only bots fill in."""
    vacancy_code: str = Field(pattern=r"^VAC-\d{3,6}$")
    full_name: str = Field(min_length=2, max_length=100)
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=120)
    phone: str = Field(min_length=7, max_length=30)
    consent: bool
    website: str = Field(default="", max_length=200)
    cv: Base64Bytes


class CareersApplyOut(BaseModel):
    status: str
    message: str


class CareersCodeIn(BaseModel):
    code: str = Field(min_length=10, max_length=80)


class CareersConfirmOut(BaseModel):
    state: str
    vacancy_title: str

