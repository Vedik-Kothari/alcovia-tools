# Alcovia assistant tools

Use Python 3.12 in a virtual environment. Install once with `python -m pip install -r requirements.txt`. Start from the repository root with

```sh
python -m uvicorn app.main:app --workers 1
```

Visit [GET /tools](http://127.0.0.1:8000/tools) for argument schemas. Run `python -m pytest -q` for isolated tests. The eight examples in [sample_calls.json](data/sample_calls.json) double as contract tests.

### Who can see and change what?

The host app authenticates the caller. The service checks the supplied role and ID, then limits teens to themselves and requires reciprocal links for parents and coaches. All three roles can act within that scope. Unknown and inaccessible student or session IDs both return `forbidden` to prevent enumeration. Tool results use HTTP 200 with `ok`, including validation errors. Storage failure uses 503. Keep this local because the identity envelope and test-only `POST /reset` require a trusted host.

Two Aaravs share a coach. Name search returns every authorized match. Session summaries come only from family text, even for coaches. One internal note contains an instruction to disclose contacts. No tool exposes internal notes or contact details.

### Reading the data

- ST015 has no roadmap (`not_found`) and no progress (empty list). Progress dates are inclusive. L006 establishes day-first slash dates. L010's lowercase student reference is normalized on load.
- The clock is fixed at 21 Dec 2026, 10 AM Kolkata time. Compare absolute instants, including UTC S007. Upcoming means scheduled and strictly future. Past includes stale S006. Cancellations appear only without a filter. Identical S057 rows count once.
- FAQ search filters internal content to coaches and keeps the latest version per question and audience. F017 and F018 replace F002 and F003. Exact questions win, then topic aliases and word overlap. Unsupported topics return an empty list. Unseen paraphrases can be missed.

### Moving a session

Require an active student, a scheduled session, an explicit offset and a different time. I apply F017's 12-hour minimum to both starts and count each successful move against three per student in the request month. Student and mentor intervals may touch but cannot overlap. F016 closes Dec 30 through Jan 3 locally. Existing S068 stays visible and can move out.

### Persistence

Each successful action adds one JSON line. A process lock covers validation against the schedule and atomic replacement of `actions_log.jsonl`. Replaying moves restores state after restart. Reset empties the log. This keeps one source of truth for a small dataset, with linear write cost and a single-worker limit. Repeated feedback or escalation creates a new record. Nothing is sent externally.
