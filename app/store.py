import json
import os
from datetime import datetime
from pathlib import Path
from threading import Lock
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]


def read(name):
    return json.loads((ROOT / "data" / f"{name}.json").read_text(encoding="utf-8"))


def index(name, key):
    result = {}
    for row in read(name):
        previous = result.setdefault(row[key], row)
        if previous != row:
            raise ValueError(f"Conflicting identifier in {name}")
    return result


class Store:
    """Use one instance per service. The log is the only mutable source of truth."""

    def __init__(self, path):
        self.path = path
        self.lock = Lock()
        meta = read("meta")
        self.zone = ZoneInfo(meta["timezone"])
        self.now = datetime.fromisoformat(meta["now"]).astimezone(self.zone)
        self.students = index("students", "student_id")
        self.parents = index("parents", "parent_id")
        self.coaches = index("coaches", "coach_id")
        self.roadmaps = index("roadmaps", "student_id")
        self.original = index("sessions", "session_id")
        self.faqs = read("faqs")
        self.progress = read("progress_logs")
        for entry in self.progress:
            entry["student_id"] = entry["student_id"].upper()
            if "/" in entry["date"]:
                entry["date"] = datetime.strptime(entry["date"], "%d/%m/%Y").date().isoformat()
        self.actions = []
        if path.exists():
            self.actions = [
                json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
            ]

    def sessions(self):
        sessions = {key: row.copy() for key, row in self.original.items()}
        for event in self.actions:
            if event["tool"] == "reschedule_session":
                sessions[event["session_id"]]["start"] = event["new_datetime"]
        return sessions

    def save(self, actions):
        # Write a complete snapshot beside the destination. Publish only after close.
        temp = self.path.with_suffix(".tmp")
        with temp.open("w", encoding="utf-8", newline="\n") as output:
            for event in actions:
                output.write(json.dumps(event) + "\n")
            output.flush()
            os.fsync(output.fileno())
        os.replace(temp, self.path)
        self.actions = actions

    def record(self, tool, call, **fields):
        event = dict(
            tool=tool,
            caller_id=call.caller_id,
            role=call.role,
            timestamp=self.now.isoformat(),
            **fields,
        )
        self.save([*self.actions, event])
