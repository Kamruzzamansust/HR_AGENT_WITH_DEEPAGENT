# One image for the Celery worker and Celery Beat (the API can use it too: override the command).
# No secrets are baked in: configuration comes from the environment at run time (see docker-compose.yml).
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PROJECT_ENVIRONMENT=/opt/venv
ENV PATH="/opt/venv/bin:$PATH"

RUN pip install --no-cache-dir uv==0.9.* \
 && useradd --create-home --uid 1000 hr
WORKDIR /app

# dependencies first, so code changes do not reinstall them
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY src ./src
COPY company_context ./company_context
RUN uv sync --frozen --no-dev \
 && mkdir -p /app/data/reports /app/data/documents/cvs /app/.cache/fastembed \
 && chown -R hr:hr /app /opt/venv

USER hr
CMD ["celery", "-A", "hr_agent.worker", "worker", "-l", "info", "-c", "2"]
