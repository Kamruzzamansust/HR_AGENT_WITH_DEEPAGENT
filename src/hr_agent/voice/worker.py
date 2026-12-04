"""LiveKit worker: `python -m hr_agent.voice.worker dev` (needs the local LiveKit server, the STT and TTS servers, and the model server).

Identity: the participant identity is the user id the backend put in the LiveKit token. The user and role are read from the database here;
nothing the client sends (name, metadata, what they say) is used to decide who they are.
"""
import logging
import uuid

from langgraph.checkpoint.memory import InMemorySaver
from livekit import agents
from livekit.agents import Agent, AgentServer, JobContext, JobProcess
from livekit.plugins import silero

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import db
from hr_agent.core.config import settings
from hr_agent.modules.audit import service as audit
from hr_agent.modules.employees import service as employees
from hr_agent.voice.graph import SpeechOnlyGraph, build_voice_graph
from hr_agent.voice.session import build_session

AGENT_NAME = "hr-voice"  # dispatched by the voice token; the interview worker has another name
log = logging.getLogger("hr_agent.voice")
server = AgentServer(initialize_process_timeout=60, num_idle_processes=1)  # one warm process; the production default (8) holds ~4 GB idle  # warm-up loads the VAD model, the graph and the database; the default of 10 s is too tight on a busy machine


def prewarm(proc: JobProcess) -> None:
    from hr_agent.main import LLM_LIMITS, make_model  # imported here: main builds the web app on import
    proc.userdata["vad"] = silero.VAD.load()
    proc.userdata["model"] = make_model(settings.MODEL_SUPERVISOR, LLM_LIMITS)
    proc.userdata["checkpointer"] = InMemorySaver()
    db.configure(db.make_async_engine(None))


server.setup_fnc = prewarm


async def context_for(identity: str) -> HRRequestContext | None:
    if not identity.isdigit():
        return None
    row = await employees.identity_by_user_id(int(identity))
    return HRRequestContext(tenant_id=settings.TENANT_ID, user_id=str(row["uid"]), employee_id=row["eid"], role=row["role"], department_id=row["did"], email=row["email"]) if row else None


@server.rtc_session(agent_name=AGENT_NAME)
async def entrypoint(ctx: JobContext) -> None:
    await ctx.connect()
    participant = await ctx.wait_for_participant()
    hr_ctx = await context_for(participant.identity)
    if hr_ctx is None:
        log.warning("voice session refused: unknown or inactive user")
        await ctx.room.disconnect()
        return
    graph = SpeechOnlyGraph(build_voice_graph(hr_ctx.role, ctx.proc.userdata["model"], ctx.proc.userdata["checkpointer"]))  # the caller's role decides which specialists exist
    session = build_session(graph, hr_ctx, f"voice-{uuid.uuid4()}", ctx.proc.userdata["vad"])
    await audit.record(hr_ctx, "voice.session_start", target=ctx.room.name[:40])
    # the style rules are in the supervisor's own prompt (voice/prompt.py): one prompt only, so this agent carries no instructions
    await session.start(agent=Agent(instructions=""), room=ctx.room)
    await session.generate_reply(instructions="Greet the person in one short sentence and ask how you can help.")


if __name__ == "__main__":
    agents.cli.run_app(server)
