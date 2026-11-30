"""Verify runtime and development dependency ownership in project metadata.

The package metadata keeps foundation engines separate from tooling.
"""

import tomllib
from pathlib import Path

import pytest
from packaging.requirements import Requirement

pytestmark = pytest.mark.unit
RUNTIME_DEPENDENCIES = {
    "alembic",
    "anyio",
    "argon2-cffi",
    "babel",
    "bcrypt",
    "blinker",
    "cashews",
    "dishka",
    "fastapi",
    "fsspec",
    "httpx",
    "langchain",
    "langchain-core",
    "langchain-mcp-adapters",
    "langchain-openai",
    "langchain-postgres",
    "langchain-text-splitters",
    "langgraph",
    "langgraph-checkpoint-postgres",
    "langgraph-checkpoint-redis",
    "more-itertools",
    "num2words",
    "pgvector",
    "psycopg",
    "pydantic",
    "pydantic-settings",
    "pyjwt",
    "python-dotenv",
    "redis",
    "rich",
    "sqlalchemy",
    "starlette",
    "structlog",
    "taskiq",
    "taskiq-redis",
    "tenacity",
    "typer",
}
QUALITY_TOOLS = {"httpx2", "pytest", "pyright", "ruff"}


def test_runtime_dependencies_match_the_retained_foundation() -> None:
    """Declare every direct dependency used by framework components.

    Keep developer and documentation tools outside runtime requirements.
    """
    project_path = Path(__file__).resolve().parents[2] / "pyproject.toml"
    metadata = tomllib.loads(project_path.read_text(encoding="utf-8"))
    project = metadata["project"]
    runtime_names = {
        Requirement(value).name.lower() for value in project["dependencies"]
    }
    development_names = {
        Requirement(value).name.lower()
        for value in metadata["dependency-groups"]["dev"]
    }

    assert runtime_names == RUNTIME_DEPENDENCIES
    assert development_names >= QUALITY_TOOLS
    assert "pwdlib" not in runtime_names
    assert "zensical" not in runtime_names
    assert {
        Requirement(value).name
        for value in metadata["dependency-groups"]["docs"]
    } == {"zensical"}
