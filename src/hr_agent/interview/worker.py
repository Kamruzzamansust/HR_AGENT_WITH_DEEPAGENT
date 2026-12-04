"""LiveKit worker for AI interviews: `python -m hr_agent.interview.worker dev`.

The conversation is run by the model (`brain.py`); the clock, the fixed questions and everything that may be spoken are guarded in `controller.py`.

It is dispatched by name (`ai-interviewer`) by the token the join endpoint gave the candidate, so it only ever sits in an interview room, and the HR
voice worker (another name, with HR tools) never does. It has no tools and no HR data. The flow, timing and what may be said live in `controller.py`.
"""
import asyncio
import json
import logging
import time

from livekit import agents
from livekit.agents import Agent, AgentServer, AgentSession, JobContext, JobProcess, StopResponse, TurnHandlingOptions
from livekit.agents.voice import room_io
from livekit.agents.voice.turn import PreemptiveGenerationOptions
from livekit.plugins import silero

from hr_agent.core import db
from hr_agent.core.config import settings
from hr_agent.interview import brain
from hr_agent.interview import controller as ctl
from hr_agent.modules.interviews import service
from hr_agent.voice.session import build_interview_stt, build_interview_tts

log = logging.getLogger("hr_agent.interview")
server = AgentServer(initialize_process_timeout=60, num_idle_processes=1)  # one warm process; the production default (8) holds ~4 GB idle
REJOIN_GRACE_S = 25  # a candidate whose connection drops (or who reloads the page) has this long to come back before the interview ends

def prewarm(proc: JobProcess) -> None:
    from hr_agent.main import LLM_LIMITS, make_model  # imported here: main builds the web app on import
    proc.userdata["vad"] = silero.VAD.load(activation_threshold=0.65, min_speech_duration=0.25)  # stricter than the default (0.5, 0.05 s): faint room voices and short pops are not speech
    proc.userdata["model"] = make_model(settings.INTERVIEW_MODEL or settings.MODEL_SUPERVISOR, {**LLM_LIMITS, "max_tokens": 512})  # a decision is ~100 tokens: a runaway fails in seconds
    db.configure(db.make_async_engine(None))


server.setup_fnc = prewarm


class Interviewer(Agent):
    def __init__(self, interview_id: int, iv: dict, model, ctx: JobContext):
        super().__init__(instructions="You are an interviewer. The interview is run by fixed code; do not answer on your own.")
        self.interview_id, self.model, self.job = interview_id, model, ctx
        self.lang = iv["language"]
        self.flow = ctl.Flow(iv["questions"], iv["minutes"], self.lang)
        self.seq, self.t0, self.question_id, self.ended, self.warned = 0, None, None, False, False
        self.done = asyncio.Event()
        self.title = iv.get("title") or "this role"
        self.history: list[tuple[str, str]] = []  # (who, text) as the model sees it
        self.heard = 0  # candidate turns so far: a decision made before a newer turn arrived is dropped
        self.spoken = 0  # interviewer lines so far: a turn heard before the interviewer last spoke has already been dealt with
        self.lock = asyncio.Lock()

    def elapsed(self) -> float:
        return time.monotonic() - self.t0 if self.t0 else 0.0

    async def record(self, speaker: str, text: str) -> None:
        self.seq += 1
        self.history.append(("Interviewer" if speaker == "agent" else "Candidate", text))
        self.spoken += speaker == "agent"
        await service.add_turn(self.interview_id, self.seq, speaker, text, self.question_id, int(self.elapsed() * 1000))

    async def say(self, text: str, question_id: str | None = None) -> None:
        self.question_id = question_id or self.question_id
        await self.record("agent", text)
        await self.session.say(text, allow_interruptions=True)

    async def on_enter(self) -> None:
        self.t0 = time.monotonic()
        asyncio.create_task(self.clock())
        first = self.flow.start()
        await self.say(first.text)

    async def clock(self) -> None:
        """The hard limit and the one-minute warning are timers in code, not a request to the model."""
        while not self.ended:
            await asyncio.sleep(1)
            left = self.flow.left(self.elapsed())
            if left <= ctl.WARN_AT_LEFT and not self.warned and self.flow.stage != "closing":
                self.warned = True
                await self.say(self.flow.lines["warning"])
            if left <= 0 and not self.ended:
                if self.flow.stage != "closing":
                    await self.say(self.flow.lines["closing"])
                await self.end("time")

    async def end(self, reason: str) -> None:
        if self.ended:
            return
        self.ended = True
        await asyncio.sleep(0.5)
        try:
            await asyncio.wait_for(self.session.drain(), timeout=10)  # let the closing words finish playing; a closed session must not hang the job for a minute
        except Exception as exc:
            log.info("drain skipped: %s", type(exc).__name__)
        await service.finish(self.interview_id, reason, self.flow.answers > 0)
        self.done.set()

    async def run(self, actions: list) -> None:
        for a in actions:
            if isinstance(a, ctl.Say):
                await self.say(a.text, a.question_id)
            elif isinstance(a, ctl.End):
                await self.end(a.reason)

    async def respond(self, event: str, heard_after: int | None = None) -> None:
        """Ask the model what to do about `event`, then do it if the guardrails allow. `heard_after`: how many interviewer lines existed when the candidate spoke."""
        async with self.lock:
            if self.ended or self.flow.stage == "closing" or (heard_after is not None and heard_after != self.spoken):
                return  # the interviewer spoke after this turn was heard (e.g. read the next question): this turn is already part of that decision
            turns = self.heard
            state = brain.state_block(self.flow.stage, self.flow.i + 1, len(self.flow.questions), self.flow.question_text(),
                                      self.flow.left(self.elapsed()), self.flow.replies, event)
            d = await brain.decide(self.model, self.title, self.history, state, self.lang)
            if turns != self.heard:
                return  # the candidate said more while the model was thinking: that newer turn is answered with the full picture
            if d is None:
                await self.run(self.flow.did_not_catch())
                return
            log.info("interviewer decided: %s", d.action)  # the action only, never the words
            await self.run(self.flow.apply(d.action, d.say, d.answered, self.elapsed()))

    async def on_user_turn_completed(self, turn_ctx, new_message) -> None:
        text = (new_message.text_content or "").strip()
        if text and not self.ended:
            self.heard += 1
            at = self.spoken
            self.flow.heard(text)
            await self.record("candidate", text)
            await self.respond("the candidate just spoke (their words are the last line above)", at)
        raise StopResponse()  # the code above decides what is said; the framework must not generate a reply of its own


@server.rtc_session(agent_name=service.AGENT_NAME)
async def entrypoint(ctx: JobContext) -> None:
    try:
        interview_id = int(json.loads(ctx.job.metadata or "{}")["interview_id"])
    except (ValueError, KeyError, TypeError):
        log.warning("interview job without a valid interview id")
        return
    await ctx.connect()
    iv = await service.load_for_agent(interview_id)
    if not iv or iv["status"] != "in_progress":
        log.warning("interview %s is not running", interview_id)
        await ctx.room.disconnect()
        return
    await ctx.wait_for_participant(identity=f"cand-{interview_id}")  # only the invited candidate's identity, minted by our own join endpoint
    session = AgentSession(
        stt=build_interview_stt(iv["language"]), tts=build_interview_tts(iv["language"]), vad=ctx.proc.userdata["vad"],
        turn_handling=TurnHandlingOptions(
            turn_detection="vad",
            endpointing={"min_delay": 2.0, "max_delay": 6.0},  # a candidate who thinks mid-answer is not finished: wait 2 s of silence (default 0.5 s)
            interruption={"mode": "vad", "min_words": 3, "min_duration": 0.8},  # a cough or "hmm" must not cut the question off
            preemptive_generation=PreemptiveGenerationOptions(enabled=False)),
    )
    agent = Interviewer(interview_id, iv, ctx.proc.userdata["model"], ctx)
    def on_state(e) -> None:
        log.info("candidate %s", e.new_state)  # no text in the log: only that speech was heard and transcribed
        if e.new_state == "away":
            asyncio.create_task(agent.respond("the candidate has been silent for about 15 seconds", agent.spoken))  # dropped if the interviewer speaks first

    session.on("user_state_changed", on_state)
    session.on("user_input_transcribed", lambda e: log.info("transcript final=%s chars=%d", e.is_final, len(e.transcript)))
    cand, grace = f"cand-{interview_id}", {}

    async def left_for_good() -> None:
        await asyncio.sleep(REJOIN_GRACE_S)
        await agent.end("candidate_left")

    def on_left(p) -> None:  # a dropped connection or a page reload is not the end: wait for the same candidate to come back
        if p.identity == cand and not grace.get("task"):
            grace["task"] = asyncio.create_task(left_for_good())

    def on_joined(p) -> None:
        if p.identity == cand and (t := grace.pop("task", None)):
            t.cancel()
            log.info("candidate rejoined")

    ctx.room.on("participant_disconnected", on_left)
    ctx.room.on("participant_connected", on_joined)
    await session.start(agent=agent, room=ctx.room, room_options=room_io.RoomOptions(close_on_disconnect=False))  # the grace timer decides when it ends
    await agent.done.wait()
    await ctx.room.disconnect()


if __name__ == "__main__":
    agents.cli.run_app(server)
