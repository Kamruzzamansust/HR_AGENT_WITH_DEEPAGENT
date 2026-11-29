"""Scripted fake chat models so tests need no API key or network."""
import json
import re

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, AIMessageChunk
from langchain_core.outputs import ChatGenerationChunk
from pydantic import Field


class ScriptedModel(GenericFakeChatModel):
    seen_tools: list = Field(default_factory=list)

    def bind_tools(self, tools, **kwargs):
        self.seen_tools = [t.get("name") or t.get("function", {}).get("name") if isinstance(t, dict) else t.name for t in tools]
        return self

    def _stream(self, messages, stop=None, run_manager=None, **kwargs):
        """Stream word by word; tool-call messages (no text) stream as a single chunk."""
        msg = next(self.messages)
        if msg.tool_calls:
            chunks = [{"name": t["name"], "args": json.dumps(t["args"]), "id": t["id"], "index": i} for i, t in enumerate(msg.tool_calls)]
            yield ChatGenerationChunk(message=AIMessageChunk(content="", id=msg.id, tool_call_chunks=chunks))
        else:
            for w in filter(None, re.split(r"(\s+)", msg.content)):
                yield ChatGenerationChunk(message=AIMessageChunk(content=w, id=msg.id))


def scripted(*msgs):
    return ScriptedModel(messages=iter(msgs))


def tool_call(name, args, id_="c1"):
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": id_}])


class BrokenModel(ScriptedModel):
    """Simulates a provider outage (429/503)."""

    def _stream(self, messages, stop=None, run_manager=None, **kwargs):
        raise RuntimeError("503 UNAVAILABLE")
        yield  # pragma: no cover

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        raise RuntimeError("503 UNAVAILABLE")
