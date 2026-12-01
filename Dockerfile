FROM python:3.12-slim-bookworm AS build

COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /uvx /usr/local/bin/

WORKDIR /app

COPY pyproject.toml uv.lock README.md LICENSE THIRD_PARTY_NOTICES.md ./
COPY src ./src

RUN uv sync --locked --no-default-groups --no-editable \
    && uv pip install --python .venv/bin/python httpx2==2.16.2

FROM python:3.12-slim-bookworm AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:${PATH}"

RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid app --create-home app

WORKDIR /tmp

COPY --from=build --chown=app:app /app/.venv /opt/venv
COPY --chown=app:app scripts/ci/runtime_smoke.py \
    scripts/ci/runtime_smoke_provider.py \
    scripts/ci/runtime_smoke_service.py /opt/

USER app

ENTRYPOINT ["python", "/opt/runtime_smoke.py"]
