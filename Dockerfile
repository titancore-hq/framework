FROM python:3.12-slim-bookworm AS base

COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /uvx /usr/local/bin/

WORKDIR /app

COPY pyproject.toml uv.lock README.md LICENSE THIRD_PARTY_NOTICES.md ./

FROM base AS build

COPY src ./src

RUN uv sync --locked --no-default-groups --no-editable \
    && uv pip install --python .venv/bin/python httpx2==2.16.2

FROM base AS checks

ARG DEV_UID=1000

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    UV_PROJECT_ENVIRONMENT=/opt/venv

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates \
        curl \
        git \
        libatomic1 \
        make \
    && rm -rf /var/lib/apt/lists/* \
    # Match the host owner so the bind-mounted work tree stays writable.
    && useradd --uid "${DEV_UID}" --user-group --create-home dev

ENV HOME=/home/dev

# The bind-mounted repository replaces /app at runtime, so trust that work
# tree explicitly and keep the linked environment and tool caches writable.
RUN git config --system --add safe.directory /app

COPY src ./src
COPY scripts ./scripts
COPY .github ./.github
COPY .vale ./.vale
COPY .vale.ini .vale-version ./

RUN uv sync --locked --all-groups \
    && sh scripts/install_vale.sh \
    && uv run --locked python -m scripts.ci.check_prose sync \
    && uv run --locked pyright --version \
    && chown -R dev:dev /app/.cache /app/.vale /opt/venv /home/dev

USER dev

CMD ["make", "check"]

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
