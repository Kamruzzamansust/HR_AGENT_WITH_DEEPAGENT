"""python -m hr_agent.core.dbsetup  -> the owner's one-off database step after `alembic upgrade head` (and after upgrading LangGraph):

1. create or upgrade LangGraph's checkpoint and store tables (the app login `hr_app` cannot change the schema, so the API skips this
   when ADMIN_DATABASE_URL is set), and let `hr_app` use them
2. turn on the `hr_app` login (migration 0014) with the password in DATABASE_URL, passed as a quoted literal and never logged

Runs as the owner (ADMIN_DATABASE_URL).
"""
import asyncio
import sys
from urllib.parse import unquote, urlsplit

import psycopg
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.store.postgres.aio import AsyncPostgresStore
from psycopg import sql

from hr_agent.core.config import settings


def _admin_dsn() -> str:
    return settings.admin_sync_url.replace("+psycopg", "")


async def _langgraph_tables() -> None:
    async with AsyncPostgresSaver.from_conn_string(_admin_dsn()) as saver:
        await saver.setup()
    async with AsyncPostgresStore.from_conn_string(_admin_dsn()) as store:
        await store.setup()


def main() -> None:
    app = urlsplit(settings.DATABASE_URL)
    if app.username != "hr_app" or not app.password:
        sys.exit("DATABASE_URL must log in as hr_app with a password (postgresql+asyncpg://hr_app:<password>@host:port/db).")
    if not settings.ADMIN_DATABASE_URL:
        sys.exit("Set ADMIN_DATABASE_URL to the owner login first.")
    asyncio.run(_langgraph_tables())
    with psycopg.connect(_admin_dsn(), autocommit=True) as conn:
        conn.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO hr_app")
        conn.execute("REVOKE ALL ON public.alembic_version FROM hr_app")  # migrations are the owner's
        conn.execute("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO hr_app")
        conn.execute(sql.SQL("ALTER ROLE hr_app WITH LOGIN PASSWORD {}").format(sql.Literal(unquote(app.password))))
    print("LangGraph tables ready; hr_app can sign in.")


if __name__ == "__main__":
    main()
