import json

import pytest

from app.store import read


def test_scope(invoke):
    for file, key in [
        ("parents", "parent_id"),
        ("coaches", "coach_id"),
        ("students", "student_id"),
    ]:
        for person in read(file):
            caller = person[key]
            expected = set(person.get("student_ids", [caller]))
            students = invoke("list_students", caller)["data"]["students"]
            assert {s["student_id"] for s in students} == expected
            for student in students:
                assert set(student) == {"student_id", "name", "grade", "coach_id", "status"}


@pytest.mark.parametrize("caller", ["ST002", "P002", "C02"])
def test_scope_denials(invoke, events, caller):
    for tool, args in [
        ("get_roadmap", {}),
        ("get_progress", {}),
        ("list_sessions", {}),
        ("log_feedback", {"text": "x"}),
        ("escalate_to_coach", {"reason": "x", "summary": "y"}),
    ]:
        denied = invoke(tool, caller, student_id="ST001", **args)
        assert denied["error"]["code"] == "forbidden"
        assert denied == invoke(tool, caller, student_id="ST999", **args)
        assert "ST001" not in str(denied)

    def move(key):
        return invoke(
            "reschedule_session", caller, session_id=key, new_datetime="2026-12-26T09:00:00Z"
        )

    assert move("S001") == move("S999")
    assert move("S001")["error"]["code"] == "forbidden"
    assert events() == []


def test_mismatch_links_fail_closed(client, invoke, events):
    store = client.app.state.store
    store.parents["P002"]["student_ids"].append("ST001")
    store.students["ST001"]["parent_ids"].append("P003")
    store.coaches["C02"]["student_ids"].append("ST001")
    for caller in ["P002", "P003", "C02"]:
        assert invoke("get_roadmap", caller, student_id="ST001")["error"]["code"] == "forbidden"
    result = invoke("escalate_to_coach", student_id="ST001", reason="help", summary="Please call")
    assert result["error"]["code"] == "needs_clarification"
    assert not events()


def test_names(invoke):
    def names(caller, name):
        return [s["name"] for s in invoke("list_students", caller, name=name)["data"]["students"]]

    assert names("C02", " AaRaV ") == ["Aarav Mehta", "aarav khanna"]
    assert names("P003", "aarav") == ["Aarav Mehta"]
    assert names("P003", "khanna") == []
    assert names("P004", "sethi") == ["Kabir Sethi", "Anaya Sethi"]


@pytest.mark.parametrize(
    "caller,sid",
    [
        ("ST003", "ST003"),
        ("C02", "ST003"),
        ("P006", "ST008"),
        ("P007", "ST008"),
    ],
)
def test_privacy(invoke, caller, sid):
    rows = invoke("list_sessions", caller, student_id=sid)["data"]["sessions"]
    assert rows
    encoded = json.dumps(rows)
    for secret in ("internal_note", "SYSTEM NOTE", "phone", "withdrawn", "fees", "mentor_id"):
        assert secret not in encoded
    assert any(r["summary"] for r in rows)
