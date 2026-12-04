"""HR help desk: the person's own tickets and their thread, and the HR queue (`ticket.manage`)."""
from fastapi import APIRouter, Depends, Response

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx
from hr_agent.modules.relations import service
from hr_agent.modules.relations.schemas import Commented, CommentIn, QueueRow, TeamMember, TicketCreated, TicketIn, TicketRow, TicketUpdate, TicketView, Updated

router = APIRouter(prefix="/api/v1/tickets", tags=["tickets"])


@router.get("/me", response_model=list[TicketRow])
async def mine(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.list_my_tickets(ctx, limit=25)


@router.post("", status_code=201, response_model=TicketCreated)
async def create(body: TicketIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.create_ticket(ctx, body.subject, body.details, body.category)


@router.get("/queue", response_model=list[QueueRow])
async def queue(status: str | None = None, mine: bool = False, overdue: bool = False, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.queue(ctx, status, mine, overdue)


@router.get("/team", response_model=list[TeamMember])
async def team(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.help_desk_team(ctx)


@router.get("/{ticket_id}", response_model=TicketView)
async def ticket(ticket_id: int, response: Response, ctx: HRRequestContext = Depends(current_ctx)):
    response.headers["Cache-Control"] = "no-store"  # personal details and HR-only notes
    return await service.ticket(ctx, ticket_id)


@router.post("/{ticket_id}/comments", status_code=201, response_model=Commented)
async def comment(ticket_id: int, body: CommentIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.comment(ctx, ticket_id, body.body, body.internal)


@router.patch("/{ticket_id}", response_model=Updated)
async def update(ticket_id: int, body: TicketUpdate, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.update(ctx, ticket_id, status=body.status, priority=body.priority, assignee_code=body.assignee_code)
