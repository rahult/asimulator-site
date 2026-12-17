"""Run two isolated SQLite handlers, closing the database before every retry."""
import json
import sqlite3
import sys
import tempfile
from contextlib import closing
from pathlib import Path


def deliver(db, event_id, amount, fixed):
    # Substitute the handler under test here. Keep the observation query independent.
    with db:
        if fixed:
            db.execute("INSERT INTO postings(event_id, amount) VALUES (?, ?) ON CONFLICT(event_id) DO NOTHING",
                       (event_id, amount))
        else:
            db.execute("INSERT INTO postings(event_id, amount) VALUES (?, ?)", (event_id, amount))
    return True


def observe(build, path, events):
    fixed = build != "before"
    with closing(sqlite3.connect(path)) as db:
        db.execute("""CREATE TABLE postings(
            event_id TEXT NOT NULL, amount INTEGER NOT NULL,
            unit TEXT NOT NULL DEFAULT 'USD', destination TEXT NOT NULL DEFAULT 'test-account')""")
        if fixed:
            db.execute("CREATE UNIQUE INDEX once_only ON postings(event_id)")
    trace = []
    for event_id, amount in events:
        with closing(sqlite3.connect(path)) as db:
            ack = deliver(db, event_id, amount, fixed)
        with closing(sqlite3.connect(path)) as reader:
            count, = reader.execute("SELECT count(*) FROM postings WHERE event_id=?",
                                    (event_id,)).fetchone()
        trace.append(dict(id=event_id, payload_tag=f"debit/USD/test-account/{amount}",
                          effects=count, acknowledged=ack))
    # Reopen independently and inspect *all* rows, including unexpected keys.
    # Derive observed tags from persisted values, never from the request.
    with closing(sqlite3.connect(path)) as reader:
        rows = reader.execute(
            "SELECT event_id, unit, destination, amount FROM postings ORDER BY event_id"
        ).fetchall()
    final = [dict(id=key, effect_tag=f"debit/{unit}/{destination}/{amount}")
             for key, unit, destination, amount in rows]
    return dict(schema_version=2, build=build, deliveries=trace,
                reopened_before_retry=len(trace) == 3, final_read_after_reopen=True,
                final_effects=final)


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    # Two different events have equal amounts. Only the first is retried.
    events = [("debit-a", 554), ("debit-b", 554), ("debit-a", 554)]
    with tempfile.TemporaryDirectory() as tmp:
        for build in ("before", "after", "missed"):
            case = events[:-1] if build == "missed" else events
            result = observe(build, Path(tmp) / build, case)
            (out / f"{build}.json").write_text(json.dumps(result, indent=2) + "\n")
