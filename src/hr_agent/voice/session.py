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


def build_interview_stt(lang: str):
    """English: the same STT as the HR voice. Bangla: the NeMo FastConformer server (also OpenAI-compatible, utterance by utterance)."""
    if lang == "bn":
        return openai.STT(model=settings.STT_BN_MODEL, base_url=settings.STT_BN_BASE_URL, api_key=settings.STT_BN_API_KEY or "not-needed", language="bn")
    return build_stt()


def build_interview_tts(lang: str):
    """Maya2 (INTERVIEW_TTS_*) for each language whose voice is set; the voice name tells the server which language to speak.
    English without INTERVIEW_TTS_VOICE_EN keeps the HR voice's TTS (Kokoro)."""
    voice = settings.INTERVIEW_TTS_VOICE_BN if lang == "bn" else settings.INTERVIEW_TTS_VOICE_EN
    if not (settings.INTERVIEW_TTS_BASE_URL and voice):
        if lang != "en":
            raise RuntimeError("a Bangla interview needs INTERVIEW_TTS_BASE_URL and INTERVIEW_TTS_VOICE_BN")  # join() never offers Bangla without them
        return build_tts()
    return openai.TTS(model=settings.INTERVIEW_TTS_MODEL, voice=voice, base_url=settings.INTERVIEW_TTS_BASE_URL,
                      api_key=settings.INTERVIEW_TTS_API_KEY or "not-needed", response_format="pcm")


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
