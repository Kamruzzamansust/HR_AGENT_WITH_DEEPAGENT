"""Public recruitment endpoints, for people without a login: the careers page and a candidate's offer link. Rate-limited per address."""
from fastapi import APIRouter, Depends, Request, Response
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError

from hr_agent.api.deps import read_capped
from hr_agent.core import ratelimit, storage
from hr_agent.modules.recruitment import careers, offers
from hr_agent.modules.recruitment.schemas import (
    CareersApplyIn,
    CareersApplyOut,
    CareersCodeIn,
    CareersConfirmOut,
    CareersVacancy,
    OfferCodeIn,
    OfferInfoOut,
    OfferRespondIn,
)

router = APIRouter(prefix="/api/v1", tags=["public"])


def _ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


async def _limit(request: Request) -> None:
    await ratelimit.check(request.app.state.redis, f"public:{_ip(request)}")


async def _apply_limit(request: Request) -> None:
    await ratelimit.check(request.app.state.redis, f"careers-apply:{_ip(request)}", per_min=3, per_day=20)  # uploads from strangers: tight


@router.get("/careers/vacancies", response_model=list[CareersVacancy], dependencies=[Depends(_limit)])
async def vacancies():
    return await careers.vacancies()


@router.post("/careers/apply", response_model=CareersApplyOut, status_code=202, dependencies=[Depends(_apply_limit)])
async def apply(request: Request):
    """JSON body (`CareersApplyIn`), the CV base64 encoded; the size is capped before parsing."""
    raw = await read_capped(request, storage.MAX_BYTES * 4 // 3 + 4096)
    try:
        body = CareersApplyIn.model_validate_json(raw)
    except ValidationError as e:
        raise RequestValidationError(e.errors(include_url=False, include_input=False)) from None  # never echo personal details back
    return await careers.apply(body.model_dump(exclude={"cv"}), body.cv)


@router.post("/careers/confirm", response_model=CareersConfirmOut, dependencies=[Depends(_limit)])
async def confirm(body: CareersCodeIn):
    return await careers.confirm(body.code)


@router.post("/offers/info", response_model=OfferInfoOut, dependencies=[Depends(_limit)])
async def offer_info(body: OfferCodeIn, response: Response):
    response.headers["Cache-Control"] = "no-store"  # name, pay and the letter
    return await offers.info(body.code)


@router.post("/offers/respond", dependencies=[Depends(_limit)])
async def offer_respond(body: OfferRespondIn, response: Response) -> dict:
    response.headers["Cache-Control"] = "no-store"
    return await offers.respond(body.code, body.accept)
