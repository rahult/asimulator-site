"""Run the HTTP test project locally with Python 3.10 or later."""
import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from fixture import server

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--asim",required=True,type=lambda arg: Path(arg).resolve())
    parser.add_argument("--out",required=True,type=lambda arg: Path(arg).resolve())
    args=parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as temp, ExitStack() as stack:
        services={}
        for mode in ["duplicate", "blind", "fixed", "async"]:
            path=Path(temp)/(mode+".db")
            services[mode]=stack.enter_context(server(path,mode))

        def command(mode):
            service=services[mode]
            return [sys.executable,ROOT/"client.py",str(service.server_port),service.path]

        def exercise(name,candidate,cases,extra=(),reference=None):
            dest=args.out/name
            flags=[]
            for case in cases:
                flags.extend(["--schedule",case])
            if reference:
                flags.extend(["--reference-build",reference,"--reference",*command(reference)])
            cmd=[args.asim,"exercise","--build",candidate,"--out",dest,
                 "--value","USD/700/wallet","--debug-adapter",*extra,*flags,"--",*command(candidate)]
            subprocess.run(cmd,check=True,cwd=ROOT)
            doc=json.loads((dest/"report.json").read_text())
            if doc["passed"]!=len(cases) or (reference and any(c["change"]!="Fixed" for c in doc["cases"])):
                raise RuntimeError("Unexpected positive control")
            return doc["cases"]

        checks=exercise("lost-response","fixed",["!A B A","B !A A B"],
                        ["--expect-failure","duplicate:A"],"duplicate")
        for item in checks:
            if not any(row["crash_confirmed"] for row in item["steps"]):
                raise RuntimeError("No client kill")
        exercise("changed-value","fixed",["A B ^A A"],
                 ["--expect-failure","conflict:A","--conflict-value","USD/701/wallet"],"blind")
        exercise("interrupted","fixed",["~A B A @100ms"])
        if not services["fixed"].aborted.wait(2):
            raise RuntimeError("The server did not see the incomplete HTTP request")
        exercise("overlap","fixed",["B A+A", "A+A+A+A B A"])
        delayed,=exercise("delayed","async",["A B A @100ms"],["--settle-ms","4000"])
        if not any(step["reads"]>1 for step in delayed["steps"]):
            raise RuntimeError("Async control did not observe pending work")
        print("HTTP controls passed. See each report.html under",args.out)


if __name__ == "__main__":
    main()
