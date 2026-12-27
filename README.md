# Focus Day — Agentic AI Daily Scheduling Microservice

[![CI](https://github.com/YashJha22/focus-day/actions/workflows/ci.yml/badge.svg)](https://github.com/YashJha22/focus-day/actions/workflows/ci.yml)

A stateful, multi-step AI scheduling microservice built with **FastAPI**, **LangGraph**, **Pydantic v2**, and **SQLAlchemy 2.0**. Focus Day converts unstructured natural-language brain dumps into deterministic, conflict-free daily execution schedules around fixed commitments.

---

## Architecture

```
Unstructured Brain Dump + Fixed Commitments
                    │
                    ▼
        ┌───────────────────────┐
        │   FastAPI + Pydantic  │  (REST API, OpenAPI Docs, Validation)
        └───────────┬───────────┘
                    │
                    ▼
        ┌───────────────────────┐
        │   LangGraph Agent     │
        │  1. Extract & Schedule│◄──── OpenAI SDK (Structured JSON Outputs)
        │  2. Retrieve Memory   │◄──── SQLAlchemy 2.0 (Unfinished Tasks & Distractions)
        │  3. Constraint Verify │◄──── Deterministic Python Overlap Solver
        │  4. Self-Correct Loop │      (Retries on violation; deterministic fallback)
        └───────────┬───────────┘
                    │
                    ▼
           SQLite Persistence
```

### Core Engineering Highlights
- **Stateful Multi-Step Agent (LangGraph):** Separates reasoning from verification using a conditional self-correction loop (`extract_and_schedule` $\rightarrow$ `validate_constraints` $\rightarrow$ retry or `deterministic_fallback`).
- **Deterministic Constraint-Solver Guardrail:** Never trusts an LLM to perform calendar arithmetic alone. Python verifies zero time overlaps, respects day start boundaries, and preserves every fixed commitment verbatim.
- **Persistent Multi-Day Agent Memory:** Stores daily plans, tasks, distractions, and reviews in SQLAlchemy 2.0 (SQLite by default, 1-line switch to PostgreSQL via `DATABASE_URL`) so the agent adapts today's plan using yesterday's unfinished tasks and distraction triggers.
- **Automated Testing & LLM Evals:** Includes a `pytest` unit/integration suite (`tests/`) and an automated evaluation benchmark (`evals/eval_scheduler.py`) measuring structured output validity, zero-overlap compliance, commitment safety, and p95 latency.

---

## Tech Stack

- **Backend:** Python 3.11+, FastAPI, Pydantic v2, Uvicorn, Async `httpx`
- **Agentic AI:** LangGraph, OpenAI SDK (Structured JSON Outputs & Tool Validation)
- **Database:** SQLAlchemy 2.0, SQLite / PostgreSQL-ready
- **Quality & Ops:** Pytest, Automated LLM Evals, Docker, Render (`render.yaml`)

---

## Quick Start

```bash
# 1. Install dependencies
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 2. (Optional) Configure an OpenAI-compatible API key in .env
# LLM_API_KEY=sk-...
# LLM_BASE_URL=https://api.openai.com/v1
# LLM_MODEL=gpt-4o-mini

# 3. Start the FastAPI server
uvicorn backend.main:app --reload --port 8000
```

- **App UI:** `http://127.0.0.1:8000`
- **Swagger / OpenAPI Docs:** `http://127.0.0.1:8000/docs`
- **Health Probe:** `http://127.0.0.1:8000/health`

---

## Running Tests & Evals

```bash
pytest -v
python3 evals/eval_scheduler.py
```

### Offline CI Eval Results (`use_llm=False`, 8 Adversarial Cases)

| Metric | Result |
| :--- | :--- |
| Structured Output Validity | **8/8 (100.0%)** |
| Zero-Overlap Compliance | **8/8 (100.0%)** |
| Fixed Commitment Safety | **8/8 (100.0%)** |
| Latency (Avg / p95) | **0.7 ms / 0.6 ms** |

---

## Author
**Yash Jha** — [Build With Yash](https://buildwithyash.site) | [GitHub](https://github.com/YashJha22)
