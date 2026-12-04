import os

from alembic import context
from sqlalchemy import create_engine, pool

from hr_agent.core.config import settings
from hr_agent.core.db import SCHEMAS
from hr_agent.models import Base  # importing the registry loads every module's tables onto Base.metadata

target_metadata = Base.metadata


def include_name(name, type_, parent_names):
    # only manage our schemas; LangGraph's checkpoint/store tables (public) are managed by LangGraph
    return name in SCHEMAS if type_ == "schema" else True


def run_migrations_online() -> None:
    engine = create_engine(os.environ.get("ALEMBIC_URL") or settings.admin_sync_url, poolclass=pool.NullPool)
    with engine.connect() as conn:
        context.configure(connection=conn, target_metadata=target_metadata, include_schemas=True, include_name=include_name,
                          version_table_schema="public")
        with context.begin_transaction():
            context.run_migrations()


run_migrations_online()  # online only: offline SQL generation is not used here
