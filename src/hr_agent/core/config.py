from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

load_dotenv()  # provider SDKs (e.g. GOOGLE_API_KEY) read os.environ, not pydantic settings


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    DATABASE_URL: str  # from .env; async driver (asyncpg) for the API
    JWT_SECRET: str = ""  # required to issue/verify tokens; set in .env
    ALLOW_DEV_LOGIN: bool = False  # dev-only token endpoint; never enable in production
    MODEL_SUPERVISOR: str = ""  # "provider:model", e.g. chosen after the data-residency decision
    MODEL_FALLBACK: str = ""  # optional "provider:model" used when the primary model errors
    OLLAMA_BASE_URL: str = "http://localhost:11434"  # used when a model is "ollama:<name>"; the GPU server on the LAN
    OLLAMA_NUM_CTX: int = 500000  # context window requested from Ollama (its default 2-4k tokens silently cuts our ~5k-token prompts); must fit the GPU memory (KV cache) and the model's own max
    VOICE_ENABLED: bool = False  # the voice door (docs/VOICE_PLAN.md); needs LiveKit, the STT and TTS servers and the voice worker
    LIVEKIT_URL: str = "ws://127.0.0.1:7880"  # local LiveKit server (docker compose --profile voice)
    LIVEKIT_API_KEY: str = ""  # set in .env; the dev-mode pair is public, use your own for anything but a quick local try
    LIVEKIT_API_SECRET: str = ""
    STT_BASE_URL: str = ""  # OpenAI-compatible speech-to-text server (vLLM), e.g. http://<gpu-host>:8000/v1
    STT_MODEL: str = "Qwen/Qwen3-ASR-1.7B"
    STT_API_KEY: str = ""
    TTS_BASE_URL: str = ""  # OpenAI-compatible text-to-speech server (Kokoro-FastAPI), e.g. http://<gpu-host>:8880/v1
    TTS_MODEL: str = "kokoro"
    TTS_VOICE: str = "af_heart"
    AGENT_TRACE: bool = False  # print each model call, tool call and specialist hand-off of a chat run to the server terminal (no message text)
    LANGSMITH_TRACING: bool = False  # LangSmith reads the same var; we route traces through a masking client
    OIDC_ISSUER: str = ""  # set to accept tokens from the company IdP (Google Workspace / Azure AD / Keycloak)
    OIDC_AUDIENCE: str = ""
    OIDC_JWKS_URL: str = ""  # optional; discovered from {issuer}/.well-known/openid-configuration if empty
    REDIS_URL: str = ""  # rate limiting; empty = disabled
    RATE_LIMIT_PER_MIN: int = 20
    RATE_LIMIT_PER_DAY: int = 300
    EMBED_MODEL: str = "BAAI/bge-small-en-v1.5"  # local ONNX model (CPU); 384 dims must match rag.document_chunks.embedding
    EMBED_CACHE_DIR: str = ".cache/fastembed"
    TENANT_ID: str = "meghna"  # shortcut: single tenant
    COMPANY_CONTEXT_DIR: str = "company_context"
    CV_DIR: str = "data/documents/cvs"  # CV files are read only from here (basename of candidates.cv_file)
    REPORTS_DIR: str = "data/reports"  # generated monthly reports (HTML and PDF)
    CELERY_BROKER_URL: str = ""  # empty = REDIS_URL database 1

    @property
    def sync_url(self) -> str:
        """Sync psycopg URL for seeding, derived from DATABASE_URL."""
        return self.DATABASE_URL.replace("+asyncpg", "+psycopg")

    @property
    def celery_broker(self) -> str:
        """Broker for background jobs: CELERY_BROKER_URL, else the rate-limit Redis on database 1."""
        if self.CELERY_BROKER_URL:
            return self.CELERY_BROKER_URL
        return self.REDIS_URL.rsplit("/", 1)[0] + "/1" if self.REDIS_URL else ""

    @property
    def lg_url(self) -> str:
        """Plain libpq URL for LangGraph's psycopg pool."""
        return self.DATABASE_URL.replace("+asyncpg", "")


settings = Settings()
