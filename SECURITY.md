# Security & Synthetic Data Policy

## Strictly Synthetic / Toy Project
PantryPilot is an educational, open-source sample built for the **AI in 5 Days** agent assessment.
- All pantry items, recipes, nutrition facts, store prices, and grocery orders are **strictly synthetic toy data** defined in `pantrypilot/data/seed_data.py`.
- No real user data, real store accounts, payment methods, or proprietary/internal code or URLs are included.

## Credential Hygiene
- Never commit `.env`, API keys, service account JSON keys, or personal access tokens.
- Use `.env.example` as a template for local development.
- For Cloud Run / CI/CD deployments, use **Google Cloud Workload Identity Federation (WIF)** and **Secret Manager** rather than static JSON credentials.
- CI runs automated secret scanning (`gitleaks` plus regex checks) on every push and pull request.

## Runtime Agent Guardrails
- **Prompt-injection & secret filtering**: `before_model_callback` inspects incoming user text for common prompt-injection override phrases and redacts accidental API-key/token/email patterns before model calls.
- **Deterministic allergen protection**: `before_tool_callback` and `search_recipes` merge saved `user:allergies` from ADK `user:` state and block unsafe grocery additions or recipe selections even if the model suggests them.
- **Human-in-the-Loop (HITL)**: `submit_grocery_order` pauses via `tool_context.request_confirmation(...)` whenever a synthetic order exceeds `PANTRYPILOT_HITL_ORDER_THRESHOLD_USD`.
- **MCP least privilege**: `McpToolset` uses an explicit `tool_filter` allow-list and bounded execution timeout.
- **Parameterized SQL & safe artifact paths**: SQLite queries are strictly parameterized; artifact filenames reject path separators and `..`.
- **Container hardening**: `Dockerfile` runs as an unprivileged user (`uid 10001`) using a multi-stage build.

## Reporting a Vulnerability
If you discover a security issue in this repository, please open a private security advisory on GitHub or contact the repository maintainer before posting a public issue.
