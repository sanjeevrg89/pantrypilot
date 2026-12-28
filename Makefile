.PHONY: help install lint format typecheck test test-cov eval eval-live run run-a2a web mcp demo seed docker-build tf-validate security-scan clean

help:
	@echo "PantryPilot commands:"
	@echo "  make install       Install dependencies with uv (including a2a + dev)"
	@echo "  make lint          Run ruff lint and format checks"
	@echo "  make format        Auto-format with ruff"
	@echo "  make typecheck     Run mypy strict type checks"
	@echo "  make test          Run pytest suite (offline, no API key required)"
	@echo "  make test-cov      Run pytest with coverage report"
	@echo "  make eval          Run offline deterministic eval harness"
	@echo "  make eval-live     Run ADK evaluation against Gemini (requires GOOGLE_API_KEY)"
	@echo "  make web           Launch ADK Web UI"
	@echo "  make run           Launch FastAPI server (port 8080)"
	@echo "  make run-a2a       Launch A2A server (port 8001)"
	@echo "  make mcp           Run standalone FastMCP stdio server"
	@echo "  make demo          Run offline interactive-style walkthrough"
	@echo "  make seed          Reset and seed synthetic SQLite pantry DB"
	@echo "  make docker-build  Build production Docker image"
	@echo "  make tf-validate   Check Terraform formatting and configuration"
	@echo "  make security-scan Scan repository for accidental secrets or internal URLs"

install:
	uv sync --extra a2a

lint:
	uv run ruff check .
	uv run ruff format --check .

format:
	uv run ruff check --fix .
	uv run ruff format .

typecheck:
	uv run mypy pantrypilot server.py a2a_server.py evals scripts

test:
	uv run pytest

test-cov:
	uv run pytest --cov=pantrypilot --cov-report=term-missing

eval:
	uv run python evals/run_evals.py

eval-live:
	uv run adk eval pantrypilot evals/pantrypilot.evalset.json --config_file_path=evals/test_config.json --print_detailed_results

web:
	uv run adk web . --port 8080

run:
	uv run uvicorn server:app --host 0.0.0.0 --port 8080 --reload

run-a2a:
	uv run python a2a_server.py

mcp:
	uv run python -m pantrypilot.mcp_server.pantry_mcp

demo:
	uv run python scripts/demo.py --offline

seed:
	uv run python scripts/seed_db.py --reset

docker-build:
	docker build -t pantrypilot:local .

tf-validate:
	terraform -chdir=infra/terraform fmt -check -recursive
	terraform -chdir=infra/terraform init -backend=false
	terraform -chdir=infra/terraform validate

security-scan:
	@echo "Scanning tracked and workspace files for secret patterns..."
	@! grep -rnI --exclude-dir=.git --exclude-dir=.venv --exclude-dir=__pycache__ \
		-E '(ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AIza[0-9A-Za-z_-]{35}|-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----|sk-[A-Za-z0-9]{20,})' .
	@echo "No hardcoded secrets found."

clean:
	rm -rf .pytest_cache .mypy_cache .ruff_cache .coverage htmlcov data .adk
