.DEFAULT_GOAL := help

.PHONY: help install sync update lint format format-check docs-check \
	comments-check line-length-check syntax-check types python-standards \
	architecture-check public-api-check agents-check lock-check \
	workflows-check yaml-check vale-install vale-sync prose-check terminology-check prose-test \
	unit-test integration-test architecture-integration-test test coverage \
	test-services docker-build docker-test docker-down \
	audit license-check secrets-check security benchmark stress-test build \
	docs-build docs-test docker-check check ci fix clean hooks hooks-check \
	serve docs

PYTEST := uv run --locked pytest
DIFF_COVER_BASE ?= HEAD
BUILD_OUTPUT_DIR ?= dist
ifeq ($(COVERAGE),collect)
PYTEST += --cov=titancore --cov-branch --cov-append --cov-fail-under=0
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
	uv run --locked pyright

architecture-check: ## Enforce the retained package dependency boundary
	uv run --locked lint-imports

public-api-check: ## Verify public imports and Python API conventions
	$(PYTEST) tests/unit/infrastructure/test_public_api.py \
		tests/unit/container/test_api_names.py -m unit -q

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
		--ignore=tests/unit/infrastructure/test_public_api.py \
		--ignore=tests/unit/container/test_api_names.py \
		-m unit --junitxml=test-results/unit.xml -q

integration-test: ## Run real dependency integration tests
	mkdir -p test-results
	$(PYTEST) tests/integration \
		-m "integration and not architecture" \
		--junitxml=test-results/integration.xml -q

architecture-integration-test: ## Verify FastAPI, configuration, and container composition
	mkdir -p test-results
	$(PYTEST) tests/integration -m architecture \
		--junitxml=test-results/architecture-integration.xml -q

test-services: ## Start PostgreSQL and Redis services for local tests
	docker compose --profile testing up -d --wait postgres redis

docker-build: ## Build the Linux checks image for the current user
	DEV_UID=$$(id -u) docker compose --profile testing build checks

docker-test: docker-build ## Run the quality gate inside the Linux checks image
	docker compose --profile testing up -d --wait postgres redis
	docker compose --profile testing run --rm checks

docker-down: ## Stop and remove local Docker services and tool caches
	docker compose --profile testing down --remove-orphans -v

test: ## Run every collected test once
	$(PYTEST) -q

coverage: ## Enforce statement, branch, and changed-source coverage
	$(PYTEST) -q --cov=titancore --cov-branch \
		--cov-fail-under=0 \
		--cov-report=term-missing --cov-report=json:coverage.json \
		--cov-report=xml:coverage.xml
	uv run --locked python scripts/check_coverage.py coverage.json
	uv run --locked diff-cover coverage.xml \
		--compare-branch="$(DIFF_COVER_BASE)" \
		--include "src/titancore/**" --include-untracked --fail-under=95

# Waivers cover only orjson 3.13.0 advisories with no fixed release yet;
# remove them and upgrade orjson when a patched release exists.
audit: ## Audit every locked runtime and development dependency
	mkdir -p .cache/ci
	uv export --locked --all-groups --no-emit-project \
		--format requirements.txt \
		--output-file .cache/ci/audit-requirements.txt >/dev/null
	uv run --locked pip-audit --strict --disable-pip --require-hashes \
		--requirement .cache/ci/audit-requirements.txt \
		--ignore-vuln PYSEC-2026-4403 \
		--ignore-vuln PYSEC-2026-4404 \
		--ignore-vuln PYSEC-2026-4405 \
		--ignore-vuln PYSEC-2026-4406

license-check: ## Audit locked runtime dependency license metadata
	uv run --locked python -m scripts.ci.check_licenses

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
	uv run --locked --no-sync python docs/scripts/check_navigation.py
	uv run --locked --no-sync zensical build --strict \
		--config-file docs/zensical.toml
	uv run --locked --no-sync python \
		docs/scripts/add_clean_url_aliases.py docs/site

docs-test: docs-build ## Run documentation checks and browser tests
	uv run --locked --no-sync pytest docs/tests/test_site_tools.py -q
	npm ci --ignore-scripts --prefix docs --cache .cache/npm
	npm --prefix docs run docs:test:e2e

docker-check: ## Build and run the non-root package smoke image
	@set -eu; \
	project="titancore-check-$$$$"; \
	tag="titancore-framework:check-$$$$"; \
	cleanup() { \
		status=$$?; \
		docker compose --project-name "$$project" down --rmi local \
			--remove-orphans >/dev/null 2>&1 || true; \
		docker image rm "$$tag" >/dev/null 2>&1 || true; \
		trap - EXIT; \
		exit "$$status"; \
	}; \
	trap cleanup EXIT; \
	export TITANCORE_IMAGE_TAG="$$tag"; \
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
	uv run --locked --no-sync zensical serve \
		--config-file docs/zensical.toml --dev-addr 127.0.0.1:8000
