"""End-to-end check of the voice pipeline with a fake caller. Needs the worker running (`python -m hr_agent.voice.worker dev`) and a fake (seed) user.

    SELFTEST_API=http://127.0.0.1:8000 python -m hr_agent.voice.selftest masud.uddin@meghnadigital.example "How many days of annual leave do I have left this year?"

The question is spoken by the TTS server, sent into a LiveKit room as microphone audio, answered by the worker, and the reply audio is transcribed again by the STT server.
Prints transcripts and timings only. Never use real employee audio or accounts here.
"""
import asyncio
import io
import os
import sys
import time
import uuid
import wave

import httpx
from livekit import api, rtc
from sqlalchemy import create_engine, text

from hr_agent.core import db
from hr_agent.core.config import settings

RATE = 24000
API = os.environ.get("SELFTEST_API", "")  # e.g. http://127.0.0.1:8000: fetch the token from the API like the browser does
LOUD = 300  # RMS of 16-bit samples above which a chunk counts as speech (the room also streams silence)


def is_speech(chunk: bytes) -> bool:
    n = len(chunk) // 2
    return n > 0 and (sum(v * v for v in memoryview(chunk).cast("h")) / n) ** 0.5 > LOUD


def spoken_part(chunks: list[tuple[float, bytes]]) -> tuple[float | None, bytes]:
    """(arrival time of the first speech chunk, all audio from there to the last speech chunk)."""
    idx = [i for i, (_, c) in enumerate(chunks) if is_speech(c)]
    if not idx:
        return None, b""
    return chunks[idx[0]][0], b"".join(c for _, c in chunks[idx[0]:idx[-1] + 1])


def speak(client: httpx.Client, words: str) -> bytes:
    r = client.post(f"{settings.TTS_BASE_URL}/audio/speech", json={"model": settings.TTS_MODEL, "input": words, "voice": settings.TTS_VOICE, "response_format": "pcm"})
    r.raise_for_status()
    return r.content  # 16-bit mono PCM at 24 kHz


def transcribe(client: httpx.Client, pcm: bytes) -> str:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(RATE), w.writeframes(pcm)
    r = client.post(f"{settings.STT_BASE_URL}/audio/transcriptions", headers={"Authorization": f"Bearer {settings.STT_API_KEY}"},
                    files={"file": ("a.wav", buf.getvalue(), "audio/wav")}, data={"model": settings.STT_MODEL, "language": "en", "response_format": "json"})
    r.raise_for_status()
    return r.json()["text"].strip()


async def run(email: str, question: str) -> int:
    with create_engine(settings.sync_url, connect_args=db.SYNC_ARGS).connect() as c:
        uid = c.execute(text("select id from hr.users where lower(email)=:e"), {"e": email.lower()}).scalar()
    if uid is None:
        print("unknown fake user")
        return 2
    http = httpx.Client(timeout=60)
    question_pcm = speak(http, question)
    if API:  # the real path: dev login -> POST /api/v1/voice/token, exactly what the browser does
        login = http.post(f"{API}/api/v1/auth/dev-token", json={"email": email}).json()["access_token"]
        t = http.post(f"{API}/api/v1/voice/token", headers={"Authorization": f"Bearer {login}"})
        t.raise_for_status()
        url, token = t.json()["url"], t.json()["token"]
    else:  # no API running: mint a token with the local LiveKit keys
        url = settings.LIVEKIT_URL
        token = api.AccessToken(settings.LIVEKIT_API_KEY, settings.LIVEKIT_API_SECRET).with_identity(str(uid)).with_grants(api.VideoGrants(room_join=True, room=f"selftest-{uuid.uuid4().hex[:8]}")).with_room_config(api.RoomConfiguration(agents=[api.RoomAgentDispatch(agent_name="hr-voice")])).to_jwt()

    heard: list[tuple[float, bytes]] = []  # (arrival time, PCM chunk) of everything the assistant says
    room = rtc.Room()

    @room.on("track_subscribed")
    def _on_track(track, publication, participant):
        if track.kind == rtc.TrackKind.KIND_AUDIO:
            async def pump():
                async for ev in rtc.AudioStream(track, sample_rate=RATE, num_channels=1):
                    heard.append((time.time(), bytes(ev.frame.data)))
            asyncio.create_task(pump())

    await room.connect(url, token)
    source = rtc.AudioSource(RATE, 1)
    await room.local_participant.publish_track(rtc.LocalAudioTrack.create_audio_track("mic", source), rtc.TrackPublishOptions(source=rtc.TrackSource.SOURCE_MICROPHONE))

    async def quiet_for(seconds: float, patience: float) -> None:
        """Wait until the assistant has been silent for `seconds` (and has spoken at least once), at most `patience` seconds."""
        end = time.time() + patience
        while time.time() < end:
            await asyncio.sleep(0.2)
            last = max((t for t, c in heard if is_speech(c)), default=None)
            if last and time.time() - last > seconds:
                return

    await quiet_for(1.5, 60)  # the greeting
    _, greeting = spoken_part(heard)
    heard.clear()
    step = RATE // 100  # 10 ms frames

    async def send(pcm: bytes) -> None:
        for i in range(0, len(pcm), step * 2):
            chunk = pcm[i:i + step * 2]
            await source.capture_frame(rtc.AudioFrame(chunk.ljust(step * 2, b"\x00"), RATE, 1, step))

    await send(question_pcm)
    speech_end = time.time()  # capture_frame paces itself in real time, so this is when the person stopped talking
    await send(b"\x00\x00" * RATE * 3)  # then quiet, so the voice detector sees the end of the turn
    await quiet_for(2.5, 120)
    reply_at, reply = spoken_part(heard)
    await room.disconnect()

    print("greeting :", transcribe(http, greeting) if greeting else "(none)")
    print("question :", question)
    print("answer   :", transcribe(http, reply) if reply else "(none)")
    if reply_at:
        print(f"timing   : first spoken audio {reply_at - speech_end:.1f}s after the person stopped talking")
    return 0 if reply else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(run(sys.argv[1], sys.argv[2])))
