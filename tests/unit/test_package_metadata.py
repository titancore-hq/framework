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
    "blinker",
    "fsspec",
    "cashews",
    "more-itertools",
    "pwdlib",
    "pyjwt",
    "structlog",
    "dishka",
    "fastapi",
    "httpx",
    "pgvector",
    "psycopg",
    "pydantic-settings",
    "python-dotenv",
    "redis",
    "sqlalchemy",
}
QUALITY_TOOLS = {"httpx2", "pytest", "pyright", "ruff"}


def test_runtime_dependencies_match_the_retained_foundation() -> None:
    """Install only libraries required by current application composition.

    Keep the AI integration dependencies in an explicit optional extra.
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
    extras = project["optional-dependencies"]
    assert set(extras) == {"ai"}
    assert {Requirement(value).name for value in extras["ai"]} >= {
        "langchain",
        "langgraph",
        "langgraph-checkpoint-postgres",
        "langgraph-checkpoint-redis",
    }
    assert not project.get("scripts")
