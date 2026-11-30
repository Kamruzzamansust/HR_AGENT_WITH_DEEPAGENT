"""The graph behind the voice session: the same supervisor and specialists as the text chat, read-only, with spoken-style rules."""
from langchain_core.messages import ToolMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore

from hr_agent.agents.supervisor import build_agent
from hr_agent.voice.prompt import voice_style


def build_voice_graph(role: str, model, checkpointer=None, store=None):
    """The checkpointer and store are kept in memory: a voice session is not stored as a chat thread (version 1). Saved preferences are not used by voice."""
    return build_agent(role, model=model, checkpointer=checkpointer or InMemorySaver(), store=store or InMemoryStore(), fallback=None,  # no cloud fallback: voice stays on the company network
                       read_only=True, style=voice_style())


class SpeechOnlyGraph:
    """Tool results are data for the model, not words for the person. LiveKit's LangChain adapter speaks every message that has text, including a tool
    result, so this wrapper drops tool-result messages from the stream (the same idea as the Lauki voice agent) and forwards everything else."""

    def __init__(self, graph):
        self._graph = graph

    def __getattr__(self, name):
        return getattr(self._graph, name)

    async def astream(self, *args, **kwargs):
        async for item in self._graph.astream(*args, **kwargs):
            if isinstance(item, tuple) and item and isinstance(item[0], ToolMessage):
                continue
            yield item
