from datetime import date, datetime, timedelta
from uuid import uuid4

from .access import ToolError, require_student


def project(row, *keys):
    return {key: row[key] for key in keys}


def normalize(name):
    return " ".join(name.casefold().split())


def list_students(store, call, args, allowed):
    matches = []
    for sid, student in store.students.items():
        if sid in allowed and normalize(args.name or "") in normalize(student["name"]):
            result = project(student, "student_id", "name", "grade", "coach_id", "status")
            result["name"] = student["name"].strip()
            matches.append(result)
    return {"students": matches}


def get_roadmap(store, call, args, allowed):
    plan = store.roadmaps.get(args.student_id)
    if not plan:
        raise ToolError("not_found", "No roadmap is recorded for this student.")
    goals = []
    for goal in plan["goals"]:
        milestones = [
            project(m, "milestone_id", "title", "status", "due_date") for m in goal["milestones"]
        ]
        goals.append(dict(project(goal, "goal_id", "title"), milestones=milestones))
    return dict(project(plan, "student_id", "updated_at"), goals=goals)


def get_progress(store, call, args, allowed):
    first = (args.start or date.min).isoformat()
    last = (args.to or date.max).isoformat()
    entries = [
        project(row, "log_id", "student_id", "date", "text")
        for row in store.progress
        if row["student_id"] == args.student_id and first <= row["date"] <= last
    ]
    return {"entries": sorted(entries, key=lambda entry: entry["date"])}


def start(row):
    return datetime.fromisoformat(row["start"])


def session_view(row):
    result = project(
        row, "session_id", "student_id", "type", "mentor_name", "start", "duration_min", "status"
    )
    result["summary"] = row["summary_for_family"] or None
    return result


def list_sessions(store, call, args, allowed):
    rows = []
    for row in store.sessions().values():
        if row["student_id"] != args.student_id:
            continue
        if args.status == "upcoming" and (row["status"] != "scheduled" or start(row) <= store.now):
            continue
        if args.status == "past" and (row["status"] == "cancelled" or start(row) > store.now):
            continue
        rows.append(session_view(row))
    return {"sessions": sorted(rows, key=start)}


def invalid(message):
    raise ToolError("invalid_request", message)


def check_slot(store, row, sessions, requested):
    try:
        new = requested.astimezone(store.zone)
        end = new + timedelta(minutes=row["duration_min"])
    except OverflowError:
        invalid("Time outside supported calendar.")
    # F017 replaces F002. Require notice on both sides of the move.
    cutoff = store.now + timedelta(hours=12)
    if row["status"] != "scheduled" or start(row) < cutoff or new < cutoff:
        invalid("Only scheduled sessions with 12 hours' notice at both times can move.")
    if new == start(row):
        invalid("Choose a different time.")
    # F016, inclusive local calendar days. Endpoints touching are allowed.
    opens = datetime(new.year, 1, 4, tzinfo=store.zone)
    closes = datetime(new.year, 12, 30, tzinfo=store.zone)
    if new < opens or end > closes:
        invalid("Choose a time outside winter break.")
    for other in sessions.values():
        if other is row or other["status"] != "scheduled":
            continue
        if other["student_id"] != row["student_id"] and other["mentor_id"] != row["mentor_id"]:
            continue
        if start(other) < end and new < start(other) + timedelta(minutes=other["duration_min"]):
            invalid("That slot is unavailable. Ask for another time.")
    return new


def reschedule_session(store, call, args, allowed):
    sessions = store.sessions()
    row = sessions.get(args.session_id)
    require_student(allowed, row["student_id"] if row else None)
    sid = row["student_id"]
    if store.students[sid]["status"] != "active":
        invalid("Only active students can move sessions.")
    moves = sum(
        event["tool"] == "reschedule_session"
        and event["student_id"] == sid
        and event["timestamp"][:7] == store.now.isoformat()[:7]
        for event in store.actions
    )
    if moves >= 3:
        invalid("Monthly reschedule limit reached.")
    new = check_slot(store, row, sessions, args.new_datetime)
    store.record(
        "reschedule_session",
        call,
        student_id=sid,
        session_id=args.session_id,
        old_datetime=row["start"],
        new_datetime=new.isoformat(),
    )
    return {"session": session_view(dict(row, start=new.isoformat()))}


def escalate_to_coach(store, call, args, allowed):
    sid = args.student_id
    owners = [key for key, coach in store.coaches.items() if sid in coach["student_ids"]]
    if owners != [store.students[sid]["coach_id"]]:
        raise ToolError(
            "needs_clarification", "Verify the coach assignment before creating a task."
        )
    task = {
        "task_id": "T-" + uuid4().hex,
        "student_id": sid,
        "coach_id": owners[0],
        "reason": args.reason,
    }
    store.record("escalate_to_coach", call, **task, summary=args.summary)
    return {"task": task}


def log_feedback(store, call, args, allowed):
    feedback = {"feedback_id": "FB-" + uuid4().hex, "student_id": args.student_id}
    store.record("log_feedback", call, **feedback, text=args.text)
    return {"feedback": feedback}
