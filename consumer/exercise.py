"""Protocol v1 adapter for the sample credit handler. Run via asim exercise."""
import json
from pathlib import Path
import sqlite3
import sys
import time

from example.credits import credit


def reply(request, **fields):
    print(json.dumps({"token": request["token"], **fields}), flush=True)


def acquire(barrier):
    if barrier:
        Path(barrier["ready"]).touch(exist_ok=False)
        deadline = time.monotonic() + 10
        while not Path(barrier["release"]).exists():
            if time.monotonic() >= deadline:
                raise TimeoutError("Barrier was not released")
            time.sleep(0.001)


def handle(request):
    if request["schema_version"] != 1:
        raise ValueError("Unexpected protocol")
    db = sqlite3.connect(Path(request["store"]) / "credits.sqlite")
    try:
        if request["op"] == "init":
            db.execute("CREATE TABLE credits(id TEXT PRIMARY KEY, cents INTEGER, unit TEXT, wallet TEXT)")
            db.commit()
            reply(request, op="init")
        elif request["op"] == "read":
            # Include every row, even when the ID or amount is unexpected.
            rows = [
                {"key": key, "value": f"credit/{unit}/{wallet}/{amount}"}
                for key, amount, unit, wallet in db.execute("SELECT id, cents, unit, wallet FROM credits")
            ]
            reply(request, op="read", rows=rows, settled=True)
        elif request["op"] == "conflict":
            if request["value"] != "credit/USD/wallet-1/701":
                raise ValueError("Expected --conflict-value credit/USD/wallet-1/701")
            key = request["key"]
            accepted = credit(db, key, 701)
            reply(request, op="conflict", key=key, rejected=not accepted)
        elif request["op"] in ("deliver", "prepare"):
            if request["value"] != "credit/USD/wallet-1/700":
                raise ValueError("Expected --value credit/USD/wallet-1/700")
            key = request["key"]
            if request["op"] == "prepare":
                def checkpoint():
                    if not db.in_transaction:
                        raise RuntimeError("Expected an uncommitted SQLite write")
                    reply(request, op="prepared", key=key)
                    time.sleep(60)
                    raise TimeoutError("Expected the process to stop before commit")
                credit(db, key, 700, before_commit=checkpoint)
                raise RuntimeError("Did not reach the pre-commit checkpoint")
            barrier = request["barrier"]
            if barrier:
                # Widen the race inside the handler's initial BEGIN, before any insert.
                # The runner still checks measured overlap and may return inconclusive.
                db.set_trace_callback(lambda sql: time.sleep(.05) if sql.startswith("BEGIN") else None)
            acquire(barrier)
            start = time.monotonic_ns()
            ack = credit(db, key, 700)
            end = time.monotonic_ns()
            if request["crash_after_commit"]:
                reply(request, op="committed", key=key)
                time.sleep(60)  # Runner kills this process before the caller receives an ACK.
                raise TimeoutError("The crash did not occur")
            reply(request, op="deliver", key=key, acknowledged=ack, started_ns=start, finished_ns=end)
        else:
            raise ValueError("Unknown operation")
    finally:
        db.close()


if __name__ == "__main__":
    handle(json.load(sys.stdin))
