"""Database foundation: declarative Base, shared table mixin, engines and the request-scoped async session.

Domain tables live in `hr_agent/modules/<domain>/models.py`. `hr_agent/models.py` imports them all so `Base.metadata` is complete
for Alembic, seeding and `create_schema`.
"""
from sqlalchemy import ForeignKey, Integer, create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from hr_agent.core.config import settings

SCHEMAS = ("hr", "approval", "audit", "app", "rag")


class Base(DeclarativeBase):
    pass


def fk(target: str):
    return mapped_column(Integer, ForeignKey(target))


class HrTable:
    """Mixin for tables in the `hr` schema with an integer primary key."""
    __table_args__ = {"schema": "hr"}
    id: Mapped[int] = mapped_column(primary_key=True)


# ---- sync access (seed, Alembic, workers, tests) ------------------------------------------
def get_engine():
    return create_engine(settings.sync_url)


def create_schema(engine, *, drop: bool = False) -> None:
    import hr_agent.models  # noqa: F401  (registers every table on Base.metadata)
    with engine.begin() as c:
        for s in SCHEMAS:
            c.execute(text(f"CREATE SCHEMA IF NOT EXISTS {s}"))
    if drop:
        with engine.begin() as c:  # analytics views depend on the tables; migration 0004 recreates them
            c.execute(text("DROP SCHEMA IF EXISTS analytics CASCADE"))
        Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)


# ---- async access for the API (engine is created in the FastAPI lifespan) ------------------
_maker: async_sessionmaker | None = None


def configure(engine: AsyncEngine | None) -> None:
    global _maker
    _maker = async_sessionmaker(engine, expire_on_commit=False) if engine else None


def session():
    if _maker is None:
        raise RuntimeError("DB not configured; app lifespan has not started")
    return _maker()
