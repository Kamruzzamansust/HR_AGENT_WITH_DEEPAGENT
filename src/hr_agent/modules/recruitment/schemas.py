from pydantic import BaseModel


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
