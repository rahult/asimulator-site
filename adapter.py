"""HTTP exercise adapter. Disposable loopback service and a read-only SQLite observer."""
from contextlib import closing
import hashlib
import http.client
import json
import os
from pathlib import Path
import sqlite3
import sys
import time


def substitute(data, variables):
    if isinstance(data, dict):
        return {name: substitute(value, variables) for name, value in data.items()}
    if isinstance(data, list):
        return [substitute(item, variables) for item in data]
    if isinstance(data, str) and data in variables:
        return variables[data]
    return data


def snapshot(cfg, namespace):
    path = Path(os.environ["ASIM_TEST_DB"]).resolve(strict=True)
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=2)) as db:
        db.execute("PRAGMA query_only = ON")
        db.execute("BEGIN")
        params = {"fixture": namespace}
        settled = True
        if cfg.get("pending"):
            (pending,), = db.execute(cfg["pending"], params)
            if type(pending) is not int or pending < 0:
                raise ValueError("The pending-work query must return one nonnegative count")
            settled = pending == 0
        rows = []
        for key, tag in db.execute(cfg["read"], params):
            if not isinstance(key, str) or not isinstance(tag, str):
                raise ValueError("The observer must return a text key and an effect tag")
            rows.append({"key": key, "value": tag})
    return rows, settled


def signal(req, op, **fields):
    print(json.dumps(dict(op=op, token=req["token"], **fields)), flush=True)


def checkpoint(req, phase):
    signal(req, phase, key=req["key"])
    time.sleep(90)
    raise TimeoutError("Expected the client to be killed")


def deliver(req, cfg, namespace):
    key = req["key"]
    data = substitute(cfg["payloads"][req["value"]], {
        "$fixture": namespace, "$key": key, "$business_id": namespace + "-" + key,
    })
    body = json.dumps(data, separators=(",", ":"), allow_nan=False).encode()
    if len(body) < 2 or len(body) > 64 * 1024:
        raise ValueError("Fixture body must be between 2 bytes and 64 KiB")
    port = int(os.environ["ASIM_TEST_PORT"])
    if port < 1024 or port > 65535:
        raise ValueError("Use an unprivileged loopback port")
    path = cfg["path"]
    if not path.startswith("/") or path.startswith("//") or "://" in path:
        raise ValueError("Expected a path on the local test service")
    alternative = set(cfg["rejected"])
    success = set(cfg["accepted"])
    if not success or not alternative or any(not 200 <= n < 300 for n in success) or any(
            n not in (409, 422) for n in alternative):
        raise ValueError("Require 2xx success and an explicit 409 or 422 conflict response")
    if req.get("crash_after_commit"):
        rows, settled = snapshot(cfg, namespace)
        if not settled or any(row["key"] == key for row in rows):
            raise RuntimeError("A previous write cannot confirm this request committed")
    with closing(http.client.HTTPConnection("127.0.0.1", port, timeout=6)) as conn:
        # The socket is the caller. For concurrent schedules, open it before the barrier.
        conn.connect()
        if barrier := req.get("barrier"):
            Path(barrier["ready"]).touch(exist_ok=False)
            deadline = time.monotonic() + 8
            while not Path(barrier["release"]).exists():
                if time.monotonic() >= deadline:
                    raise TimeoutError("Delivery barrier not released")
                time.sleep(.001)
        started = time.monotonic_ns()
        conn.putrequest("POST", path)
        conn.putheader("Content-Type", "application/json")
        conn.putheader("Content-Length", str(len(body)))
        conn.putheader("Idempotency-Key", namespace + "-" + key)
        conn.endheaders()
        if req["op"] == "prepare":
            # Keep the last byte unsent. A complete-body receiver cannot commit the message.
            conn.send(body[:-1])
            checkpoint(req, "prepared")
        conn.send(body)
        if req.get("crash_after_commit"):
            # Never read the HTTP response. Confirm the effect via a separate connection.
            stop = time.monotonic() + 6
            while time.monotonic() < stop:
                rows, settled = snapshot(cfg, namespace)
                if settled and any(row["key"] == key for row in rows):
                    checkpoint(req, "committed")
                time.sleep(.01)
            raise TimeoutError("Did not observe a committed write")
        reply = conn.getresponse()
        reply.read(65536)
        finished = time.monotonic_ns()
        if req["op"] == "conflict":
            if reply.status not in success | alternative:
                raise RuntimeError("An unrelated HTTP error cannot confirm rejection")
            signal(req, "conflict", key=key, rejected=reply.status in alternative)
        else:
            signal(req, "deliver", key=key, acknowledged=reply.status in success,
                   started_ns=started, finished_ns=finished)


def main():
    req = json.load(sys.stdin)
    if req["schema_version"] != 1:
        raise ValueError("Unsupported protocol")
    namespace = hashlib.sha256(req["store"].encode()).hexdigest()[:24]
    cfg = json.loads(Path(sys.argv[1]).read_text())
    if req["op"] == "init":
        signal(req, "init")
    elif req["op"] == "read":
        rows, settled = snapshot(cfg, namespace)
        signal(req, "read", rows=rows, settled=settled)
    elif req["op"] in ("deliver", "prepare", "conflict"):
        deliver(req, cfg, namespace)
    else:
        raise ValueError("The HTTP adapter cannot perform a backup restore")


if __name__ == "__main__":
    main()
