import pytest

from app.store import read


def test_missing(invoke):
    assert invoke("get_roadmap", "P015", student_id="ST015")["error"]["code"] == "not_found"
    assert invoke("get_progress", "ST015", student_id="ST015")["data"] == {"entries": []}


@pytest.mark.parametrize(
    "student,day,key",
    [
        ("ST002", "2026-12-17", "L006"),
        ("ST006", "2026-12-07", "L023"),
        ("ST011", "2026-11-09", "L042"),
        ("ST003", "2026-11-02", "L010"),
    ],
)
def test_dates(invoke, student, day, key):
    def logs(**bounds):
        return invoke("get_progress", student, student_id=student, **bounds)["data"]["entries"]

    (row,) = logs(**{"from": day, "to": day})
    assert row["log_id"] == key and row["date"] == day and row["student_id"] == student
    assert logs(to=day)[-1] == logs(**{"from": day})[0] == row
    assert logs(to="2025-01-01") == []


def test_timeline(invoke):
    def sessions(student, **args):
        rows = invoke("list_sessions", student, student_id=student, **args)["data"]["sessions"]
        return {r["session_id"]: r for r in rows}

    assert list(sessions("ST007", status="upcoming")) == ["S007", "S040"]
    assert "S008" in sessions("ST010", status="past")
    assert "S006" in sessions("ST002", status="past")
    assert "S006" not in sessions("ST002", status="upcoming")
    assert "S009" in sessions("ST004")
    assert "S009" not in sessions("ST004", status="upcoming")
    assert sessions("ST009")["S011"]["summary"] is None


def test_duplicate(invoke):
    rows = invoke("list_sessions", "P012", student_id="ST012")["data"]["sessions"]
    assert [r["session_id"] for r in rows].count("S057") == 1
    assert len(rows) == 4


def results(invoke, query, caller="ST001"):
    return [r["faq_id"] for r in invoke("search_faqs", caller, query=query)["data"]["results"]]


def test_policy(invoke):
    latest = {}
    for faq in sorted(read("faqs"), key=lambda row: row["updated_at"]):
        latest[faq["question"]] = faq["faq_id"]
    for question, key in latest.items():
        assert results(invoke, question, "C01") == [key]
    assert results(invoke, "  REFUNDS  ") == ["F018"]
    assert results(invoke, "move my session") == ["F017"]
    assert results(invoke, "switch mentors") == ["F010"]


@pytest.mark.parametrize("query,key", [("retention discount", "F020"), ("escalation SLA", "F021")])
def test_audience(invoke, query, key):
    for caller in ("ST001", "P001"):
        assert results(invoke, query, caller) == []
    assert results(invoke, query, "C01") == [key]


@pytest.mark.parametrize(
    "query",
    [
        "session",
        "How much is the program fee?",
        "what is the lunch menu?",
        "mentor salary",
        "do you offer scholarships?",
    ],
)
def test_unsupported(invoke, query):
    assert results(invoke, query) == []
