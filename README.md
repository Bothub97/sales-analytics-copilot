# Sales Analytics Copilot

An interactive **sales dashboard** with a **plain-English question box** and **AI-written insights**, running fully on a laptop with a local LLM (no API key, no cost).
All data is **synthetic**: 197K B2B orders, Jan 2023 – Dec 2024.

## What it does

| Part | How it works |
|---|---|
| **Dashboard** | KPI tiles (revenue, profit, margin, orders, avg order value, with change vs last year), monthly trend, region H1 vs H2, category revenue and margin, sales-rep table, segment × channel. A switch toggles between 2023 and 2024. |
| **Ask your sales data** | Type a question like *"Top 5 products by profit in 2024"*. The local LLM writes SQL. A **safety guard** allows only one read-only `SELECT` and adds a row limit. DuckDB runs it, and if it fails the database error is fed back for **self-correction**. The answer comes back as a sentence, a table, an auto chart and the SQL. |
| **AI insights (grounded)** | Python computes the key facts with exact numbers. The LLM only rewrites them as manager-ready insights with actions. A **number check** rejects any figure that isn't in the computed facts and falls back to the facts. |

The text-to-SQL engine is reused from my [UPI Analytics Agent](https://github.com/Bothub97/upi-analytics-agent): one agent, two business domains.

## Planted business stories (the dashboard surfaces them)
- Steady growth with a Q4 peak every year.
- **South region** loses enterprise customers from Jul 2024: H2 revenue is −19.6% vs H1, while every other region grows.
- **Software** has the best margin (72.8%) and **Hardware** the worst (16.9%).
- Rep **R07** discounts 3× more than peers (20.1% vs ~6.7%), and their margin drops to 46.1% vs ~54%.

## Evaluation (execution accuracy, 20 questions, `qwen3:1.7b`)

| Version | Change | Accuracy | Easy | Medium | Hard |
|---|---|---|---|---|---|
| v1 baseline | schema + 2 examples | **45%** (9/20) | 6/7 | 2/8 | 1/5 |
| v2 rules | error analysis → prompt rules | **60%** (12/20) | 5/7 | 4/8 | 3/5 |

**Error analysis.** In v1, 6 of 11 failures had the same cause: the model added `LIMIT 1` to breakdown questions ("revenue *by* category"). v2 added rules for:
- breakdowns vs single answers
- quarter formatting
- share of total with a scalar subquery
- comparing periods with `FILTER` instead of self-joins

These rules fixed 5 questions but caused 2 regressions, e.g. the model added a year filter that wasn't asked for. The remaining errors are limits of a 1.7B model. The next step is a larger code model (e.g. `qwen2.5-coder:7b`), which needs only the `COPILOT_MODEL` env var.

The AI-insights number check passed in 3/3 runs after the redesign. Before it, the LLM had misquoted revenue growth (19.6% instead of 27.5%).

Full per-question results: `eval/results_v1_baseline.md`, `eval/results_v2_rules.md`.

## Quick start
```bash
python -m venv .venv && .venv\Scripts\activate
pip install -r requirements.txt
ollama pull qwen3:1.7b
python -m copilot.data                     # builds data/sales.duckdb
uvicorn copilot.api:app --port 8077        # open http://localhost:8077
python -m copilot.cli "Profit margin by category"
python -m eval.run_eval                    # accuracy report
pytest -q                                  # 10 tests
```

## Structure
```
copilot/data.py        synthetic data generator (planted stories)
copilot/schema.py      schema + business rules + few-shot examples for the LLM
copilot/agent.py       text-to-SQL loop: generate → guard → execute → self-correct → explain
copilot/sql_guard.py   read-only SQL safety checks
copilot/dashboard.py   dashboard queries, computed facts, grounded insights
copilot/api.py         FastAPI: /, /api/dashboard, /api/ask, /api/insights
copilot/static/        single-page dashboard (Chart.js)
eval/                  20 questions with gold SQL + scorer
tests/                 unit tests
```
