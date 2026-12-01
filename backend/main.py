from contextlib import asynccontextmanager
from datetime import date, datetime
from pathlib import Path
from typing import List, Optional

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from backend.agent import run_scheduling_agent
from backend.config import ROOT_DIR, settings
from backend.database import get_db, init_db
from backend.models import DailyPlan, Distraction, FixedCommitment, ScheduleBlock, Task
from backend.schemas import (
    DayStateOut,
    DistractionCreate,
    DistractionOut,
    FixedCommitmentIn,
    PlanGenerateRequest,
    PlanGenerateResponse,
    ReviewUpdate,
    ScheduleItemOut,
    TaskCreate,
    TaskOut,
    TaskUpdate,
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Focus Day API",
    description="Agentic AI Daily Scheduling Microservice powered by FastAPI, LangGraph, and SQLAlchemy 2.0",
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


def _today_str() -> str:
    return date.today().isoformat()


def _get_or_create_plan(db: Session, plan_date: str) -> DailyPlan:
    plan = db.query(DailyPlan).filter(DailyPlan.plan_date == plan_date).first()
    if not plan:
        plan = DailyPlan(plan_date=plan_date)
        db.add(plan)
        db.commit()
        db.refresh(plan)
    return plan


def _retrieve_memory_context(db: Session, current_date: str) -> List[str]:
    """Retrieve recent unfinished tasks and distraction patterns for agent memory."""
    memory: List[str] = []
    previous_plan = (
        db.query(DailyPlan)
        .filter(DailyPlan.plan_date < current_date)
        .order_by(DailyPlan.plan_date.desc())
        .first()
    )
    if not previous_plan:
        return memory

    unfinished = [t.title for t in previous_plan.tasks if not t.done][:5]
    if unfinished:
        memory.append(f"Unfinished tasks from {previous_plan.plan_date}: " + "; ".join(unfinished))
    if previous_plan.distractions:
        recent_distractions = [d.text for d in previous_plan.distractions[:3]]
        memory.append(f"Recent distraction triggers: " + "; ".join(recent_distractions))
    return memory


def _serialize_day(plan: DailyPlan) -> DayStateOut:
    return DayStateOut(
        plan_date=plan.plan_date,
        day_start=plan.day_start,
        focus_minutes=plan.focus_minutes,
        focused_seconds=plan.focused_seconds,
        completed_sessions=plan.completed_sessions,
        reasoning=plan.reasoning,
        wins=plan.wins,
        blockers=plan.blockers,
        is_finished=plan.is_finished,
        tasks=[TaskOut.model_validate(t) for t in plan.tasks],
        fixed_commitments=[
            FixedCommitmentIn(title=f.title, start=f.start_time, end=f.end_time)
            for f in plan.fixed_commitments
        ],
        schedule=[
            ScheduleItemOut(
                kind="fixed" if s.kind == "fixed" else "task",
                title=s.title,
                start=s.start_time,
                end=s.end_time,
                category=s.category,
                minutes=s.minutes,
                task_id=s.task_id,
            )
            for s in plan.schedule_blocks
        ],
        distractions=[DistractionOut.model_validate(d) for d in plan.distractions],
    )


@app.get("/health")
def health():
    return {"status": "ok", "app": settings.APP_NAME, "version": settings.APP_VERSION}


@app.get("/api/day/{plan_date}", response_model=DayStateOut)
def get_day(plan_date: str, db: Session = Depends(get_db)):
    plan = _get_or_create_plan(db, plan_date)
    return _serialize_day(plan)


@app.post("/api/plan/generate", response_model=PlanGenerateResponse)
def generate_plan(req: PlanGenerateRequest, db: Session = Depends(get_db)):
    plan_date = req.plan_date or _today_str()
    memory_context = _retrieve_memory_context(db, plan_date)

    result = run_scheduling_agent(
        brain_dump=req.brain_dump,
        day_start=req.day_start,
        focus_minutes=req.focus_minutes,
        fixed_commitments=req.fixed_commitments,
        memory_context=memory_context,
        use_llm=req.use_llm,
    )

    # Persist plan, tasks, fixed commitments, and schedule blocks
    plan = _get_or_create_plan(db, plan_date)
    plan.day_start = req.day_start
    plan.focus_minutes = req.focus_minutes
    plan.reasoning = result["reasoning"]
    plan.is_finished = False

    db.query(ScheduleBlock).filter(ScheduleBlock.plan_id == plan.id).delete()
    db.query(Task).filter(Task.plan_id == plan.id).delete()
    db.query(FixedCommitment).filter(FixedCommitment.plan_id == plan.id).delete()
    db.flush()

    title_to_task_id = {}
    for extracted in result["tasks"]:
        task_row = Task(
            plan_id=plan.id,
            title=extracted.title,
            category=extracted.category,
            estimated_minutes=extracted.minutes,
            priority=extracted.priority,
            done=False,
        )
        db.add(task_row)
        db.flush()
        title_to_task_id[extracted.title] = task_row.id

    for fc in req.fixed_commitments:
        db.add(FixedCommitment(plan_id=plan.id, title=fc.title, start_time=fc.start, end_time=fc.end))

    persisted_schedule: List[ScheduleItemOut] = []
    for block in result["schedule"]:
        matched_task_id: Optional[int] = title_to_task_id.get(block.title) if block.kind == "task" else None
        db.add(
            ScheduleBlock(
                plan_id=plan.id,
                task_id=matched_task_id,
                kind=block.kind,
                title=block.title,
                category=block.category,
                start_time=block.start,
                end_time=block.end,
                minutes=block.minutes,
            )
        )
        persisted_schedule.append(block.model_copy(update={"task_id": matched_task_id}))

    db.commit()

    return PlanGenerateResponse(
        plan_date=plan_date,
        engine=result["engine"],
        retries=result["retries"],
        reasoning=result["reasoning"],
        warnings=result["warnings"],
        memory_context_used=memory_context,
        tasks=result["tasks"],
        schedule=persisted_schedule,
    )


@app.post("/api/day/{plan_date}/tasks", response_model=TaskOut)
def add_task(plan_date: str, body: TaskCreate, db: Session = Depends(get_db)):
    plan = _get_or_create_plan(db, plan_date)
    task = Task(
        plan_id=plan.id,
        title=body.title,
        category=body.category,
        estimated_minutes=body.estimated_minutes,
        priority=len(plan.tasks) + 1,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return TaskOut.model_validate(task)


@app.patch("/api/tasks/{task_id}", response_model=TaskOut)
def update_task(task_id: int, body: TaskUpdate, db: Session = Depends(get_db)):
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if body.done is not None:
        task.done = body.done
    if body.title is not None:
        task.title = body.title
    db.commit()
    db.refresh(task)
    return TaskOut.model_validate(task)


@app.delete("/api/tasks/{task_id}")
def delete_task(task_id: int, db: Session = Depends(get_db)):
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    db.delete(task)
    db.commit()
    return {"deleted": True, "task_id": task_id}


@app.post("/api/day/{plan_date}/distractions", response_model=DistractionOut)
def log_distraction(plan_date: str, body: DistractionCreate, db: Session = Depends(get_db)):
    plan = _get_or_create_plan(db, plan_date)
    item = Distraction(
        plan_id=plan.id,
        text=body.text,
        logged_time=datetime.now().strftime("%I:%M %p"),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return DistractionOut.model_validate(item)


@app.post("/api/day/{plan_date}/review", response_model=DayStateOut)
def save_review(plan_date: str, body: ReviewUpdate, db: Session = Depends(get_db)):
    plan = _get_or_create_plan(db, plan_date)
    plan.wins = body.wins
    plan.blockers = body.blockers
    if body.focused_seconds is not None:
        plan.focused_seconds = body.focused_seconds
    if body.completed_sessions is not None:
        plan.completed_sessions = body.completed_sessions
    plan.is_finished = body.is_finished
    db.commit()
    db.refresh(plan)
    return _serialize_day(plan)


@app.get("/")
def serve_frontend():
    index_path = Path(ROOT_DIR) / "index.html"
    if index_path.exists():
        return FileResponse(index_path)
    return {"message": "Focus Day API is running. Visit /docs for interactive API documentation."}
