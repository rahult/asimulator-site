"""An isolated HTTP credit endpoint with seeded regressions. No outside calls or accounts."""
from contextlib import closing, contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import sqlite3
import threading
import time


def save(db, data, business_id, mode):
    with db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT amount,currency,wallet FROM credits WHERE id=?", (business_id,)).fetchone()
        if row is not None:
            # "blind" replicates a common partial fix that ignores changed payloads.
            return 200 if mode=="blind" or row==(data["amount"],data["currency"],data["wallet"]) else 409
        db.execute("INSERT INTO credits VALUES(?,?,?,?,?,?)",
                   (None if mode=="duplicate" else business_id, data["run"],data["key"],
                    data["amount"],data["currency"],data["wallet"]))
        return 201


def background(path, data, business_id):
    time.sleep(.25)
    with closing(sqlite3.connect(path)) as db:
        save(db, data, business_id, "fixed")
        with db:
            db.execute("DELETE FROM pending WHERE id=?", (business_id,))


class CreditServer(ThreadingHTTPServer):
    daemon_threads = False


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def do_POST(self):
        if self.path != "/credits":
            self.send_error(404)
            return
        size = int(self.headers.get("Content-Length", 0))
        if size<=0 or size>64*1024:
            self.send_error(400)
            return
        self.connection.settimeout(7)
        body = self.rfile.read(size)
        if len(body) != size:
            self.server.aborted.set()
            return
        data = json.loads(body)
        business_id = self.headers["Idempotency-Key"]
        mode = self.server.mode
        path = self.server.path
        with closing(sqlite3.connect(path)) as db:
            # The test can observe actual request overlap before storage serialization.
            time.sleep(.06)
            if mode in ("async", "pending"):
                with db:
                    db.execute("INSERT INTO pending VALUES (?,?)", (business_id,data["run"]))
                status = 202
            else:
                if mode == "wrong":
                    data["amount"] += 1
                status = save(db,data,business_id,mode)
        try:
            self.send_response(status)
            self.send_header("Content-Length","0")
            self.end_headers()
        except (ConnectionResetError,BrokenPipeError):
            pass
        finally:
            if mode=="async":
                background(path,data,business_id)


@contextmanager
def server(path, mode):
    with closing(sqlite3.connect(path)) as db:
        db.executescript("""
            CREATE TABLE credits(id TEXT UNIQUE,run_id TEXT,business_key TEXT,amount INTEGER,currency TEXT,wallet TEXT);
            CREATE TABLE pending(id TEXT PRIMARY KEY,run_id TEXT);
        """)
    with CreditServer(("127.0.0.1",0),Handler) as service:
        service.path=path
        service.mode=mode
        service.aborted=threading.Event()
        thread=threading.Thread(target=service.serve_forever,args=(.025,))
        thread.start()
        try:
            yield service
        finally:
            service.shutdown()
            thread.join()
