import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from langchain.chat_models import init_chat_model
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.store.postgres.aio import AsyncPostgresStore
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool
from redis.asyncio import Redis

import hr_agent.models  # noqa: F401  (registers every table so cross-module foreign keys resolve in any process)
from hr_agent.agents.supervisor import build_registry
from hr_agent.api.routers import ROUTERS
from hr_agent.core import crypto, db
from hr_agent.core.config import settings
from hr_agent.core.errors import register_handlers

LLM_LIMITS = {"max_retries": 1, "timeout": 60}  # primary: fail fast so the fallback model can take over
if settings.AGENT_TRACE:  # keep the terminal readable: the bell polls /notifications every 30 seconds
    logging.getLogger("uvicorn.access").addFilter(lambda r: "/api/v1/notifications" not in str(r.args))
FALLBACK_LIMITS = {"max_retries": 4, "timeout": 60}  # last resort: wait out short rate-limit windows (the provider says how long) instead of failing the chat


def make_model(spec: str, limits: dict):
    """"provider:model" -> chat model. Ollama is built directly: it takes a server URL and a context size, not max_retries."""
    provider, _, name = spec.partition(":")
    if provider == "ollama":
        from langchain_ollama import ChatOllama
        return ChatOllama(model=name, base_url=settings.OLLAMA_BASE_URL, temperature=0, num_ctx=settings.OLLAMA_NUM_CTX,
                          reasoning=False, num_predict=2048,  # no hidden thinking; a runaway reply stops at 2048 tokens instead of timing out
                          client_kwargs={"timeout": 180})  # local GPU: first call loads the model, so wait longer than the cloud limit
    if provider == "vllm":  # an OpenAI-compatible vLLM server on the LAN (no thinking: Gemma's chat template keeps it off unless asked)
        return init_chat_model(name, model_provider="openai", base_url=settings.VLLM_BASE_URL, api_key=settings.VLLM_API_KEY or "not-needed",
                               **{"temperature": 0, "max_tokens": 2048, **limits})
    return init_chat_model(spec, **limits)


SECURITY_HEADERS = {"X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer",
                    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'", "Cross-Origin-Resource-Policy": "same-origin"}


def create_app(model=None, fallback=None, redis=None) -> FastAPI:
    """model/fallback: chat model instances (tests) or None to use MODEL_SUPERVISOR / MODEL_FALLBACK from .env."""

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if settings.is_production and settings.ALLOW_DEV_LOGIN:
            raise RuntimeError("ALLOW_DEV_LOGIN must be off when APP_ENV is production")
        if settings.is_production and not (settings.OIDC_ISSUER and settings.OIDC_CLIENT_ID and settings.OIDC_REDIRECT_URI):
            raise RuntimeError("Set OIDC_ISSUER, OIDC_CLIENT_ID and OIDC_REDIRECT_URI when APP_ENV is production: without them nobody can sign in")
        if settings.is_production and not (settings.OIDC_ISSUER.startswith("https://") and settings.OIDC_REDIRECT_URI.startswith("https://")):
            raise RuntimeError("OIDC_ISSUER and OIDC_REDIRECT_URI must use https in production")
        crypto.check_key()
        if not (model or settings.MODEL_SUPERVISOR):
            raise RuntimeError("Set MODEL_SUPERVISOR in .env (provider:model) before starting the API")
        chosen = model or make_model(settings.MODEL_SUPERVISOR, LLM_LIMITS)
        backup = fallback or (make_model(settings.MODEL_FALLBACK, FALLBACK_LIMITS) if (not model and settings.MODEL_FALLBACK) else None)  # injected test models never read .env
        engine = db.make_async_engine(None)
        db.configure(engine)
        async with AsyncConnectionPool(settings.lg_url, kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row}, open=False) as pool:
            await pool.open()
            checkpointer, store = AsyncPostgresSaver(pool), AsyncPostgresStore(pool)
            if not settings.ADMIN_DATABASE_URL:  # single dev login: create LangGraph's tables here; otherwise `python -m hr_agent.core.dbsetup` did it as the owner
                await checkpointer.setup()
                await store.setup()
            app.state.store = store
            app.state.redis = redis or (Redis.from_url(settings.REDIS_URL) if settings.REDIS_URL and not model else None)
            app.state.agents = build_registry(model=chosen, checkpointer=checkpointer, store=store, fallback=backup)
            yield
        if app.state.redis is not None:
            await app.state.redis.aclose()
        db.configure(None)
        await engine.dispose()

    app = FastAPI(title="HR Agent", lifespan=lifespan)
    register_handlers(app)  # domain errors -> HTTP, in one place

    @app.middleware("http")
    async def security_headers(request, call_next):
        """Every API response: never framed, never sniffed, no referrer, and no active content (the API serves JSON and files only).
        The web app's own policy (scripts, styles, the LiveKit connection) is set by the reverse proxy: deploy/nginx.conf."""
        response = await call_next(request)
        response.headers.update(SECURITY_HEADERS)
        if settings.is_production:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response
    for router in ROUTERS:
        app.include_router(router)
    return app


app = create_app() if settings.MODEL_SUPERVISOR else None  # `uvicorn hr_agent.main:app` once MODEL_SUPERVISOR is set
