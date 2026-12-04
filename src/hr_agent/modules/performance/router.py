"""Performance and development endpoints. Reads are scoped by the service (self, reports, or HR); proposals go to the HR manager through the approval engine."""
from typing import Any

from fastapi import APIRouter, Depends, Request, Response
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx, read_capped
from hr_agent.core import storage
from hr_agent.modules.performance import development, feedback, goals, service
from hr_agent.modules.performance import reviews as cycles_svc
from hr_agent.modules.performance.schemas import (
    Answer360In,
    AssignTraining,
    BudgetIn,
    BudgetRow,
    Calibrated,
    CalibrateIn,
    CertificateIn,
    Checkin,
    CheckinIn,
    Course,
    Cycle,
    CycleDetail,
    CycleEdit,
    CycleIn,
    CycleStep,
    EnrolIn,
    FeedbackIn,
    FeedbackNote,
    FormStep,
    FormView,
    GoalIn,
    GoalSaved,
    ManagerGoal,
    ManagerReviewIn,
    MyReview,
    MyTraining,
    Pending360,
    Programme,
    ProposePipUpdate,
    ProposePromotion,
    Request360In,
    Results360,
    ReviewerIn,
    SelfReviewIn,
    TeamRow,
    UpdateTraining,
)

router = APIRouter(prefix="/api/v1", tags=["performance"])
Out = dict[str, Any]


@router.get("/performance/reviews", response_model=Out)
async def reviews(employee_code: str | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.appraisal_history(ctx, employee_code)


@router.get("/performance/summary", response_model=Out)
async def summary(employee_code: str | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.appraisal_summary(ctx, employee_code)


@router.get("/performance/team", response_model=Out)
async def team(department_code: str | None = None, cycle: str | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.team_performance(ctx, department_code, cycle)


@router.get("/skills/gaps", response_model=Out)
async def skill_gaps(employee_code: str | None = None, department_code: str | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.skill_gaps(ctx, employee_code, department_code)


@router.get("/training/mandatory", response_model=Out)
async def mandatory(department_code: str | None = None, overdue_only: bool = True, employee_code: str | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.incomplete_training(ctx, department_code=department_code, overdue_only=overdue_only, employee_code=employee_code)


@router.get("/training/programmes", response_model=list[Programme])
async def programmes(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.training_programmes(ctx)


@router.get("/training/report", response_model=Out)
async def report(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.training_report(ctx)


@router.get("/training/recommendations", response_model=Out)
async def recommendations(employee_code: str | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.recommend_training(ctx, employee_code)


@router.post("/training/assign", status_code=201, response_model=Out)
async def assign(body: AssignTraining, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.assign_training(ctx, body.employee_code, body.programme, body.due_date)


@router.patch("/training/records/{record_id}", response_model=Out)
async def update_record(record_id: int, body: UpdateTraining, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.update_training_record(ctx, record_id, body.status, body.completed_on)


@router.get("/pips", response_model=Out)
async def pip(employee_code: str | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.pips(ctx, employee_code)


@router.get("/pips/active", response_model=list[Out])
async def active_pips(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.list_active_pips(ctx)


@router.post("/pips/propose", status_code=201, response_model=Out)
async def propose_pip(body: ProposePipUpdate, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.propose_pip_update(ctx, body.employee_code, body.action, body.new_end_date)


@router.post("/promotions/propose", status_code=201, response_model=Out)
async def propose_promotion(body: ProposePromotion, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.propose_promotion(ctx, body.employee_code, body.new_designation, body.increment_pct, body.effective_date)


# ---- review cycles: people's screens (reviews.py); the assistant has no tool for these --------------------------------------
@router.get("/reviews/cycles", response_model=list[Cycle])
async def cycles(ctx: HRRequestContext = Depends(current_ctx)):
    return await cycles_svc.list_cycles(ctx)


@router.post("/reviews/cycles", status_code=201, response_model=CycleStep)
async def create_cycle(body: CycleIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await cycles_svc.create_cycle(ctx, body.model_dump())


@router.get("/reviews/cycles/{code}", response_model=CycleDetail)
async def cycle(code: str, ctx: HRRequestContext = Depends(current_ctx)):
    return await cycles_svc.cycle_detail(ctx, code)


@router.put("/reviews/cycles/{code}", response_model=CycleStep)
async def update_cycle(code: str, body: CycleEdit, ctx: HRRequestContext = Depends(current_ctx)):
    """A draft's name and dates."""
    return await cycles_svc.update_cycle(ctx, code, body.model_dump())


@router.delete("/reviews/cycles/{code}", response_model=CycleStep)
async def delete_cycle(code: str, ctx: HRRequestContext = Depends(current_ctx)):
    return await cycles_svc.delete_cycle(ctx, code)


@router.patch("/reviews/forms/{form_id}/reviewer", response_model=FormStep)
async def set_reviewer(form_id: int, body: ReviewerIn, ctx: HRRequestContext = Depends(current_ctx)):
    """HR moves a review to another reviewer (the manager left or changed) before it is written."""
    return await cycles_svc.set_reviewer(ctx, form_id, body.reviewer_code)


@router.post("/reviews/cycles/{code}/open", response_model=CycleStep)
async def open_cycle(code: str, ctx: HRRequestContext = Depends(current_ctx)):
    return await cycles_svc.open_cycle(ctx, code)


@router.post("/reviews/cycles/{code}/calibration", response_model=CycleStep)
async def start_calibration(code: str, ctx: HRRequestContext = Depends(current_ctx)):
    return await cycles_svc.start_calibration(ctx, code)


@router.post("/reviews/cycles/{code}/close", response_model=CycleStep)
async def close_cycle(code: str, ctx: HRRequestContext = Depends(current_ctx)):
    return await cycles_svc.close_cycle(ctx, code)


@router.get("/reviews/me", response_model=MyReview | None)
async def my_review(cycle: str | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    return await cycles_svc.my_review(ctx, cycle)


@router.post("/reviews/cycles/{code}/self-review", response_model=CycleStep)
async def self_review(code: str, body: SelfReviewIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await cycles_svc.submit_self(ctx, code, body.rating, body.comment)


@router.post("/reviews/cycles/{code}/goals", status_code=201, response_model=GoalSaved)
async def add_goal(code: str, body: GoalIn, employee_code: str | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    """Your own goal, or (with employee_code) one for a person you review."""
    return await cycles_svc.save_goal(ctx, code, body.model_dump(), employee_code)


@router.put("/reviews/cycles/{code}/goals/{goal_id}", response_model=GoalSaved)
async def change_goal(code: str, goal_id: int, body: GoalIn, employee_code: str | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    return await cycles_svc.save_goal(ctx, code, body.model_dump(), employee_code, goal_id)


@router.get("/reviews/cycles/{code}/team", response_model=list[TeamRow])
async def team_reviews(code: str, ctx: HRRequestContext = Depends(current_ctx)):
    return await cycles_svc.team_reviews(ctx, code)


@router.get("/reviews/forms/{form_id}", response_model=FormView)
async def form(form_id: int, ctx: HRRequestContext = Depends(current_ctx)):
    return await cycles_svc.form(ctx, form_id)


@router.post("/reviews/forms/{form_id}/manager-review", response_model=FormStep)
async def manager_review(form_id: int, body: ManagerReviewIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await cycles_svc.submit_manager(ctx, form_id, body.rating, body.kpi_achievement_pct, body.comment)


@router.post("/reviews/forms/{form_id}/calibrate", response_model=Calibrated)
async def calibrate(form_id: int, body: CalibrateIn, ctx: HRRequestContext = Depends(current_ctx)):
    """The final rating: the HR manager's, or for an HR manager their reviewer's. A person decides it; nothing here computes one."""
    return await cycles_svc.calibrate(ctx, form_id, body.final_rating, body.note)


# ---- phase D: cascading goals and check-ins ----------------------------------------------------------
@router.get("/reviews/cycles/{code}/manager-goals", response_model=list[ManagerGoal])
async def manager_goals(code: str, employee_code: str | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    """The manager's goals a goal can be aligned to (yours, or with employee_code a report's)."""
    return await goals.manager_goals(ctx, code, employee_code)


@router.post("/goals/{goal_id}/checkins", status_code=201)
async def goal_checkin(goal_id: int, body: CheckinIn, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await goals.checkin(ctx, goal_id, body.progress, body.note)


@router.get("/goals/{goal_id}/checkins", response_model=list[Checkin])
async def goal_checkins(goal_id: int, ctx: HRRequestContext = Depends(current_ctx)):
    return await goals.checkins(ctx, goal_id)


# ---- continuous and 360 feedback -------------------------------------------------------------------
@router.post("/feedback-notes", status_code=201)
async def give_feedback(body: FeedbackIn, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await feedback.give(ctx, body.employee_code, body.kind, body.text)


@router.get("/feedback-notes/received", response_model=list[FeedbackNote], response_model_by_alias=True)
async def feedback_received(employee_code: str | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    return await feedback.received(ctx, employee_code)


@router.get("/feedback-notes/given", response_model=list[FeedbackNote], response_model_by_alias=True)
async def feedback_given(ctx: HRRequestContext = Depends(current_ctx)):
    return await feedback.given(ctx)


@router.post("/reviews/cycles/{code}/360", status_code=201)
async def request_360(code: str, body: Request360In, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    """The reviewing manager asks colleagues for 360 feedback on a person."""
    return await feedback.request_360(ctx, code, body.employee_code, body.respondent_codes)


@router.get("/360/requests", response_model=list[Pending360])
async def my_360_requests(ctx: HRRequestContext = Depends(current_ctx)):
    return await feedback.my_360_requests(ctx)


@router.post("/360/requests/{request_id}")
async def answer_360(request_id: int, body: Answer360In, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await feedback.answer_360(ctx, request_id, body.strengths, body.improve, body.rating, body.decline)


@router.get("/reviews/cycles/{code}/360", response_model=Results360, response_model_by_alias=True)
async def results_360(code: str, employee_code: str | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    """Your own 360 results (without names, from 3 answers), or with employee_code those of a person you review (HR: anyone)."""
    return await feedback.results_360(ctx, code, employee_code)


# ---- courses, certificates, budgets ------------------------------------------------------------------
@router.get("/training/catalogue", response_model=list[Course])
async def course_catalogue(ctx: HRRequestContext = Depends(current_ctx)):
    return await development.catalogue(ctx)


@router.post("/training/enrolments", status_code=201)
async def request_enrolment(body: EnrolIn, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    """Ask for a course; your manager approves it."""
    return await development.request_enrolment(ctx, body.program_id, body.reason)


@router.get("/training/mine", response_model=list[MyTraining])
async def my_training(ctx: HRRequestContext = Depends(current_ctx)):
    return await development.my_training(ctx)


@router.post("/training/records/{record_id}/certificate")
async def upload_certificate(record_id: int, request: Request, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    """JSON body (`CertificateIn`), the file base64 encoded; the size is capped before parsing."""
    raw = await read_capped(request, storage.MAX_BYTES * 4 // 3 + 1024)
    try:
        body = CertificateIn.model_validate_json(raw)
    except ValidationError as e:
        raise RequestValidationError(e.errors(include_url=False, include_input=False)) from None
    return await development.upload_certificate(ctx, record_id, body.file, body.expires)


@router.get("/training/records/{record_id}/certificate")
async def download_certificate(record_id: int, ctx: HRRequestContext = Depends(current_ctx)) -> Response:
    data, name = await development.certificate(ctx, record_id)
    media = {"pdf": "application/pdf", "png": "image/png", "jpg": "image/jpeg"}[name.rsplit(".", 1)[1]]
    return Response(data, media_type=media, headers={"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store",
                                                     "X-Content-Type-Options": "nosniff"})


@router.put("/training/budgets")
async def set_budget(body: BudgetIn, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await development.set_budget(ctx, body.department_code, body.year, body.amount)


@router.get("/training/budgets", response_model=list[BudgetRow])
async def budget_report(year: int, ctx: HRRequestContext = Depends(current_ctx)):
    return await development.budget_report(ctx, year)

