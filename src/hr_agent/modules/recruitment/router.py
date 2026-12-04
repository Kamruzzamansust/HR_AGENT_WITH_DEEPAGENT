"""Recruitment endpoints for people (the HR dashboard). The assistant uses the same services through its own tools."""

from fastapi import APIRouter, Depends, Request, Response
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx, read_capped
from hr_agent.core import storage
from hr_agent.modules.interviews import service as interviews
from hr_agent.modules.recruitment import ats, offers, service
from hr_agent.modules.recruitment.schemas import (
    AiInviteIn,
    ApplicationDetail,
    ApplicationRow,
    BatchStatus,
    CandidateIn,
    CandidateView,
    DecisionIn,
    FeedbackIn,
    HiredOut,
    HireIn,
    MyInterview,
    OfferView,
    ScheduleIn,
    ScreeningStarted,
    Shortlist,
    ShortlistOut,
    VacancyDetail,
    VacancyIn,
    VacancyRow,
    WithdrawIn,
)

router = APIRouter(prefix="/api/v1", tags=["recruitment"])


@router.post("/vacancies/{code}/screening", status_code=202, response_model=ScreeningStarted)
async def start_screening(code: str, ctx: HRRequestContext = Depends(current_ctx)):
    """Queue CV screening for every application of a vacancy. Poll /screening/batches/{id}."""
    return await service.start_screening(ctx, code)


@router.get("/screening/batches/{batch_id}", response_model=BatchStatus)
async def screening_status(batch_id: int, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.batch_status(ctx, batch_id)


@router.get("/applications", response_model=list[ApplicationRow])
async def applications(vacancy: str | None = None, min_score: int | None = None, status: str | None = None, skill: str | None = None, limit: int = 25,
                       ctx: HRRequestContext = Depends(current_ctx)):
    return await service.search(ctx, vacancy=vacancy, min_score=min_score, status=status, skill=skill, limit=limit)


@router.get("/applications/{ref}", response_model=ApplicationDetail)
async def application_detail(ref: str, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.get_application(ctx, ref)


@router.post("/applications/{ref}/shortlist", response_model=ShortlistOut)
async def shortlist(ref: str, body: Shortlist, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.shortlist(ctx, ref, body.shortlisted)


# ---- the applicant-tracking screens (ats.py): people see names on the application page; the assistant keeps references only ----
@router.get("/vacancies", response_model=list[VacancyRow])
async def vacancies(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.list_vacancies(ctx)


@router.post("/vacancies", status_code=201)
async def open_vacancy(body: VacancyIn, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await ats.save_vacancy(ctx, body.model_dump())


@router.get("/vacancies/{code}", response_model=VacancyDetail, response_model_exclude_none=True)
async def vacancy(code: str, ctx: HRRequestContext = Depends(current_ctx)):
    return await ats.vacancy_detail(ctx, code)


@router.put("/vacancies/{code}")
async def change_vacancy(code: str, body: VacancyIn, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await ats.save_vacancy(ctx, body.model_dump(), code.upper())


@router.post("/vacancies/{code}/applications", status_code=201)
async def add_candidate(code: str, request: Request, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    """JSON body (`CandidateIn`): the candidate's details and the CV (PDF or .docx, up to 5 MB) base64 encoded. The size is capped before parsing."""
    raw = await read_capped(request, storage.MAX_BYTES * 4 // 3 + 4096)  # base64 is 4/3 of the file, plus the other fields
    try:
        body = CandidateIn.model_validate_json(raw)
    except ValidationError as e:
        raise RequestValidationError(e.errors(include_url=False, include_input=False)) from None  # never echo the candidate's details back
    return await ats.add_candidate(ctx, code, body.model_dump(exclude={"cv"}), body.cv)


@router.get("/applications/{ref}/candidate", response_model=CandidateView)
async def candidate(ref: str, ctx: HRRequestContext = Depends(current_ctx)):
    return await ats.candidate(ctx, ref)


@router.get("/applications/{ref}/cv")
async def cv(ref: str, ctx: HRRequestContext = Depends(current_ctx)):
    data, mime, name = await ats.cv_file(ctx, ref)
    return Response(data, media_type=mime, headers={"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


@router.post("/applications/{ref}/interviews", status_code=201)
async def schedule(ref: str, body: ScheduleIn, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await service.schedule_interview(ctx, ref, body.start, body.mode)


@router.post("/applications/{ref}/ai-interview", status_code=201)
async def ai_interview(ref: str, body: AiInviteIn, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    """Emails the candidate a personal link to the 10-minute AI interview. The transcript is reviewed by people; the AI decides nothing."""
    return await interviews.invite(ctx, ref, body.start)


@router.post("/applications/{ref}/decision", status_code=201)
async def propose_decision(ref: str, body: DecisionIn, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    """Creates an approval request for the HR manager; nothing changes until it is approved."""
    return await service.propose_decision(ctx, ref, body.decision, body.reason, body.terms.model_dump() if body.terms else None)


@router.get("/applications/{ref}/offer", response_model=OfferView | None)
async def offer(ref: str, response: Response, ctx: HRRequestContext = Depends(current_ctx)):
    """The latest offer with its pay (HR only)."""
    response.headers["Cache-Control"] = "no-store"
    return await offers.view(ctx, service.parse_ref(ref))


@router.post("/applications/{ref}/offer/withdraw")
async def withdraw_offer(ref: str, body: WithdrawIn, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await offers.withdraw(ctx, service.parse_ref(ref), body.reason)


@router.post("/applications/{ref}/hire", status_code=201, response_model=HiredOut)
async def hire(ref: str, body: HireIn, ctx: HRRequestContext = Depends(current_ctx)):
    """An accepted offer becomes an employee record (status onboarding) with its first salary entry, in one step."""
    return await offers.hire(ctx, service.parse_ref(ref), body.model_dump())


@router.get("/hiring/interviews/mine", response_model=list[MyInterview])
async def my_interviews(ctx: HRRequestContext = Depends(current_ctx)):
    return await ats.my_interviews(ctx)


@router.post("/hiring/interviews/{interview_id}/feedback")
async def feedback(interview_id: int, body: FeedbackIn, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await ats.record_feedback(ctx, interview_id, body.rating, body.feedback)
