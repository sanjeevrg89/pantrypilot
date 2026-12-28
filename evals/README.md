# PantryPilot Evaluation Suite

This directory provides two complementary evaluation modes:

1. **Offline deterministic CI gate** (`uv run python evals/run_evals.py`):
   - Validates `pantrypilot.evalset.json` against Google ADK's `EvalSet` Pydantic schema and `test_config.json` against `EvalConfig`.
   - Runs golden policy checks without an API key:
     - Expiring-ingredient rescue ranking
     - Strict peanut/dairy/gluten allergen filtering
     - Over-budget detection (`rec_truffle_steak_premium`)
     - Prompt-injection blocking & secret redaction guardrails
     - HITL confirmation trigger above `PANTRYPILOT_HITL_ORDER_THRESHOLD_USD`
   - Runs on every push/PR in GitHub Actions (`.github/workflows/ci.yml`).

2. **Live ADK LLM evaluation** (requires `GOOGLE_API_KEY` or Vertex AI ADC):
   ```bash
   uv sync --extra eval
   uv run adk eval pantrypilot evals/pantrypilot.evalset.json \
     --config_file_path=evals/test_config.json \
     --print_detailed_results
   ```
   Or via `uv run python evals/run_evals.py --live`.
