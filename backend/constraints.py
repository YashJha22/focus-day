"""
Deterministic constraint solver and schedule validator tool.
FDE principle: LLMs reason and prioritize; deterministic Python code enforces
calendar math, zero-overlap guarantees, and fixed-commitment protection.
"""
import re
from typing import Dict, List, Tuple

from backend.schemas import ExtractedTask, FixedCommitmentIn, ScheduleItemOut


def time_to_minutes(hhmm: str) -> int:
    h, m = hhmm.strip().split(":")
    return int(h) * 60 + int(m)


def minutes_to_time(total_minutes: int) -> str:
    clamped = total_minutes % (24 * 60)
    return f"{clamped // 60:02d}:{clamped % 60:02d}"


def infer_category(title: str) -> str:
    low = title.lower()
    if re.search(r"dsa|leetcode|algorithm|graph|dp\b|tree|two.?sum|binary.?search", low):
        return "DSA"
    if re.search(r"client|outreach|freelanc|invoice|proposal|email|call", low):
        return "Freelancing"
    if re.search(r"backend|api|fastapi|database|sql|docker|deploy|server|agent|rag|llm", low):
        return "Backend"
    if re.search(r"admin|review|pr\b|sync|cleanup|plan", low):
        return "Admin"
    return "Study"


def infer_minutes(title: str, default_focus: int = 50) -> int:
    low = title.lower()
    explicit = re.search(r"(\d+)\s*(?:min|mins|minutes|m\b)", low)
    if explicit:
        return max(10, min(180, int(explicit.group(1))))
    if re.search(r"quick|reply|email|check|ping|send", low):
        return 25
    if re.search(r"build|implement|project|architecture|refactor|pipeline", low):
        return max(default_focus, 60)
    return default_focus


def parse_brain_dump_deterministic(raw_text: str, default_focus: int = 50) -> List[ExtractedTask]:
    chunks = re.split(
        r"\n+|;+|,(?=\s*(?:solve|finish|build|continue|send|write|study|do|complete|implement|review|work|practice|prepare|learn|fix|deploy|test)\b)",
        raw_text.strip(),
        flags=re.IGNORECASE,
    )
    tasks: List[ExtractedTask] = []
    for idx, chunk in enumerate(chunks):
        cleaned = re.sub(r"^(?:[-*•]|\d+[.)])\s*", "", chunk.strip()).strip()
        if not cleaned:
            continue
        tasks.append(
            ExtractedTask(
                title=cleaned[:200],
                category=infer_category(cleaned),  # type: ignore[arg-type]
                minutes=infer_minutes(cleaned, default_focus=default_focus),
                priority=idx + 1,
            )
        )
    return tasks


def build_deterministic_schedule(
    tasks: List[ExtractedTask],
    fixed_commitments: List[FixedCommitmentIn],
    day_start: str = "09:00",
    focus_minutes: int = 50,
    break_minutes: int = 10,
) -> Tuple[List[ScheduleItemOut], List[str]]:
    """Construct a guaranteed collision-free schedule around fixed commitments."""
    warnings: List[str] = []
    cursor = time_to_minutes(day_start)
    end_of_day = 23 * 60

    sorted_fixed = sorted(fixed_commitments, key=lambda c: time_to_minutes(c.start))
    schedule: List[ScheduleItemOut] = []
    remaining_tasks = list(sorted(tasks, key=lambda t: t.priority))

    for commitment in sorted_fixed:
        f_start = time_to_minutes(commitment.start)
        f_end = time_to_minutes(commitment.end)
        if f_end <= f_start:
            warnings.append(f"Skipped invalid fixed commitment '{commitment.title}' (end <= start).")
            continue

        # Schedule tasks that fit cleanly before this commitment
        while remaining_tasks and cursor < f_start:
            next_task = remaining_tasks[0]
            block_len = max(15, min(next_task.minutes, focus_minutes))
            if cursor + block_len > f_start:
                break
            schedule.append(
                ScheduleItemOut(
                    kind="task",
                    title=next_task.title,
                    start=minutes_to_time(cursor),
                    end=minutes_to_time(cursor + block_len),
                    category=next_task.category,
                    minutes=block_len,
                )
            )
            cursor += block_len
            remaining_tasks.pop(0)
            if cursor + break_minutes <= f_start:
                cursor += break_minutes

        if f_start < cursor:
            warnings.append(f"Fixed commitment '{commitment.title}' overlaps an earlier block.")

        schedule.append(
            ScheduleItemOut(
                kind="fixed",
                title=commitment.title,
                start=commitment.start,
                end=commitment.end,
                category="Fixed",
                minutes=f_end - f_start,
            )
        )
        cursor = max(cursor, f_end)
        if cursor + break_minutes <= end_of_day:
            cursor += break_minutes

    # Schedule remaining tasks after all fixed commitments
    for task in remaining_tasks:
        block_len = max(15, min(task.minutes, focus_minutes))
        if cursor + block_len > end_of_day:
            warnings.append(f"Deferred '{task.title}' — exceeds available hours before 23:00.")
            continue
        schedule.append(
            ScheduleItemOut(
                kind="task",
                title=task.title,
                start=minutes_to_time(cursor),
                end=minutes_to_time(cursor + block_len),
                category=task.category,
                minutes=block_len,
            )
        )
        cursor += block_len + break_minutes

    schedule.sort(key=lambda item: time_to_minutes(item.start))
    return schedule, warnings


def validate_schedule_constraints(
    schedule: List[ScheduleItemOut],
    fixed_commitments: List[FixedCommitmentIn],
    day_start: str,
) -> List[str]:
    """
    Deterministic validator called inside the LangGraph agent loop.
    Returns a list of constraint violations (empty list == valid schedule).
    """
    violations: List[str] = []
    if not schedule:
        return ["Schedule is empty."]

    start_limit = time_to_minutes(day_start)
    intervals: List[Tuple[int, int, str]] = []

    for item in schedule:
        try:
            s_min = time_to_minutes(item.start)
            e_min = time_to_minutes(item.end)
        except Exception:
            violations.append(f"Invalid HH:MM time format in '{item.title}'.")
            continue

        if e_min <= s_min:
            violations.append(f"Block '{item.title}' has end time <= start time ({item.start}-{item.end}).")
        if item.kind == "task" and s_min < start_limit:
            violations.append(f"Task '{item.title}' scheduled before day start {day_start} ({item.start}).")
        intervals.append((s_min, e_min, item.title))

    # Check pairwise overlaps
    intervals.sort(key=lambda x: x[0])
    for i in range(1, len(intervals)):
        prev_s, prev_e, prev_title = intervals[i - 1]
        curr_s, curr_e, curr_title = intervals[i]
        if curr_s < prev_e:
            violations.append(
                f"Overlap detected between '{prev_title}' (ends {minutes_to_time(prev_e)}) "
                f"and '{curr_title}' (starts {minutes_to_time(curr_s)})."
            )

    # Check every fixed commitment is preserved intact
    fixed_map: Dict[Tuple[str, str], str] = {(c.start, c.end): c.title.lower() for c in fixed_commitments}
    scheduled_fixed = {(item.start, item.end) for item in schedule if item.kind == "fixed"}
    for (f_start, f_end), title in fixed_map.items():
        if (f_start, f_end) not in scheduled_fixed:
            violations.append(f"Missing protected fixed commitment '{title}' ({f_start}-{f_end}).")

    return violations
