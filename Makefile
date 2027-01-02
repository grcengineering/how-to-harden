# How to Harden — Test & Build Targets
#
# Local dev and GitHub Actions call the same targets.
# Run `make help` to see available targets.
#
# Prerequisites:
#   - Python 3 (content validation)
#   - Bash and jq (offline pack regression tests; APIs/CLIs/SDKs are mocked)
#   - Ruby + Bundler (Jekyll build — CI only unless installed locally)

.PHONY: help test test-all lint lint-content test-build \
        test-build-jekyll test-build-sync validate-packs test-vercel-packs test-cognition-packs test-factory-packs test-sift-packs test-tailscale-packs test-tailscale-sdk test-source-discovery-fixtures test-agent-hardening-packs test-assembled-packs test-claude-runner-packs

.PHONY: test-threat-control-models test-offline check-test-wiring

# ─── Default ──────────────────────────────────────────────────────────────────

help: ## Show available targets
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'

# ─── Top-level ────────────────────────────────────────────────────────────────

test: lint check-test-wiring test-build-sync test-offline ## Run local-safe tests (no live tenants or Jekyll required)

test-all: lint check-test-wiring test-build test-offline ## Run all tests including Jekyll build (requires Ruby)

test test-all: test-threat-control-models

test-offline: ## Run every offline test file found by name (tests/test_*.py, scripts/test-*.py, scripts/test-*.ts); no wiring needed
	@python3 scripts/offline-tests.py run

check-test-wiring: ## Fail if a test file runs in no PR workflow, a pack folder has no test, or this branch changes an untested pack script (see tests/test-wiring.yml)
	@python3 scripts/offline-tests.py check --touched

test-threat-control-models: ## Validate authored models, require one per guide (as CI does on PRs), run offline monitoring fixtures
	@python3 scripts/validate_threat_control_models.py --incremental
	@python3 scripts/validate_threat_control_models.py --full
	@python3 -m unittest discover -s tests -p 'test_threat_control_*.py'

test-assembled-packs: ## Test Assembled REST and browser widget packs with offline fixtures
	@python3 scripts/test-assembled-packs.py

test-claude-runner-packs: ## Test runner launcher and fail-closed session identity checks offline
	@python3 scripts/test-claude-runner-packs.py

test-agent-hardening-packs: ## Test OpenCode, Hermes, Pi and OhMyPi offline (PyYAML + jsonschema 4.25.1)
	@python3 scripts/test-agent-hardening-packs.py

test-vercel-packs: ## Exercise Vercel secret handling, safe defaults, and mock APIs/CLIs offline
	@python3 scripts/test-vercel-packs.py

test-source-discovery-fixtures: ## Validate offline source-discovery fixtures and skill reference links
	@bun test scripts/test-source-discovery-fixtures.test.ts

test-tailscale-packs: ## Exercise Tailscale REST/CLI boundaries and candidate generation offline
	@python3 scripts/test-tailscale-packs.py
	@bun test scripts/test-tailscale-refresh.test.ts

test-tailscale-sdk: ## Test the official Go SDK pack with fake HTTP (requires pinned dependencies)
	@cd packs/tailscale/sdk && go mod download all && go test ./...

test-sift-packs: ## Exercise Sift field filters, key checks and webhook verification offline
	@python3 -m unittest discover -s tests -p 'test_sift_packs.py'

test-factory-packs: ## Exercise Factory config inputs and mock REST/CLI/SDK boundaries offline
	@python3 scripts/test-factory-packs.py

test-cognition-packs: ## Exercise Cognition pack inputs, safe defaults, and mock APIs/CLIs offline
	@set -e; for suite in scripts/test-devin-api-packs.py scripts/test-devin-cli-packs.py scripts/test-devin-desktop-packs.py scripts/test-deepwiki-packs.py; do \
		python3 "$$suite"; \
	done

# ─── Lint ─────────────────────────────────────────────────────────────────────

lint: lint-content ## Run all linters

lint-content: ## Validate guide formatting, frontmatter, tables (7 checks)
	@bash scripts/validate-guides.sh

validate-packs: ## Validate pack corpus — collisions, schema, markers, syntax, sync freshness, automation coverage (17 checks)
	@bash scripts/validate-packs.sh

# ─── Build Verification ───────────────────────────────────────────────────────

test-build: test-build-sync test-build-jekyll ## Full build verification (sync + Jekyll)

test-build-sync: ## Sync packs to Jekyll data and validate YAML
	@bash scripts/sync-packs-to-data.sh

test-build-jekyll: ## Jekyll build — catches Liquid/kramdown/YAML errors
	@cd docs && bundle exec jekyll build --strict_front_matter 2>&1
