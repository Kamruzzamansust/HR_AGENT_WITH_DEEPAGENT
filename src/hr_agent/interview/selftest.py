"""End-to-end check of the AI interview with a fake candidate (synthetic speech, fake seed data, no email sent).

    AI_INTERVIEW_MINUTES=2 python -m hr_agent.interview.selftest

Needs the interview worker (`python -m hr_agent.interview.worker dev`), local LiveKit, and the STT, TTS and model servers. It books a fake interview for a shortlisted
seed application, joins as that candidate, answers each question out loud, prints the transcript the worker saved, and removes every row it created.
"""
import asyncio
import time
from datetime import timedelta

import httpx
from livekit import rtc
from sqlalchemy import text

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db
from hr_agent.core.config import settings
from hr_agent.modules.interviews import service
from hr_agent.voice.selftest import RATE, is_speech, speak

ANSWERS = [
    "Yes, I am ready.",
    "I have worked with this for about four years. In my last job I designed the data layer for a payments dashboard and tuned the slow queries until the pages loaded in under a second.",
    "Mostly day to day tasks, nothing special.",
    "Can you repeat the question please?",
    "Once our nightly job failed because of a bad deployment. I traced the logs, found the faulty migration, rolled it back and added a check so it could not happen again.",
    "I used it on three projects, mainly for reporting and for cleaning data before it was loaded.",
]


async def main() -> None:
    engine = db.make_async_engine(None)
    db.configure(engine)
    service._enqueue = lambda _: None  # no email: the fake candidate's address must never receive mail
    settings.SMTP_HOST, settings.MAIL_FROM = settings.SMTP_HOST or "x", settings.MAIL_FROM or "x"
    async with db.session() as s:
        app_id, status = (await s.execute(text("select id, status from hr.applications where status='shortlisted' order by id limit 1"))).first()
        hr = (await s.execute(text("select u.id, u.role, e.id, e.department_id, u.email from hr.users u join hr.employees e on e.id=u.employee_id where u.role='hr_executive' limit 1"))).first()
    ctx = HRRequestContext(tenant_id=settings.TENANT_ID, user_id=str(hr[0]), employee_id=hr[2], role=hr[1], department_id=hr[3], email=hr[4])
    d = clock.now() + timedelta(days=1)
    while d.weekday() in (4, 5):
        d += timedelta(days=1)
    iid = (await service.invite(ctx, f"APP-{app_id:04d}", d.replace(hour=10, minute=0)))["interview_id"]
    try:
        async with db.session() as s, s.begin():
            await s.execute(text("update hr.ai_interviews set scheduled_at=:t where id=:i"), {"t": clock.now() + timedelta(minutes=1), "i": iid})
            nonce = (await s.execute(text("select link_nonce from hr.ai_interviews where id=:i"), {"i": iid})).scalar_one()
        joined = await service.join(service.make_code(iid, nonce), True)
        await converse(joined)
        async with db.session() as s:
            row = (await s.execute(text("select status, end_reason from hr.ai_interviews where id=:i"), {"i": iid})).first()
            turns = (await s.execute(text("select seq, speaker, question_id, text, offset_ms from hr.ai_interview_turns where interview_id=:i order by seq"), {"i": iid})).all()
        print(f"\nstatus={row[0]} end_reason={row[1]} turns={len(turns)}")
        for t in turns:
            print(f"  {t[4] / 1000:6.1f}s {t[1]:9} {t[2] or '--'}: {t[3][:150]}")
    finally:
        async with db.session() as s, s.begin():
            await s.execute(text("delete from hr.ai_interview_turns where interview_id=:i"), {"i": iid})
            await s.execute(text("delete from hr.ai_interviews where id=:i"), {"i": iid})
            await s.execute(text("update hr.applications set status=:s where id=:a"), {"s": status, "a": app_id})
            await s.execute(text("delete from audit.events where target in (:t, :iv) and action like 'interview.%'"), {"t": f"APP-{app_id:04d}", "iv": f"interview:{iid}"})
        await engine.dispose()


async def converse(joined: dict) -> None:
    http = httpx.Client(timeout=60)
    heard: list[tuple[float, bytes]] = []
    gone = asyncio.Event()
    room = rtc.Room()

    @room.on("track_subscribed")
    def _sub(track, pub, p):
        if track.kind == rtc.TrackKind.KIND_AUDIO:
            async def pump():
                async for ev in rtc.AudioStream(track, sample_rate=RATE, num_channels=1):
                    heard.append((time.time(), bytes(ev.frame.data)))
            asyncio.create_task(pump())

    room.on("disconnected", lambda *_: gone.set())
    room.on("participant_disconnected", lambda *_: gone.set())  # the interviewer leaves when the interview is over
    await room.connect(joined["url"], joined["token"])
    source = rtc.AudioSource(RATE, 1)
    await room.local_participant.publish_track(rtc.LocalAudioTrack.create_audio_track("mic", source), rtc.TrackPublishOptions(source=rtc.TrackSource.SOURCE_MICROPHONE))
    step = RATE // 100

    async def send(pcm: bytes) -> None:
        for i in range(0, len(pcm), step * 2):
            await source.capture_frame(rtc.AudioFrame(pcm[i:i + step * 2].ljust(step * 2, b"\x00"), RATE, 1, step))

    async def agent_quiet(seconds: float, patience: float) -> bool:
        end = time.time() + patience
        while time.time() < end and not gone.is_set():
            await asyncio.sleep(0.2)
            last = max((t for t, c in heard if is_speech(c)), default=None)
            if last and time.time() - last > seconds:
                return True
        return False

    start = time.time()
    for answer in ANSWERS:
        if not await agent_quiet(2.0, 90) or gone.is_set():
            break
        print(f"{time.time() - start:6.1f}s candidate says: {answer[:70]}")
        await send(speak(http, answer) + b"\x00\x00" * RATE * 2)
    await asyncio.wait_for(gone.wait(), timeout=240) if not gone.is_set() else None
    await room.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
