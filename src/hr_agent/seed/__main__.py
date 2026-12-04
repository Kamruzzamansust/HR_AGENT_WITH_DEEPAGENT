"""python -m hr_agent.seed --yes  -> DROP every application table, recreate them, load Meghna Digital Ltd. fake data.

Destructive: it also deletes the audit log, chat thread records, indexed policy chunks and CV screening results, and it removes the
row-level security (knowledge base, grievances, payroll), the payroll triggers and the analytics views that migrations add. After it: `alembic downgrade 0001 && alembic upgrade head` (restores the RLS), then
`python -m hr_agent.seed.documents`, `python -m hr_agent.modules.knowledge.ingest` and re-run CV screening.
Importing this module does nothing; only running it with --yes does.
"""
import json
import sys
from pathlib import Path

from sqlalchemy.orm import Session

from hr_agent.core.config import settings
from hr_agent.core.db import create_schema, get_admin_engine
from hr_agent.seed.build import build


def main() -> None:
    if settings.is_production:
        sys.exit("Refusing to run: APP_ENV is production. The fake seed drops every table and must never touch real data.")
    if "--yes" not in sys.argv[1:]:
        sys.exit("Refusing to run: this drops and recreates ALL application tables in DATABASE_URL.\nRe-run with --yes if that is what you want.")
    engine = get_admin_engine()
    create_schema(engine, drop=True)
    with Session(engine) as session, session.begin():
        truth = build(session)
    out = Path("data/seed_truth.json")
    out.write_text(json.dumps(truth, indent=2, ensure_ascii=False))
    print(json.dumps(truth["counts"], indent=1))
    print("ground truth ->", out)


if __name__ == "__main__":
    main()
