from livekit.agents import AgentSession, TurnHandlingOptions
from livekit.agents.voice.turn import PreemptiveGenerationOptions
from livekit.plugins import langchain, openai

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import observability
from hr_agent.core.config import settings


def build_stt():
    """vLLM speech-to-text through the OpenAI-compatible route. Not a streaming model: the session cuts speech into utterances with the VAD."""
    return openai.STT(model=settings.STT_MODEL, base_url=settings.STT_BASE_URL, api_key=settings.STT_API_KEY or "not-needed", language="en")


def build_tts():
    return openai.TTS(model=settings.TTS_MODEL, voice=settings.TTS_VOICE, base_url=settings.TTS_BASE_URL, api_key="not-needed", response_format="pcm")


def build_session(graph, ctx: HRRequestContext, thread_id: str, vad) -> AgentSession:
    return AgentSession(
        stt=build_stt(),
        tts=build_tts(),
        vad=vad,
        llm=langchain.LLMAdapter(graph=graph, config=observability.run_config(thread_id, ctx.role), context=ctx),
        # Tools write audit rows: never run the model on a guess of what the person is about to say.
        # interruption mode "vad": the default "adaptive" detector is a LiveKit Cloud service and would send the caller's audio off the company network.
        turn_handling=TurnHandlingOptions(turn_detection="vad", interruption={"mode": "vad"}, preemptive_generation=PreemptiveGenerationOptions(enabled=False)),
    )
