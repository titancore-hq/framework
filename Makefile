.DEFAULT_GOAL := help

.PHONY: help install sync update lint format format-check docs-check \
	comments-check line-length-check syntax-check types python-standards \
	architecture-check public-api-check agents-check lock-check \
	workflows-check yaml-check vale-install vale-sync prose-check terminology-check prose-test \
	unit-test integration-test architecture-integration-test test ai-smoke coverage \
	audit license-check secrets-check security benchmark stress-test build \
	docs-build docs-test docker-check check ci fix clean hooks hooks-check \
	serve docs

PYTEST := uv run --locked pytest
DIFF_COVER_BASE ?= HEAD
BUILD_OUTPUT_DIR ?= dist
ifeq ($(COVERAGE),collect)
PYTEST += --cov=titanspan --cov-branch --cov-append --cov-fail-under=0
endif

help: ## Show available targets
	@awk 'BEGIN {FS = ":.*## "} /^[a-zA-Z0-9_-]+:.*## / {printf "  %-22s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

install: ## Install the locked package and development tools
	uv sync --locked --all-groups

sync: ## Synchronize the environment from uv.lock
	uv sync --locked

update: ## Upgrade dependencies and update uv.lock
	uv lock --upgrade

lint: ## Run strict Ruff lint checks
	uv run --locked ruff check .
	uv run --locked ruff check --select N,A --ignore-noqa .

format: ## Format maintained Python files with Ruff
	uv run --locked ruff format .

format-check: ## Verify Python formatting without changing files
	uv run --locked ruff format --check .

docs-check: ## Verify multiline Python docstrings
	uv run --locked python scripts/check_python_standards.py --docblocks-only

comments-check: ## Verify rationale comments at sensitive operations
	uv run --locked python -m scripts.ci.check_comments

line-length-check: ## Enforce the strict 80-column Python source limit
	uv run --locked python scripts/check_python_standards.py \
		--line-length-only

syntax-check: ## Parse maintained Python files without importing them
	uv run --locked python scripts/check_python_standards.py --syntax-only

python-standards: docs-check line-length-check syntax-check ## Check Python standards

yaml-check: ## Validate YAML syntax, indentation, and repository style
	uv run --locked yamllint --strict .

types: ## Run strict Pyright over source, tests, and examples
	uv run --locked --extra ai pyright

architecture-check: ## Enforce the retained package dependency boundary
	uv run --locked lint-imports

public-api-check: ## Verify public imports and Python API conventions
	$(PYTEST) tests/unit/test_public_api.py \
		tests/unit/test_native_api_names.py -m unit -q

agents-check: ## Validate canonical instructions and development adapters
	uv run --locked python scripts/check_agent_configs.py

lock-check: ## Confirm uv.lock matches project dependency declarations
	uv lock --check

workflows-check: ## Validate Actions syntax, pins, permissions, and graph
	uv run --locked python -m scripts.ci.check_workflow_policy
	uv run --locked python -m scripts.ci.actionlint

vale-install: ## Install the pinned Vale release with a verified checksum
	sh scripts/install_vale.sh

vale-sync: ## Install the pinned Vale styles and source grammar
	uv run --locked python -m scripts.ci.check_prose sync

prose-check: ## Lint maintained Markdown and Python prose
	uv run --locked python -m scripts.ci.check_prose prose

terminology-check: ## Enforce canonical terms and capitalization
	uv run --locked python -m scripts.ci.check_prose terminology

prose-test: ## Test prose rules and extractors
	uv run --locked python -m scripts.ci.check_prose test

unit-test: ## Run unit tests that do not verify the public API separately
	mkdir -p test-results
	$(PYTEST) tests/unit \
		--ignore=tests/unit/test_public_api.py \
		--ignore=tests/unit/test_native_api_names.py \
		-m unit --junitxml=test-results/unit.xml -q

integration-test: ## Run real dependency integration tests
	mkdir -p test-results
	$(PYTEST) tests/integration \
		-m "integration and not architecture" \
		--junitxml=test-results/integration.xml -q

architecture-integration-test: ## Verify FastAPI, settings, and Dishka composition
	mkdir -p test-results
	$(PYTEST) tests/integration -m architecture \
		--junitxml=test-results/architecture-integration.xml -q

test: ## Run every collected test once
	$(PYTEST) -q

ai-smoke: ## Verify native AI integrations in disposable Docker services
	sh scripts/ci/ai-smoke.sh $(AI_SMOKE_FLAGS)

coverage: ## Enforce statement, branch, and changed-source coverage
	$(PYTEST) -q --cov=titanspan --cov-branch --cov-fail-under=0 --cov-report=
	$(MAKE) ai-smoke AI_SMOKE_FLAGS="--cov=titanspan --cov-branch --cov-append --cov-fail-under=0 --cov-report="
	uv run --locked coverage report --fail-under=0
	uv run --locked coverage json --fail-under=0 -o coverage.json
	uv run --locked coverage xml --fail-under=0 -o coverage.xml
	uv run --locked python scripts/check_coverage.py coverage.json
	uv run --locked diff-cover coverage.xml \
		--compare-branch="$(DIFF_COVER_BASE)" \
		--include "src/titanspan/**" --include-untracked --fail-under=95

audit: ## Audit every locked runtime and development dependency
	mkdir -p .cache/ci
	uv export --locked --all-groups --all-extras --no-emit-project \
		--format requirements.txt \
		--output-file .cache/ci/audit-requirements.txt >/dev/null
	uv run --locked pip-audit --strict --disable-pip --require-hashes \
		--requirement .cache/ci/audit-requirements.txt

license-check: ## Audit locked runtime dependency license metadata
	uv run --locked --extra ai python -m scripts.ci.check_licenses

secrets-check: ## Scan tracked files against the reviewed secret baseline
	uv run --locked pre-commit run detect-secrets --all-files

security: ## Run dependency, license, and secret checks
	$(MAKE) audit
	$(MAKE) license-check
	$(MAKE) secrets-check

benchmark: ## Measure application construction without timing thresholds
	mkdir -p benchmark-results
	uv run --locked pytest benchmarks --benchmark-only -m benchmark \
		--benchmark-json=benchmark-results/results.json
	uv run --locked python -m scripts.ci.benchmark_metadata \
		benchmark-results/results.json

stress-test: ## Repeat ASGI startup, request, and shutdown checks
	mkdir -p test-results
	uv run --locked pytest tests/stress -m stress \
		--junitxml=test-results/stress.xml -q
	uv run --locked python -m scripts.ci.summarize_junit \
		test-results/stress.xml

build: ## Build and validate wheel and source distributions
	uv build --no-sources --out-dir "$(BUILD_OUTPUT_DIR)"
	uv run --locked twine check --strict "$(BUILD_OUTPUT_DIR)"/*
	uv run --locked python -m scripts.ci.check_distributions \
		"$(BUILD_OUTPUT_DIR)"
	uv run --locked python scripts/check_agent_configs.py --wheel \
		"$(BUILD_OUTPUT_DIR)"/*.whl

docs-build: ## Build and validate the Zensical documentation site
	uv run --locked --group docs zensical build --clean --strict
	node --test docs/scripts/add-clean-url-aliases.test.mjs
	node docs/scripts/add-clean-url-aliases.mjs

docs-test: docs-build ## Run Playwright documentation browser tests
	npm ci --ignore-scripts --prefix docs --cache .cache/npm
	npm --prefix docs run docs:test:e2e

docker-check: ## Build and run the non-root package smoke image
	@set -eu; \
	project="titanspan-check-$$$$"; \
	tag="titanspan-framework:check-$$$$"; \
	cleanup() { \
		status=$$?; \
		docker compose --project-name "$$project" down --rmi local \
			--remove-orphans >/dev/null 2>&1 || true; \
		docker image rm "$$tag" >/dev/null 2>&1 || true; \
		trap - EXIT; \
		exit "$$status"; \
	}; \
	trap cleanup EXIT; \
	export TITANSPAN_IMAGE_TAG="$$tag"; \
	docker compose --project-name "$$project" config --quiet; \
	docker compose --project-name "$$project" build; \
	docker compose --project-name "$$project" run --rm --no-deps framework-smoke

check: lint format-check python-standards comments-check types \
	architecture-check public-api-check agents-check lock-check \
	workflows-check yaml-check prose-check terminology-check prose-test \
	coverage ## Run the read-only local quality gate

ci: check security docs-test build docker-check hooks-check ## Run all CI-equivalent checks

fix: ## Apply safe Ruff lint fixes and formatting
	uv run --locked ruff check --fix .
	uv run --locked ruff format .

clean: ## Remove generated build, test, coverage, and type-check artifacts
	rm -rf build dist .coverage .coverage.* coverage.xml coverage.json \
		test-results .pytest_cache .ruff_cache .pyright htmlcov

hooks: ## Install repository pre-commit hooks
	uv run --locked pre-commit install --install-hooks

hooks-check: ## Run configured hooks against tracked files
	uv run --locked pre-commit run --all-files

serve: ## Run the Hello World ASGI example locally
	uv run --locked uvicorn --app-dir examples/hello-world app:app --reload

docs: ## Start the Zensical documentation development server
	uv run --locked --group docs zensical serve
