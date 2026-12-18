class ToolError(Exception):
    def __init__(self, code, message):
        self.code = code
        self.message = message


def denied():
    raise ToolError("forbidden", "Access denied for this caller. Check list_students.")


def scope(store, call):
    identity = call.caller_id
    if call.role == "teen":
        if identity not in store.students:
            denied()
        return {identity}

    directory = store.parents if call.role == "parent" else store.coaches
    if identity not in directory:
        denied()
    allowed = set()
    for sid in directory[identity]["student_ids"]:
        student = store.students.get(sid)
        if not student:
            continue
        if call.role == "parent" and identity in student["parent_ids"]:
            allowed.add(sid)
        if call.role == "coach" and identity == student["coach_id"]:
            allowed.add(sid)
    return allowed


def require_student(allowed, sid):
    if sid not in allowed:
        denied()
