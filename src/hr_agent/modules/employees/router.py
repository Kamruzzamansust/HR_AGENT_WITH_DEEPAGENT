"""People: own record, the directory, the 360 view, HR create and edit, the org chart and master data."""
from datetime import date

from fastapi import APIRouter, Depends, Query, Request, Response

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx, read_capped
from hr_agent.core import storage
from hr_agent.core.pagination import Page, PageParams, page_params
from hr_agent.modules.employees import directory, documents, history, masterdata, service
from hr_agent.modules.employees.schemas import (
    Card,
    Created,
    DepartmentIn,
    DesignationIn,
    EmployeeChanges,
    HolidayIn,
    JobRecord,
    MasterData,
    MyRecord,
    NewEmployee,
    OrgNode,
    OrgOn,
    PersonOn,
    PhoneIn,
    Profile,
    ShiftIn,
    SkillIn,
)

router = APIRouter(prefix="/api/v1", tags=["employees"])


@router.get("/employees/me", response_model=MyRecord)
async def me(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.my_record(ctx)


@router.patch("/employees/me/phone", response_model=MyRecord)
async def update_phone(body: PhoneIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.update_my_phone(ctx, body.phone)


@router.get("/employees", response_model=Page[Card], response_model_exclude_none=True)
async def people(q: str | None = None, department: str | None = None, status: str | None = None,
                 page: PageParams = Depends(page_params), ctx: HRRequestContext = Depends(current_ctx)):
    return await directory.directory(ctx, page, q=q, department=department, status=status)


@router.post("/employees", status_code=201, response_model=Created)
async def create(body: NewEmployee, ctx: HRRequestContext = Depends(current_ctx)):
    return await directory.create(ctx, body.model_dump())


@router.get("/employees/{code}", response_model=Profile, response_model_exclude_none=True)
async def person(code: str, ctx: HRRequestContext = Depends(current_ctx)):
    return await directory.profile(ctx, code)


@router.patch("/employees/{code}", response_model=Profile, response_model_exclude_none=True)
async def edit(code: str, body: EmployeeChanges, ctx: HRRequestContext = Depends(current_ctx)):
    return await directory.update(ctx, code, body.model_dump(exclude_unset=True))


@router.post("/employees/{code}/documents", status_code=201)
async def upload_document(code: str, request: Request, doc_type: str = Query(max_length=40), file_name: str = Query(max_length=200),
                          expires_on: date | None = None, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    """The body is the file itself (no multipart): PDF, JPEG or PNG, up to 5 MB."""
    return await documents.upload(ctx, code, doc_type, file_name, await read_capped(request, storage.MAX_BYTES), expires_on)


@router.get("/employees/{code}/documents/{doc_id}/file")
async def download_document(code: str, doc_id: int, ctx: HRRequestContext = Depends(current_ctx)):
    data, content_type, name = await documents.download(ctx, code, doc_id)
    return Response(data, media_type=content_type, headers={"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store",
                                                             "X-Content-Type-Options": "nosniff"})


@router.get("/employees/{code}/as-of", response_model=PersonOn, response_model_exclude_none=True)
async def job_on(code: str, response: Response, on: date = Query(alias="date"), ctx: HRRequestContext = Depends(current_ctx)):
    """Job (and pay, if you may read it) on a date. HR for anyone; a person for themselves."""
    response.headers["Cache-Control"] = "no-store"
    return await history.as_of(ctx, code, on)


@router.get("/employees/{code}/job-history", response_model=list[JobRecord])
async def job_history(code: str, ctx: HRRequestContext = Depends(current_ctx)):
    return await history.timeline(ctx, code)


@router.get("/org/as-of", response_model=OrgOn, response_model_exclude_none=True)
async def org_on(response: Response, on: date = Query(alias="date"), manager_code: str | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    """Who worked where, for whom (and on what pay, for those who may read it) on a date. HR only."""
    response.headers["Cache-Control"] = "no-store"
    return await history.org_as_of(ctx, on, manager_code)


@router.get("/org/chart", response_model=list[OrgNode])
async def org_chart(ctx: HRRequestContext = Depends(current_ctx)):
    return await directory.org_chart(ctx)


@router.get("/masterdata", response_model=MasterData)
async def lists(ctx: HRRequestContext = Depends(current_ctx)):
    return await masterdata.lists(ctx)


@router.post("/masterdata/departments", status_code=201)
async def add_department(body: DepartmentIn, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await masterdata.save_department(ctx, body.code, body.name)


@router.put("/masterdata/departments/{dept_id}")
async def edit_department(dept_id: int, body: DepartmentIn, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await masterdata.save_department(ctx, body.code, body.name, dept_id)


@router.post("/masterdata/designations", status_code=201)
async def add_designation(body: DesignationIn, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await masterdata.save_designation(ctx, body.model_dump())


@router.put("/masterdata/designations/{desig_id}")
async def edit_designation(desig_id: int, body: DesignationIn, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await masterdata.save_designation(ctx, body.model_dump(), desig_id)


@router.post("/masterdata/shifts", status_code=201)
async def add_shift(body: ShiftIn, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await masterdata.save_shift(ctx, body.name, body.start_time, body.end_time)


@router.put("/masterdata/shifts/{shift_id}")
async def edit_shift(shift_id: int, body: ShiftIn, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await masterdata.save_shift(ctx, body.name, body.start_time, body.end_time, shift_id)


@router.post("/masterdata/holidays", status_code=201)
async def add_holiday(body: HolidayIn, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await masterdata.add_holiday(ctx, body.day, body.name)


@router.delete("/masterdata/holidays/{day}")
async def remove_holiday(day: date, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await masterdata.remove_holiday(ctx, day)


@router.post("/masterdata/skills", status_code=201)
async def add_skill(body: SkillIn, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await masterdata.add_skill(ctx, body.name, body.category)
