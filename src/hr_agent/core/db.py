"""Database foundation: declarative Base, shared table mixin, engines and the request-scoped async session.

Domain tables live in `hr_agent/modules/<domain>/models.py`. `hr_agent/models.py` imports them all so `Base.metadata` is complete
for Alembic, seeding and `create_schema`.
"""
from datetime import date, datetime
from functools import lru_cache

from sqlalchemy import ForeignKey, Integer, create_engine, event, text
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from hr_agent.core import clock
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


# ---- time zone: every connection works in company time ----------------------------------------
# Timestamps are timestamptz. psycopg returns them in the session time zone; asyncpg would return UTC and read a naive value as UTC, so
# the async engine gets a text codec: values come back aware in company time, and a naive value written means company time (as before).
SYNC_ARGS = {"options": f"-c timezone={clock.TZ_NAME}"}


def _encode(v: datetime | date) -> str:
    return v.isoformat()


def _decode(s: str) -> datetime:
    return datetime.fromisoformat(s).astimezone(clock.TZ)


def make_async_engine(url: str | None = None, **kw) -> AsyncEngine:
    engine = create_async_engine(url or settings.DATABASE_URL, connect_args={"server_settings": {"timezone": clock.TZ_NAME}}, **kw)

    @event.listens_for(engine.sync_engine, "connect")
    def _timestamptz(dbapi_conn, _record):
        dbapi_conn.run_async(lambda c: c.set_type_codec("timestamptz", schema="pg_catalog", encoder=_encode, decoder=_decode, format="text"))
    return engine


# ---- sync access ---------------------------------------------------------------------------
@lru_cache(maxsize=1)
def get_engine():
    """The app's own login (workers, ingest, retention). One pool per process: callers share it and never dispose it."""
    return create_engine(settings.sync_url, connect_args=SYNC_ARGS, pool_size=3, max_overflow=2, pool_pre_ping=True)


@lru_cache(maxsize=1)
def get_admin_engine():
    """The owner login: the fake seed, and test set-up and clean-up. Never used to serve requests. One pool per process."""
    return create_engine(settings.admin_sync_url, connect_args=SYNC_ARGS, pool_size=2, max_overflow=2, pool_pre_ping=True)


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
