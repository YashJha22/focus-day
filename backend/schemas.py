from typing import List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator

TaskCategory = Literal["Backend", "DSA", "Freelancing", "Study", "Admin"]


def _validate_hhmm(value: str) -> str:
    parts = value.strip().split(":")
    if len(parts) != 2 or not all(p.isdigit() for p in parts):
        raise ValueError("Time must be in 24-hour HH:MM format")
    h, m = int(parts[0]), int(parts[1])
    if not (0 <= h <= 23 and 0 <= m <= 59):
        raise ValueError("Time out of range (00:00-23:59)")
    return f"{h:02d}:{m:02d}"


class FixedCommitmentIn(BaseModel):
    title: str = Field(..., min_length=1, max_length=160)
    start: str = Field(..., description="24-hour HH:MM")
    end: str = Field(..., description="24-hour HH:MM")

    @field_validator("start", "end")
    @classmethod
    def check_time(cls, v: str) -> str:
        return _validate_hhmm(v)


class ExtractedTask(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    category: TaskCategory = "Study"
    minutes: int = Field(default=50, ge=5, le=240)
    priority: int = Field(default=1, ge=1, le=50)


class ScheduleItemOut(BaseModel):
    kind: Literal["task", "fixed"]
    title: str
    start: str
    end: str
    category: str = "Study"
    minutes: int = 50
    task_id: Optional[int] = None


class PlanGenerateRequest(BaseModel):
    brain_dump: str = Field(..., min_length=1, max_length=5000)
    plan_date: Optional[str] = None  # YYYY-MM-DD, defaults to today
    day_start: str = "09:00"
    focus_minutes: int = Field(default=50, ge=15, le=90)
    fixed_commitments: List[FixedCommitmentIn] = Field(default_factory=list)
    use_llm: bool = True

    @field_validator("day_start")
    @classmethod
    def check_start(cls, v: str) -> str:
        return _validate_hhmm(v)


class PlanGenerateResponse(BaseModel):
    plan_date: str
    engine: Literal["langgraph_llm", "deterministic_fallback"]
    retries: int
    reasoning: str
    warnings: List[str]
    memory_context_used: List[str]
    tasks: List[ExtractedTask]
    schedule: List[ScheduleItemOut]


class TaskCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    category: TaskCategory = "Backend"
    estimated_minutes: int = Field(default=50, ge=5, le=600)


class TaskUpdate(BaseModel):
    done: Optional[bool] = None
    title: Optional[str] = None


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    category: str
    estimated_minutes: int
    priority: int
    done: bool
    carried_over: bool


class DistractionCreate(BaseModel):
    text: str = Field(..., min_length=1, max_length=240)


class DistractionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    text: str
    logged_time: str


class ReviewUpdate(BaseModel):
    wins: str = ""
    blockers: str = ""
    focused_seconds: Optional[int] = None
    completed_sessions: Optional[int] = None
    is_finished: bool = True


class DayStateOut(BaseModel):
    plan_date: str
    day_start: str
    focus_minutes: int
    focused_seconds: int
    completed_sessions: int
    reasoning: str
    wins: str
    blockers: str
    is_finished: bool
    tasks: List[TaskOut]
    fixed_commitments: List[FixedCommitmentIn]
    schedule: List[ScheduleItemOut]
    distractions: List[DistractionOut]
