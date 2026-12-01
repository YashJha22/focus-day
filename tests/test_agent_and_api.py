"""
Automated Pytest suite for Focus Day:
- Health & CRUD API endpoints
- Deterministic constraint solver & overlap detection
- LangGraph multi-step agent loop (including self-correction retry + fallback)
- Multi-day SQLite memory retrieval
"""
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.agent import run_scheduling_agent
from backend.constraints import build_deterministic_schedule, validate_schedule_constraints
from backend.database import Base, get_db
from backend.main import app
from backend.schemas import ExtractedTask, FixedCommitmentIn, ScheduleItemOut


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def test_health_endpoint(client):
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["app"] == "Focus Day"


def test_deterministic_schedule_has_zero_overlaps_and_protects_fixed():
    tasks = [
        ExtractedTask(title="Solve 2 DSA DP problems", category="DSA", minutes=50, priority=1),
        ExtractedTask(title="Build FastAPI auth endpoints", category="Backend", minutes=50, priority=2),
        ExtractedTask(title="Send client outreach", category="Freelancing", minutes=25, priority=3),
    ]
    fixed = [
        FixedCommitmentIn(title="Gym", start="10:30", end="12:00"),
        FixedCommitmentIn(title="Client Sync", start="14:00", end="14:45"),
    ]
    schedule, warnings = build_deterministic_schedule(tasks, fixed, day_start="09:00", focus_minutes=50)
    violations = validate_schedule_constraints(schedule, fixed, day_start="09:00")
    assert violations == []
    assert any(item.kind == "fixed" and item.title == "Gym" for item in schedule)
    assert any(item.kind == "fixed" and item.title == "Client Sync" for item in schedule)


def test_constraint_validator_catches_overlaps_and_missing_fixed():
    fixed = [FixedCommitmentIn(title="Standup", start="10:00", end="10:30")]
    bad_schedule = [
        ScheduleItemOut(kind="task", title="Task A", start="09:30", end="10:15", category="Backend", minutes=45),
        ScheduleItemOut(kind="task", title="Task B", start="10:00", end="10:50", category="DSA", minutes=50),
    ]
    violations = validate_schedule_constraints(bad_schedule, fixed, day_start="09:00")
    assert any("Overlap detected" in v for v in violations)
    assert any("Missing protected fixed commitment" in v for v in violations)


def test_langgraph_agent_self_corrects_on_overlap_violation():
    """Verify the LangGraph loop catches an LLM overlap on attempt 1 and self-corrects on attempt 2."""
    bad_llm_output = {
        "tasks": [{"title": "Build API", "category": "Backend", "minutes": 50, "priority": 1}],
        "schedule": [
            {"kind": "task", "title": "Build API", "start": "09:30", "end": "10:20", "category": "Backend", "minutes": 50},
            {"kind": "fixed", "title": "Standup", "start": "10:00", "end": "10:30", "category": "Fixed", "minutes": 30},
        ],
        "reasoning": "First draft",
        "warnings": [],
    }
    fixed_llm_output = {
        "tasks": [{"title": "Build API", "category": "Backend", "minutes": 50, "priority": 1}],
        "schedule": [
            {"kind": "fixed", "title": "Standup", "start": "10:00", "end": "10:30", "category": "Fixed", "minutes": 30},
            {"kind": "task", "title": "Build API", "start": "10:40", "end": "11:30", "category": "Backend", "minutes": 50},
        ],
        "reasoning": "Corrected overlap around Standup",
        "warnings": [],
    }

    with (
        patch("backend.agent.settings.LLM_API_KEY", "test-key"),
        patch("backend.agent._call_llm_structured", side_effect=[bad_llm_output, fixed_llm_output]) as mock_llm,
    ):
        state = run_scheduling_agent(
            brain_dump="Build API",
            day_start="09:00",
            focus_minutes=50,
            fixed_commitments=[FixedCommitmentIn(title="Standup", start="10:00", end="10:30")],
            memory_context=[],
            use_llm=True,
        )

    assert mock_llm.call_count == 2
    assert state["engine"] == "langgraph_llm"
    assert state["violations"] == []
    assert state["retries"] == 1


def test_api_plan_generate_persists_and_uses_multi_day_memory(client):
    # Day 1: generate plan and log a distraction, leaving tasks unfinished
    res1 = client.post(
        "/api/plan/generate",
        json={
            "plan_date": "2026-12-01",
            "brain_dump": "Implement FastAPI auth\nSolve 2 LeetCode DP problems",
            "day_start": "09:00",
            "focus_minutes": 50,
            "fixed_commitments": [{"title": "Gym", "start": "14:00", "end": "15:30"}],
            "use_llm": False,
        },
    )
    assert res1.status_code == 200
    body1 = res1.json()
    assert len(body1["tasks"]) == 2
    assert any(b["kind"] == "fixed" and b["title"] == "Gym" for b in body1["schedule"])

    # Log distraction on Day 1
    d_res = client.post("/api/day/2026-12-01/distractions", json={"text": "Checked phone notifications"})
    assert d_res.status_code == 200

    # Day 2: agent automatically pulls Day 1 unfinished tasks + distractions into memory_context
    res2 = client.post(
        "/api/plan/generate",
        json={
            "plan_date": "2026-12-02",
            "brain_dump": "Write Pytest suite",
            "day_start": "09:00",
            "focus_minutes": 50,
            "fixed_commitments": [],
            "use_llm": False,
        },
    )
    assert res2.status_code == 200
    body2 = res2.json()
    assert any("Unfinished tasks from 2026-12-01" in m for m in body2["memory_context_used"])
    assert any("Checked phone notifications" in m for m in body2["memory_context_used"])


def test_task_crud_and_review_endpoints(client):
    add = client.post(
        "/api/day/2026-12-03/tasks",
        json={"title": "Deploy Docker container", "category": "Backend", "estimated_minutes": 40},
    )
    assert add.status_code == 200
    task_id = add.json()["id"]

    patch_res = client.patch(f"/api/tasks/{task_id}", json={"done": True})
    assert patch_res.status_code == 200
    assert patch_res.json()["done"] is True

    rev = client.post(
        "/api/day/2026-12-03/review",
        json={"wins": "Deployed cleanly", "blockers": "None", "focused_seconds": 3600, "completed_sessions": 2},
    )
    assert rev.status_code == 200
    assert rev.json()["is_finished"] is True
    assert rev.json()["focused_seconds"] == 3600

    delete_res = client.delete(f"/api/tasks/{task_id}")
    assert delete_res.status_code == 200
