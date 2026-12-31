from backend.constraints import (
    infer_category,
    infer_minutes,
    minutes_to_time,
    parse_brain_dump_deterministic,
    time_to_minutes,
)


def test_time_roundtrip():
    assert time_to_minutes("09:30") == 570
    assert minutes_to_time(570) == "09:30"
    assert minutes_to_time(25 * 60) == "01:00"


def test_infer_category_keywords():
    assert infer_category("Solve 2 LeetCode graph problems") == "DSA"
    assert infer_category("Send client proposal and invoice") == "Freelancing"
    assert infer_category("Deploy FastAPI backend to Docker") == "Backend"
    assert infer_category("Review PR and plan sprint") == "Admin"
    assert infer_category("Read system design notes") == "Study"


def test_infer_minutes_bounds_and_cues():
    assert infer_minutes("Quick email reply") == 25
    assert infer_minutes("Build API pipeline", default_focus=50) == 60
    assert infer_minutes("Study 90 mins") == 90
    assert infer_minutes("5 min check") == 10
    assert infer_minutes("300 min marathon") == 180


def test_parse_brain_dump_deterministic():
    tasks = parse_brain_dump_deterministic("1. Solve binary search; 2. Send client email")
    assert len(tasks) == 2
    assert tasks[0].category == "DSA"
    assert tasks[1].category == "Freelancing"
    assert tasks[0].priority == 1
    assert tasks[1].priority == 2
