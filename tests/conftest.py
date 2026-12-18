import json

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def path(tmp_path):
    return tmp_path / "actions_log.jsonl"


@pytest.fixture
def client(path):
    with TestClient(create_app(path)) as http:
        yield http


@pytest.fixture
def invoke(client):
    def send(tool, caller="ST001", **args):
        role = {"S": "teen", "P": "parent", "C": "coach"}[caller[0]]
        response = client.post(
            "/tools/" + tool, json={"caller_id": caller, "role": role, "args": args}
        )
        return response.json()

    return send


@pytest.fixture
def events(path):
    def read():
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text().splitlines()]

    return read
