"""Compare read-then-write with an atomic claim on a local scratch database."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import argparse
import json
from pathlib import Path
import secrets
import sqlite3
import subprocess
import tempfile
from threading import Barrier

from recorder import Recorder


def trial(connect, placeholder, history_path, fixed, concurrency):
    table = "claim_" + secrets.token_hex(8)
    key = "invoice-17"
    log = Recorder({key:"open"})
    ready = Barrier(concurrency,timeout=10)

    def owner(db):
        with closing(db.cursor()) as c:
            c.execute(f"SELECT owner FROM {table} WHERE id=1")
            return c.fetchone()[0]

    def submit(identity):
        with closing(connect()) as db:
            def claim():
                if not fixed and owner(db)!="open":
                    return False
                # The faulty variant lets both callers act on the same stale read.
                ready.wait()
                with closing(db.cursor()) as c:
                    predicate = " AND owner='open'" if fixed else ""
                    c.execute(f"UPDATE {table} SET owner={placeholder} WHERE id=1{predicate}", (identity,))
                    return c.rowcount==1
            return log.cas(key,"open",identity,claim)

    with closing(connect()) as db:
        with closing(db.cursor()) as c:
            c.execute(f"CREATE TABLE {table}(id INTEGER PRIMARY KEY, owner TEXT NOT NULL)")
            c.execute(f"INSERT INTO {table} VALUES (1,'open')")
        try:
            with ThreadPoolExecutor(max_workers=concurrency) as pool:
                winners=list(pool.map(submit,[f"worker-{i}" for i in range(concurrency)]))
            with closing(connect()) as reader:
                final=log.read(key,lambda:owner(reader))
            if final=="open" or sum(winners)!=(1 if fixed else concurrency):
                raise RuntimeError("The control did not reach the intended interleaving")
            log.save(history_path)
        finally:
            # Only the uniquely named test table created above is removed.
            with closing(db.cursor()) as c:
                c.execute(f"DROP TABLE {table}")
    return sum(winners)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--asim",required=True,type=lambda path:Path(path).resolve())
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--postgres-socket",type=lambda path:Path(path).resolve())
    p.add_argument("--workers",type=int,choices=range(2,9),default=2)
    p.add_argument("--rounds",type=int,choices=range(1,101),default=1)
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        if args.postgres_socket:
            import psycopg2
            def connect():
                db=psycopg2.connect(host=str(args.postgres_socket),dbname="asim_claim_test",connect_timeout=3)
                db.autocommit=True
                return db
            placeholder="%s"
        else:
            def connect():
                return sqlite3.connect(Path(tmp)/"test.sqlite",isolation_level=None,timeout=5)
            placeholder="?"
        rows=[]
        for n in range(1,args.rounds+1):
            for mode in ("unconditional","atomic"):
                stem=args.out/f"{mode}-{n}"
                raw=stem.with_suffix(".json")
                result=stem.with_suffix(".receipt.json")
                winners=trial(connect,placeholder,raw,mode=="atomic",args.workers)
                run=subprocess.run([args.asim,"check-history",raw,"--report",result,
                                    "--html",stem.with_suffix(".html")],capture_output=True,text=True)
                parsed=json.loads(result.read_text())
                expected = ("PASS",0) if mode=="atomic" else ("FAIL",1)
                if (parsed["verdict"],run.returncode)!=expected or parsed["pending"] or parsed["operations"]!=args.workers+1:
                    raise RuntimeError(f"Unexpected result for {mode}")
                rows.append({"round":n,"mode":mode,"workers":args.workers,"successful_claims":winners,
                             "verdict":parsed["verdict"],"input_blake3":parsed["input_blake3"]})
        summary={"database":"PostgreSQL" if args.postgres_socket else "SQLite",
                 "rounds":args.rounds,"workers":args.workers,
                 "expected_failures":sum(r["verdict"]=="FAIL" for r in rows),
                 "verified_fixes":sum(r["verdict"]=="PASS" for r in rows)}
        (args.out/"trials.jsonl").write_text("".join(json.dumps(row)+"\n" for row in rows))
        (args.out/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
        print(summary)


if __name__ == "__main__":
    main()
