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
    "argon2-cffi",
    "bcrypt",
    "blinker",
    "dishka",
    "fastapi",
    "faker",
    "fsspec",
    "httpx2",
    "langchain",
    "langchain-anthropic",
    "langchain-core",
    "langchain-openai",
    "langgraph",
    "langgraph-checkpoint-redis",
    "pgvector",
    "psycopg",
    "pydantic",
    "pyjwt",
    "python-dotenv",
    "python-multipart",
    "pyyaml",
    "rank-bm25",
    "redis",
    "s3fs",
    "sqlalchemy",
    "taskiq",
    "taskiq-redis",
}
QUALITY_TOOLS = {"pytest", "pyright", "ruff"}


def test_runtime_dependencies_match_the_framework_scope() -> None:
    """Install only libraries required by current application composition.

    The framework does not declare dependencies for removed or planned
    feature modules.
    """
    project_path = Path(__file__).resolve().parents[3] / "pyproject.toml"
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
    assert not project.get("optional-dependencies")
    assert not project.get("scripts")
