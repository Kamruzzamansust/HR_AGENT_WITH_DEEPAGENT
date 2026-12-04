from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

load_dotenv()  # provider SDKs (e.g. GOOGLE_API_KEY) read os.environ, not pydantic settings


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    DATABASE_URL: str  # from .env; async driver (asyncpg) for the API. In production the least-privilege login `hr_app` (migration 0014)
    ADMIN_DATABASE_URL: str = ""  # the owner login, for migrations and the fake seed only; empty = DATABASE_URL (a single-login dev setup)
    JWT_SECRET: str = ""
    FIELD_ENCRYPTION_KEY: str = ""  # Fernet key for national ID, tax ID and bank account (core/crypto.py); keep it in the secrets manager  # required to issue/verify tokens; set in .env
    APP_ENV: str = "development"  # "production" turns on the safety refusals (no dev login, no destructive seed)
    ALLOW_DEV_LOGIN: bool = False  # dev-only token endpoint; never enable in production
    MODEL_SUPERVISOR: str = ""  # "provider:model", e.g. chosen after the data-residency decision
    MODEL_FALLBACK: str = ""  # optional "provider:model" used when the primary model errors
    OLLAMA_BASE_URL: str = "http://localhost:11434"  # used when a model is "ollama:<name>"; the GPU server on the LAN
    VLLM_BASE_URL: str = ""  # used when a model is "vllm:<served name>": an OpenAI-compatible vLLM server, e.g. http://<gpu-host>:8001/v1
    VLLM_API_KEY: str = ""
    INTERVIEW_MODEL: str = ""  # "provider:model" for the AI interviewer; empty = MODEL_SUPERVISOR
    OLLAMA_NUM_CTX: int = 500000  # context window requested from Ollama (its default 2-4k tokens silently cuts our ~5k-token prompts); must fit the GPU memory (KV cache) and the model's own max
    VOICE_ENABLED: bool = False  # the voice door (docs/VOICE_PLAN.md); needs LiveKit, the STT and TTS servers and the voice worker
    LIVEKIT_URL: str = "ws://127.0.0.1:7880"  # local LiveKit server (docker compose up -d livekit)
    LIVEKIT_API_KEY: str = ""  # set in .env; the dev-mode pair is public, use your own for anything but a quick local try
    LIVEKIT_API_SECRET: str = ""
    STT_BASE_URL: str = ""  # OpenAI-compatible speech-to-text server (vLLM), e.g. http://<gpu-host>:8000/v1
    STT_MODEL: str = "Qwen/Qwen3-ASR-1.7B"
    STT_API_KEY: str = ""
    TTS_BASE_URL: str = ""  # OpenAI-compatible text-to-speech server (Kokoro-FastAPI), e.g. http://<gpu-host>:8880/v1
    TTS_MODEL: str = "kokoro"
    TTS_VOICE: str = "af_heart"
    # Bangla AI interviews: the Bangla STT (NeMo FastConformer) and the interview TTS (Maya2), both OpenAI-compatible servers on the GPU host.
    # Bangla is offered only when STT_BN_BASE_URL, INTERVIEW_TTS_BASE_URL and INTERVIEW_TTS_VOICE_BN are set. English interviews use Maya2 only when
    # INTERVIEW_TTS_VOICE_EN is set too; otherwise they keep the TTS_* server above (Kokoro).
    STT_BN_BASE_URL: str = ""  # e.g. http://<gpu-host>:8003/v1
    STT_BN_MODEL: str = "fastconformer-bn"
    STT_BN_API_KEY: str = ""
    INTERVIEW_TTS_BASE_URL: str = ""  # e.g. http://<gpu-host>:8002/v1
    INTERVIEW_TTS_MODEL: str = "maya2"
    INTERVIEW_TTS_API_KEY: str = ""
    INTERVIEW_TTS_VOICE_EN: str = ""  # a voice name the TTS server knows; it carries the language to the server
    INTERVIEW_TTS_VOICE_BN: str = ""
    SMTP_HOST: str = ""  # outgoing mail for candidate invitations; empty = mail disabled
    SMTP_PORT: int = 587  # 465 = implicit TLS, anything else must offer STARTTLS (mail is never sent without TLS)
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    MAIL_FROM: str = ""  # "Name <address>" or an address
    INTERVIEW_BASE_URL: str = "http://localhost:5173"  # where candidates open their personal link (the public host in production)
    AI_INTERVIEW_MINUTES: int = 10
    CAREERS_ENABLED: bool = False  # the public careers page (/careers): off until the abuse and privacy review is done for this deployment
    CAREERS_CONFIRM_HOURS: int = 48  # an application from the careers page waits this long for its email confirmation, then is deleted
    AI_INTERVIEW_MAX_CONCURRENT: int = 2  # one GPU serves the model, STT and TTS for the HR chat too
    AGENT_TRACE: bool = False  # print each model call, tool call and specialist hand-off of a chat run to the server terminal (no message text)
    LANGSMITH_TRACING: bool = False  # LangSmith reads the same var; we route traces through a masking client
    OIDC_ISSUER: str = ""  # set to accept tokens from the company IdP (Google Workspace / Azure AD / Keycloak)
    OIDC_AUDIENCE: str = ""
    OIDC_JWKS_URL: str = ""  # optional; discovered from {issuer}/.well-known/openid-configuration if empty
    OIDC_CLIENT_ID: str = ""  # the app registered at the IdP; also the expected ID-token audience when OIDC_AUDIENCE is empty
    OIDC_CLIENT_SECRET: str = ""  # only for IdPs that require it for web apps (Google); kept on the server, never sent to the browser
    OIDC_REDIRECT_URI: str = ""  # exactly as registered at the IdP, e.g. https://hr.example.com/auth/callback
    OIDC_SCOPES: str = "openid email profile"
    OIDC_EMAIL_CLAIM: str = "email"  # the ID-token claim that holds the work email (Azure AD: "email" if configured, else "upn")
    OIDC_REQUIRE_EMAIL_VERIFIED: bool = True  # turn off only for an IdP that never sends email_verified for managed accounts (Azure AD)
    RETENTION_ENABLED: bool = False  # the monthly job removes expired records only when this is on (periods in modules/retention are placeholders until legal sets them)
    REDIS_URL: str = ""  # rate limiting; empty = disabled
    RATE_LIMIT_PER_MIN: int = 20
    RATE_LIMIT_PER_DAY: int = 300
    EMBED_MODEL: str = "BAAI/bge-small-en-v1.5"  # local ONNX model (CPU); 384 dims must match rag.document_chunks.embedding
    EMBED_CACHE_DIR: str = ".cache/fastembed"
    TENANT_ID: str = "meghna"  # shortcut: single tenant
    COMPANY_CONTEXT_DIR: str = "company_context"
    CV_DIR: str = "data/documents/cvs"  # CV files are read only from here (basename of candidates.cv_file)
    REPORTS_DIR: str = "data/reports"
    STORAGE_DIR: str = "data/files"  # uploaded documents, encrypted (core/storage.py); back it up with the database  # generated monthly reports (HTML and PDF)
    CELERY_BROKER_URL: str = ""  # empty = REDIS_URL database 1

    @property
    def interview_languages(self) -> list[str]:
        """Languages an AI interview can run in with the speech servers configured here."""
        bn = bool(self.STT_BN_BASE_URL and self.INTERVIEW_TTS_BASE_URL and self.INTERVIEW_TTS_VOICE_BN)
        return ["en", "bn"] if bn else ["en"]

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.strip().lower() == "production"

    @property
    def sync_url(self) -> str:
        """Sync psycopg URL for the app's own sync work (workers), derived from DATABASE_URL."""
        return self.DATABASE_URL.replace("+asyncpg", "+psycopg")

    @property
    def admin_sync_url(self) -> str:
        """The owner's sync URL: migrations, the fake seed and test set-up. Never used to serve requests."""
        return (self.ADMIN_DATABASE_URL or self.DATABASE_URL).replace("+asyncpg", "+psycopg")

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
