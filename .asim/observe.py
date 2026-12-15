"""Independent customer fixture. For real use, import the actual handler and test store."""
import json
import os
import sqlite3
import sys
import tempfile
from contextlib import closing
from pathlib import Path

from example.credits import credit


def observe(store, build, baseline=False):
    with closing(sqlite3.connect(store)) as db:
        db.execute("CREATE TABLE credits(id TEXT, cents INTEGER, unit TEXT, wallet TEXT)")
        if not baseline:
            db.execute("CREATE UNIQUE INDEX dedupe ON credits(id)")
    attempts = []
    for key in ("credit-201", "credit-202", "credit-201"):
        with closing(sqlite3.connect(store)) as db:
            if baseline:
                # Rebuild the original faulty fixture only when recording its baseline.
                with db:
                    db.execute("INSERT INTO credits VALUES (?, 700, 'USD', 'wallet-1')", (key,))
                ack = True
            else:
                ack = credit(db, key, 700)
        with closing(sqlite3.connect(store)) as db:
            n, = db.execute("SELECT count(*) FROM credits WHERE id=?", (key,)).fetchone()
        attempts.append(dict(id=key, payload_tag="credit/USD/wallet-1/700",
                             acknowledged=ack, effects=n))
    with closing(sqlite3.connect(store)) as reader:
        rows = reader.execute("SELECT id, unit, wallet, cents FROM credits ORDER BY id").fetchall()
    return dict(schema_version=2, build=build, deliveries=attempts,
                reopened_before_retry=True, final_read_after_reopen=True,
                final_effects=[dict(id=key, effect_tag=f"credit/{unit}/{wallet}/{cents}")
                               for key, unit, wallet, cents in rows])


if __name__ == "__main__":
    recording = sys.argv[1:] == ["--record-example-baseline"]
    with tempfile.TemporaryDirectory() as tmp:
        trace = observe(Path(tmp) / "store", "example-before" if recording else os.environ["GITHUB_SHA"],
                        recording)
        print(json.dumps(trace, indent=2))
