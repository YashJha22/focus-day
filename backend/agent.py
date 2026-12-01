"""
Focus Day Stateful Scheduling Agent (LangGraph + OpenAI SDK Structured Outputs).

Graph Topology:
    extract_and_schedule --> validate_constraints
        |-- valid -----------------------------> END
        |-- violations & retries < MAX --------> extract_and_schedule (self-correct)
        |-- violations & retries >= MAX -------> deterministic_fallback --> END
"""
import json
import logging
from typing import Any, Dict, List, Literal, Optional, TypedDict

from langgraph.graph import END, StateGraph
from openai import OpenAI

from backend.config import settings
from backend.constraints import (
    build_deterministic_schedule,
    parse_brain_dump_deterministic,
    validate_schedule_constraints,
)
from backend.schemas import ExtractedTask, FixedCommitmentIn, ScheduleItemOut

logger = logging.getLogger("focus_day.agent")


class SchedulerState(TypedDict):
    brain_dump: str
    day_start: str
    focus_minutes: int
    fixed_commitments: List[FixedCommitmentIn]
    memory_context: List[str]
    use_llm: bool
    retries: int
    violations: List[str]
    tasks: List[ExtractedTask]
    schedule: List[ScheduleItemOut]
    reasoning: str
    warnings: List[str]
    engine: Literal["langgraph_llm", "deterministic_fallback"]


def _call_llm_structured(state: SchedulerState) -> Optional[Dict[str, Any]]:
    """Invoke any OpenAI-compatible LLM endpoint with strict JSON output."""
    if not state["use_llm"] or not settings.LLM_API_KEY.strip():
        return None

    client = OpenAI(
        api_key=settings.LLM_API_KEY.strip(),
        base_url=settings.LLM_BASE_URL.strip() or "https://api.openai.com/v1",
        timeout=settings.LLM_TIMEOUT_SECONDS,
    )

    fixed_json = [c.model_dump() for c in state["fixed_commitments"]]
    feedback_section = ""
    if state["violations"]:
        feedback_section = (
            "\nPREVIOUS ATTEMPT FAILED CONSTRAINT VALIDATION. FIX ALL OF THESE VIOLATIONS:\n"
            + "\n".join(f"- {v}" for v in state["violations"])
        )

    memory_section = ""
    if state["memory_context"]:
        memory_section = "\nPAST MEMORY CONTEXT (unfinished tasks / distractions):\n" + "\n".join(
            f"- {m}" for m in state["memory_context"]
        )

    user_prompt = (
        f"Day starts at: {state['day_start']}\n"
        f"Focus block preference: {state['focus_minutes']} minutes (with 10-minute breaks).\n"
        f"Protected fixed commitments (MUST appear verbatim with kind='fixed' and NO overlaps): {json.dumps(fixed_json)}\n"
        f"{memory_section}\n"
        f"User brain dump:\n{state['brain_dump']}\n"
        f"{feedback_section}\n\n"
        'Return ONLY valid JSON matching schema: '
        '{"tasks":[{"title":"...","category":"Backend|DSA|Freelancing|Study|Admin","minutes":50,"priority":1}],'
        '"schedule":[{"kind":"task|fixed","title":"...","start":"HH:MM","end":"HH:MM","category":"...","minutes":50}],'
        '"reasoning":"brief explanation","warnings":["..."]}.'
    )

    try:
        response = client.chat.completions.create(
            model=settings.LLM_MODEL,
            temperature=0.2,
            response_format={"type": "json_object"},
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are Focus Day's scheduling agent. Output ONLY valid JSON. "
                        "Never schedule overlapping blocks, never schedule before day_start, "
                        "and always preserve every fixed commitment verbatim."
                    ),
                },
                {"role": "user", "content": user_prompt},
            ],
        )
        raw_content = response.choices[0].message.content or ""
        return json.loads(raw_content)
    except Exception as exc:
        logger.warning("LLM invocation failed, will fall back deterministically: %s", exc)
        return None


def extract_and_schedule_node(state: SchedulerState) -> Dict[str, Any]:
    """Node 1: Call LLM for structured extraction & scheduling (or trigger fallback)."""
    payload = _call_llm_structured(state)
    if not payload or not isinstance(payload.get("tasks"), list) or not isinstance(payload.get("schedule"), list):
        return {
            "violations": ["LLM unavailable or returned invalid JSON structure."],
            "retries": settings.MAX_AGENT_RETRIES,  # jump directly to deterministic fallback
        }

    try:
        tasks = [
            ExtractedTask(
                title=str(t.get("title", "Untitled Task"))[:200],
                category=t.get("category") if t.get("category") in {"Backend", "DSA", "Freelancing", "Study", "Admin"} else "Study",
                minutes=max(5, min(240, int(t.get("minutes", state["focus_minutes"])))),
                priority=max(1, int(t.get("priority", idx + 1))),
            )
            for idx, t in enumerate(payload["tasks"])
        ]
        schedule = [
            ScheduleItemOut(
                kind="fixed" if s.get("kind") == "fixed" else "task",
                title=str(s.get("title", "Block"))[:200],
                start=str(s.get("start", "")),
                end=str(s.get("end", "")),
                category=str(s.get("category", "Study")),
                minutes=max(5, int(s.get("minutes", state["focus_minutes"]))),
            )
            for s in payload["schedule"]
        ]
        return {
            "tasks": tasks,
            "schedule": schedule,
            "reasoning": str(payload.get("reasoning", "Scheduled by Focus Day LangGraph agent.")),
            "warnings": [str(w) for w in payload.get("warnings", []) if w],
            "engine": "langgraph_llm",
        }
    except Exception as exc:
        return {
            "violations": [f"Schema validation error: {exc}"],
            "retries": state["retries"] + 1,
        }


def validate_constraints_node(state: SchedulerState) -> Dict[str, Any]:
    """Node 2: Deterministic Python constraint verifier tool."""
    if not state.get("schedule"):
        return {
            "violations": state.get("violations") or ["Empty schedule."],
            "retries": state["retries"] + 1,
        }

    violations = validate_schedule_constraints(
        schedule=state["schedule"],
        fixed_commitments=state["fixed_commitments"],
        day_start=state["day_start"],
    )
    if violations:
        return {"violations": violations, "retries": state["retries"] + 1}
    return {"violations": []}


def deterministic_fallback_node(state: SchedulerState) -> Dict[str, Any]:
    """Node 3: Guaranteed collision-free deterministic constraint solver fallback."""
    tasks = state.get("tasks") or parse_brain_dump_deterministic(
        state["brain_dump"], default_focus=state["focus_minutes"]
    )
    schedule, warnings = build_deterministic_schedule(
        tasks=tasks,
        fixed_commitments=state["fixed_commitments"],
        day_start=state["day_start"],
        focus_minutes=state["focus_minutes"],
    )
    reason = (
        "Generated via deterministic constraint solver with guaranteed zero overlaps and protected fixed commitments."
    )
    return {
        "tasks": tasks,
        "schedule": schedule,
        "reasoning": reason,
        "warnings": warnings,
        "violations": [],
        "engine": "deterministic_fallback",
    }


def route_after_validation(state: SchedulerState) -> str:
    if not state["violations"]:
        return "done"
    if state["retries"] <= settings.MAX_AGENT_RETRIES and state["use_llm"] and settings.LLM_API_KEY.strip():
        return "retry"
    return "fallback"


def build_scheduler_graph():
    graph = StateGraph(SchedulerState)
    graph.add_node("extract_and_schedule", extract_and_schedule_node)
    graph.add_node("validate_constraints", validate_constraints_node)
    graph.add_node("deterministic_fallback", deterministic_fallback_node)

    graph.set_entry_point("extract_and_schedule")
    graph.add_edge("extract_and_schedule", "validate_constraints")
    graph.add_conditional_edges(
        "validate_constraints",
        route_after_validation,
        {
            "done": END,
            "retry": "extract_and_schedule",
            "fallback": "deterministic_fallback",
        },
    )
    graph.add_edge("deterministic_fallback", END)
    return graph.compile()


scheduler_agent = build_scheduler_graph()


def run_scheduling_agent(
    brain_dump: str,
    day_start: str,
    focus_minutes: int,
    fixed_commitments: List[FixedCommitmentIn],
    memory_context: List[str],
    use_llm: bool = True,
) -> SchedulerState:
    initial_state: SchedulerState = {
        "brain_dump": brain_dump,
        "day_start": day_start,
        "focus_minutes": focus_minutes,
        "fixed_commitments": fixed_commitments,
        "memory_context": memory_context,
        "use_llm": use_llm,
        "retries": 0,
        "violations": [],
        "tasks": [],
        "schedule": [],
        "reasoning": "",
        "warnings": [],
        "engine": "deterministic_fallback",
    }
    return scheduler_agent.invoke(initial_state)
