import pytest

from app.store import read


@pytest.mark.parametrize("sample", read("sample_calls"), ids=lambda item: item["tool"])
def test_samples(client, sample):
    response = client.post("/tools/" + sample["tool"], json=sample["request"])
    assert response.status_code == 200
    result = response.json()
    expected = sample["response"]
    for key in ("task", "feedback"):
        if key in expected["data"]:
            field = key + "_id"
            assert result["data"][key][field]
            expected["data"][key][field] = result["data"][key][field]
    assert result == expected


def test_registry(client):
    registry = client.get("/tools").json()
    assert len(registry) == 8
    schemas = {item["name"]: item["parameters"] for item in registry}
    for sample in read("sample_calls"):
        schema = schemas[sample["tool"]]
        assert schema["additionalProperties"] is False
        assert (
            set(schema.get("required", []))
            <= sample["request"]["args"].keys()
            <= schema["properties"].keys()
        )
    assert set(schemas["get_progress"]["properties"]) == {"student_id", "from", "to"}
    assert schemas["list_sessions"]["properties"]["status"]["anyOf"][0]["enum"] == [
        "upcoming",
        "past",
    ]


@pytest.mark.parametrize(
    "body",
    [
        b"{",
        b"null",
        b"[]",
        b"{}",
        b'{"role":"admin","caller_id":"C01","args":{}}',
        b'{"role":"teen","caller_id":"ST001","args":[]}',
    ],
)
def test_invalid_body(client, body):
    result = client.post(
        "/tools/list_students", content=body, headers={"Content-Type": "application/json"}
    )
    assert result.json()["error"]["code"] == "invalid_request"
    assert set(result.json()) == {"ok", "error"}


@pytest.mark.parametrize(
    "tool,args",
    [
        ("list_students", {"role": "coach"}),
        ("list_students", {"name": 123}),
        ("list_sessions", {"student_id": "ST001", "status": "scheduled"}),
        ("get_progress", {"student_id": "ST001", "from": "2026-02-29"}),
        ("get_progress", {"student_id": "ST001", "from": "2026-11-15", "to": "2026-11-14"}),
        ("get_roadmap", {}),
        ("search_faqs", {"query": " "}),
        ("log_feedback", {"student_id": "ST001", "text": "  "}),
        ("escalate_to_coach", {"student_id": "ST001", "reason": "x", "summary": " "}),
    ],
)
def test_invalid(invoke, events, tool, args):
    assert invoke(tool, **args)["error"]["code"] == "invalid_request"
    assert events() == []


def test_mismatch(client, invoke):
    for identity in ["P001", "ST001", "C88"]:
        request = {"caller_id": identity, "role": "coach", "args": {"query": "retention"}}
        assert (
            client.post("/tools/search_faqs", json=request).json()["error"]["code"] == "forbidden"
        )
    assert invoke("unknown")["error"]["code"] == "not_found"
