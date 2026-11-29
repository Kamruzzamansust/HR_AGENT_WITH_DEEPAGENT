"""Domain errors and their HTTP mapping.

Services raise these; routers never catch them. `register_handlers(app)` turns them into JSON responses in one place, and agent tools
turn them into a result the model can read (see agents/toolkit.py). Add a new error by subclassing `DomainError` with an `http_status`.
"""
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from hr_agent.core.rbac import Forbidden


class DomainError(Exception):
    http_status = 400

    def detail(self):
        """JSON-able body for the HTTP response; override to return structured detail."""
        return str(self)


class NotFound(DomainError):
    http_status = 404  # also used when the caller may not see the record: do not reveal that it exists


class NotAllowed(DomainError):
    http_status = 403


class Conflict(DomainError):
    http_status = 409


class Expired(DomainError):
    http_status = 410


class Invalid(DomainError):
    http_status = 422


class Unavailable(DomainError):
    http_status = 503


def register_handlers(app: FastAPI) -> None:
    @app.exception_handler(DomainError)
    async def _domain(_: Request, exc: DomainError):
        return JSONResponse({"detail": exc.detail()}, status_code=exc.http_status)

    @app.exception_handler(Forbidden)
    async def _forbidden(_: Request, exc: Forbidden):
        return JSONResponse({"detail": str(exc)}, status_code=403)
