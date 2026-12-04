"""Run an async service function from a synchronous Celery task: open the database engine, run, dispose. One engine per task run keeps workers simple and leak-free."""
import asyncio
from typing import Awaitable, Callable, TypeVar

from hr_agent.core import db

T = TypeVar("T")


def run(job: Callable[[], Awaitable[T]]) -> T:
    async def main() -> T:
        engine = db.make_async_engine(None, pool_pre_ping=True)
        previous = db._maker  # a worker has none; an in-process caller (a test, a script) gets its own engine back afterwards
        db.configure(engine)
        try:
            return await job()
        finally:
            db._maker = previous
            await engine.dispose()
    return asyncio.run(main())
