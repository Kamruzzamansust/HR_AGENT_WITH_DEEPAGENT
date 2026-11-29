"""Local CPU embeddings via fastembed (ONNX, no PyTorch). Loaded lazily, once per process."""
import asyncio
from functools import lru_cache

from fastembed import TextEmbedding

from hr_agent.core.config import settings
from hr_agent.modules.knowledge.models import EMBED_DIM


@lru_cache(maxsize=1)
def _model() -> TextEmbedding:
    return TextEmbedding(model_name=settings.EMBED_MODEL, cache_dir=settings.EMBED_CACHE_DIR)


def embed_passages(texts: list[str]) -> list[list[float]]:
    vecs = [v.tolist() for v in _model().passage_embed(texts)]
    assert all(len(v) == EMBED_DIM for v in vecs), f"{settings.EMBED_MODEL} does not output {EMBED_DIM} dims"
    return vecs


def embed_query(text: str) -> list[float]:
    return next(iter(_model().query_embed(text))).tolist()


async def aembed_query(text: str) -> list[float]:
    return await asyncio.to_thread(embed_query, text)  # CPU-bound: keep the event loop free
