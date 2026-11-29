"""Liveness and readiness checks."""
from sqlalchemy import text

from hr_agent.core import db


async def ready() -> bool:
    async with db.session() as s:
        await s.execute(text("select 1"))
    return True
