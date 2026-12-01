from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from backend.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class DailyPlan(Base):
    __tablename__ = "daily_plans"

    id = Column(Integer, primary_key=True, index=True)
    plan_date = Column(String(10), unique=True, index=True, nullable=False)  # YYYY-MM-DD
    day_start = Column(String(5), default="09:00", nullable=False)
    focus_minutes = Column(Integer, default=50, nullable=False)
    focused_seconds = Column(Integer, default=0, nullable=False)
    completed_sessions = Column(Integer, default=0, nullable=False)
    reasoning = Column(Text, default="", nullable=False)
    wins = Column(Text, default="", nullable=False)
    blockers = Column(Text, default="", nullable=False)
    is_finished = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    tasks = relationship("Task", back_populates="plan", cascade="all, delete-orphan", order_by="Task.priority")
    fixed_commitments = relationship(
        "FixedCommitment", back_populates="plan", cascade="all, delete-orphan", order_by="FixedCommitment.start_time"
    )
    schedule_blocks = relationship(
        "ScheduleBlock", back_populates="plan", cascade="all, delete-orphan", order_by="ScheduleBlock.start_time"
    )
    distractions = relationship(
        "Distraction", back_populates="plan", cascade="all, delete-orphan", order_by="Distraction.logged_at.desc()"
    )


class Task(Base):
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, index=True)
    plan_id = Column(Integer, ForeignKey("daily_plans.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    category = Column(String(40), default="Backend", nullable=False)
    estimated_minutes = Column(Integer, default=50, nullable=False)
    priority = Column(Integer, default=1, nullable=False)
    done = Column(Boolean, default=False, nullable=False)
    carried_over = Column(Boolean, default=False, nullable=False)

    plan = relationship("DailyPlan", back_populates="tasks")


class FixedCommitment(Base):
    __tablename__ = "fixed_commitments"

    id = Column(Integer, primary_key=True, index=True)
    plan_id = Column(Integer, ForeignKey("daily_plans.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(160), nullable=False)
    start_time = Column(String(5), nullable=False)  # HH:MM
    end_time = Column(String(5), nullable=False)    # HH:MM

    plan = relationship("DailyPlan", back_populates="fixed_commitments")


class ScheduleBlock(Base):
    __tablename__ = "schedule_blocks"

    id = Column(Integer, primary_key=True, index=True)
    plan_id = Column(Integer, ForeignKey("daily_plans.id", ondelete="CASCADE"), nullable=False, index=True)
    task_id = Column(Integer, ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True)
    kind = Column(String(20), nullable=False)  # "task" | "fixed"
    title = Column(String(200), nullable=False)
    category = Column(String(40), default="Study", nullable=False)
    start_time = Column(String(5), nullable=False)
    end_time = Column(String(5), nullable=False)
    minutes = Column(Integer, default=50, nullable=False)

    plan = relationship("DailyPlan", back_populates="schedule_blocks")


class Distraction(Base):
    __tablename__ = "distractions"

    id = Column(Integer, primary_key=True, index=True)
    plan_id = Column(Integer, ForeignKey("daily_plans.id", ondelete="CASCADE"), nullable=False, index=True)
    text = Column(String(240), nullable=False)
    logged_time = Column(String(20), nullable=False)
    logged_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    plan = relationship("DailyPlan", back_populates="distractions")
