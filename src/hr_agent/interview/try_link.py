"""Dev only: book an AI interview for a fake seed candidate and print its link, without sending any e-mail.

    .venv/bin/python -m hr_agent.interview.try_link            # book one, opens in about a minute, prints the link
    .venv/bin/python -m hr_agent.interview.try_link --cleanup   # remove every interview booked this way and restore the applications

Refuses to run in production. Uses the first shortlisted seed application that has no open interview.
"""
import asyncio
import json
import sys
from datetime import timedelta
from pathlib import Path

from sqlalchemy import text

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db
from hr_agent.core.config import settings
from hr_agent.modules.interviews import service

BOOKED = Path(".try_interviews.json")  # what to undo on --cleanup (git-ignored)


async def book() -> None:
    service._enqueue = lambda _: None  # no e-mail: seed candidates' addresses are not real
    settings.SMTP_HOST, settings.MAIL_FROM = settings.SMTP_HOST or "x", settings.MAIL_FROM or "x"
    async with db.session() as s:
        app = (await s.execute(text("select a.id, a.status from hr.applications a where a.status='shortlisted' and not exists "
                                    "(select 1 from hr.ai_interviews i where i.application_id=a.id and i.status in ('invited','in_progress')) order by a.id limit 1"))).first()
        hr = (await s.execute(text("select u.id, u.role, e.id, e.department_id, u.email from hr.users u join hr.employees e on e.id=u.employee_id "
                                   "where u.role='hr_executive' and u.is_active limit 1"))).first()
    if not app or not hr:
        sys.exit("no shortlisted seed application or HR executive left: run with --cleanup first")
    ctx = HRRequestContext(tenant_id=settings.TENANT_ID, user_id=str(hr[0]), employee_id=hr[2], role=hr[1], department_id=hr[3], email=hr[4])
    day = clock.now() + timedelta(days=1)
    while day.weekday() in (4, 5):  # the booking rules want a working day; the start is moved to now just below
        day += timedelta(days=1)
    iid = (await service.invite(ctx, f"APP-{app[0]:04d}", day.replace(hour=10, minute=0)))["interview_id"]
    async with db.session() as s, s.begin():
        await s.execute(text("update hr.ai_interviews set scheduled_at=:t where id=:i"), {"t": clock.now() + timedelta(minutes=1), "i": iid})
        nonce = (await s.execute(text("select link_nonce from hr.ai_interviews where id=:i"), {"i": iid})).scalar_one()
    done = json.loads(BOOKED.read_text()) if BOOKED.exists() else []
    BOOKED.write_text(json.dumps(done + [{"iid": iid, "app_id": app[0], "status": app[1]}]))
    print(f"interview {iid} for APP-{app[0]:04d} (fake seed candidate); opens in about a minute:\n{service.link_for(iid, nonce)}")


async def cleanup() -> None:
    done = json.loads(BOOKED.read_text()) if BOOKED.exists() else []
    async with db.session() as s, s.begin():
        for r in done:
            await s.execute(text("delete from hr.ai_interview_turns where interview_id=:i"), {"i": r["iid"]})
            await s.execute(text("delete from hr.ai_interviews where id=:i"), {"i": r["iid"]})
            await s.execute(text("update hr.applications set status=:s where id=:a"), {"s": r["status"], "a": r["app_id"]})
    BOOKED.unlink(missing_ok=True)
    print("removed", [r["iid"] for r in done] or "nothing")


async def main() -> None:
    if settings.is_production:
        sys.exit("dev only: not in production")
    engine = db.make_async_engine(None)
    db.configure(engine)
    try:
        await (cleanup() if "--cleanup" in sys.argv else book())
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
