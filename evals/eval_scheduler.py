#!/usr/bin/env python3
"""
Automated Evaluation Suite (Evals) for Focus Day Scheduling Agent.
Benchmarks 10 messy, adversarial real-world brain dumps on:
  1. Valid structured output rate (%)
  2. Zero-overlap constraint compliance (%)
  3. Fixed commitment preservation rate (%)
  4. Latency (avg and p95 ms)
"""
import statistics
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.agent import run_scheduling_agent
from backend.constraints import validate_schedule_constraints
from backend.schemas import FixedCommitmentIn

EVAL_CASES: List[Dict[str, Any]] = [
    {
        "name": "Standard engineering day with gym & client call",
        "brain_dump": "Solve 2 LeetCode DP problems\nImplement FastAPI auth endpoints\nSend client outreach emails\nWrite Pytest unit tests",
        "day_start": "09:00",
        "focus_minutes": 50,
        "fixed": [
            FixedCommitmentIn(title="Gym", start="14:00", end="15:30"),
            FixedCommitmentIn(title="Client Call", start="17:00", end="17:45"),
        ],
    },
    {
        "name": "Comma-separated messy brain dump",
        "brain_dump": "solve two sum and coin change, build docker file, send proposal email, review PRs",
        "day_start": "10:00",
        "focus_minutes": 40,
        "fixed": [FixedCommitmentIn(title="Lunch", start="13:00", end="13:45")],
    },
    {
        "name": "Tight morning commitments",
        "brain_dump": "- Refactor SQLAlchemy models\n- Add Alembic migration\n- Study system design",
        "day_start": "08:30",
        "focus_minutes": 25,
        "fixed": [
            FixedCommitmentIn(title="Standup", start="09:00", end="09:30"),
            FixedCommitmentIn(title="Design Review", start="10:00", end="11:00"),
        ],
    },
    {
        "name": "Overloaded day (must defer gracefully before 23:00)",
        "brain_dump": "\n".join([f"Deep backend task {i} (60 min)" for i in range(1, 14)]),
        "day_start": "10:00",
        "focus_minutes": 60,
        "fixed": [FixedCommitmentIn(title="Dinner", start="20:00", end="21:00")],
    },
    {
        "name": "Numbered list with explicit minute hints",
        "brain_dump": "1. Quick reply to recruiter (15 min)\n2. Implement RAG evals (90 min)\n3. Study OS scheduling (45 min)",
        "day_start": "09:30",
        "focus_minutes": 50,
        "fixed": [],
    },
    {
        "name": "Back-to-back afternoon meetings",
        "brain_dump": "Build LangGraph validator\nWrite README docs\nTest Render health probe",
        "day_start": "09:00",
        "focus_minutes": 50,
        "fixed": [
            FixedCommitmentIn(title="Sync 1", start="13:00", end="14:00"),
            FixedCommitmentIn(title="Sync 2", start="14:00", end="15:00"),
        ],
    },
    {
        "name": "Single high-focus deep work block",
        "brain_dump": "Architect multi-tenant PostgreSQL schema for client project",
        "day_start": "11:00",
        "focus_minutes": 90,
        "fixed": [],
    },
    {
        "name": "Late afternoon start",
        "brain_dump": "Practice binary search problems\nFix CORS middleware\nSend weekly status update",
        "day_start": "16:00",
        "focus_minutes": 45,
        "fixed": [FixedCommitmentIn(title="Evening Walk", start="18:30", end="19:15")],
    },
]


def run_evals(use_llm: bool = False) -> int:
    latencies_ms: List[float] = []
    valid_json_count = 0
    zero_overlap_count = 0
    fixed_preserved_count = 0

    print(f"Running Focus Day Scheduler Evals ({len(EVAL_CASES)} cases, use_llm={use_llm})...\n")
    for idx, case in enumerate(EVAL_CASES, start=1):
        t0 = time.perf_counter()
        result = run_scheduling_agent(
            brain_dump=case["brain_dump"],
            day_start=case["day_start"],
            focus_minutes=case["focus_minutes"],
            fixed_commitments=case["fixed"],
            memory_context=[],
            use_llm=use_llm,
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000
        latencies_ms.append(elapsed_ms)

        has_output = bool(result["tasks"]) and bool(result["schedule"])
        violations = validate_schedule_constraints(result["schedule"], case["fixed"], case["day_start"])
        has_overlap = any("Overlap" in v for v in violations)
        missing_fixed = any("Missing protected fixed" in v for v in violations)

        if has_output:
            valid_json_count += 1
        if not has_overlap and not violations:
            zero_overlap_count += 1
        if not missing_fixed:
            fixed_preserved_count += 1

        status = "PASS" if (has_output and not violations) else f"FAIL ({violations})"
        print(f"  [{idx:02d}] {case['name']:<48} | {elapsed_ms:6.1f} ms | {result['engine']:<22} | {status}")

    n = len(EVAL_CASES)
    sorted_lat = sorted(latencies_ms)
    p95 = sorted_lat[max(0, int(0.95 * n) - 1)]

    print("\n=== EVAL SUMMARY ===")
    print(f"Structured Output Validity : {valid_json_count}/{n} ({valid_json_count / n * 100:.1f}%)")
    print(f"Zero-Overlap Compliance    : {zero_overlap_count}/{n} ({zero_overlap_count / n * 100:.1f}%)")
    print(f"Fixed Commitment Safety    : {fixed_preserved_count}/{n} ({fixed_preserved_count / n * 100:.1f}%)")
    print(f"Latency Avg / p95          : {statistics.mean(latencies_ms):.1f} ms / {p95:.1f} ms")

    return 0 if (valid_json_count == n and zero_overlap_count == n and fixed_preserved_count == n) else 1


if __name__ == "__main__":
    sys.exit(run_evals(use_llm="--llm" in sys.argv))
