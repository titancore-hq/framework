#!/bin/sh
set -eu

project="titanspan-ai-smoke-$$"
profile_dir=$(mktemp -d)
export UV_PROJECT_ENVIRONMENT="$profile_dir/venv"
compose() {
    docker compose -f tests/ai/compose.yaml --project-name "$project" "$@"
}
cleanup() {
    status=$?
    if [ "$status" -ne 0 ]; then
        compose logs >&2 || true
    fi
    compose down --volumes --remove-orphans >/dev/null || true
    rm -rf "$profile_dir"
    exit "$status"
}
export TITANSPAN_SMOKE_PASSWORD
TITANSPAN_SMOKE_PASSWORD=$(python3 -c 'import secrets; print(secrets.token_hex(24))')
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

compose up --detach --wait --wait-timeout 90
postgres=$(compose port postgres 5432)
export TITANSPAN_SMOKE_POSTGRES="postgresql://postgres:$TITANSPAN_SMOKE_PASSWORD@$postgres/postgres"
export TITANSPAN_SMOKE_CACHE="redis://$(compose port cache 6379)"
export TITANSPAN_SMOKE_CHECKPOINTS="redis://$(compose port checkpoints 6379)"
export TITANSPAN_SMOKE_QUEUE="redis://$(compose port queue 6379)"
export TITANSPAN_SMOKE_COMPOSE_PROJECT="$project"

uv run --locked --extra ai pytest tests/ai -m integration -q "$@"
