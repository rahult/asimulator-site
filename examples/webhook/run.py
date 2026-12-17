"""Run the HTTP test project locally with Python 3.10 or later."""
import argparse
from contextlib import ExitStack
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
from fixture import server

ROOT = Path(__file__).resolve().parent


def quick_demo(binary, output):
    """Run the intentional failure in its own store. Never edit the user's plan or adapter mode."""
    if not (ROOT / ".asim/fixture-mode").is_file() or any(
        name in os.environ for name in ("ASIM_TEST_PORT", "ASIM_TEST_DB")
    ):
        raise SystemExit("This demo is for the bundled fixture only. Use ./.asim/check for your service.")
    if (ROOT / ".asim/value.txt").read_text().strip() != "USD/700/wallet" or (ROOT / ".asim/conflict.txt").exists():
        raise SystemExit("This demo needs the original webhook starter. Use ./.asim/check for a custom value.")
    print("Synthetic webhook demo. No customer service is being tested.", flush=True)
    with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
        def client(mode):
            endpoint = stack.enter_context(server(Path(tmp) / (mode + ".db"), mode))
            return [sys.executable, ROOT / "client.py", str(endpoint.server_port), endpoint.path]

        old, repaired = client("duplicate"), client("async")
        base = [binary, "exercise", "--value", "USD/700/wallet"]
        failed = output / "broken"
        fixed = output / "fixed"
        result = subprocess.run([*base, "--build", "duplicate", "--out", failed,
                                 "--replay", ROOT / ".asim/plan.json", "--", *old], cwd=ROOT)
        if result.returncode != 1 or not (failed / "report.json").is_file():
            raise SystemExit("Expected a recorded failure from the duplicate webhook. Check your starter settings.")
        cases = json.loads((failed / "report.json").read_text())["cases"]
        if len(cases) != 1:
            raise SystemExit("Use a fresh webhook starter for the single-schedule demo.")
        case = cases[0]
        if (case["reason"], case["key"], case["steps"][-1]["observed"]) != ("Duplicate effect", "A", "AAB"):
            raise SystemExit("The failing control did not reproduce duplicate A.")
        print("Expected failure confirmed. Replaying its plan against both handlers.", flush=True)
        subprocess.run([*base, "--build", "repaired", "--out", fixed,
                        "--replay", failed / "plan.json", "--expect-failure", "duplicate:A",
                        "--reference-build", "duplicate", "--reference", *old,
                        "--", *repaired], cwd=ROOT, check=True)
        if (failed / "plan.json").read_bytes() != (fixed / "plan.json").read_bytes():
            raise SystemExit("Replay changed the plan")
        print("Verified duplicate A (AAB) and repaired store (AB).")
        print(f"Compare both runs in {fixed / 'report.html'}")
        print(f"Terminal summary: {fixed / 'summary.md'}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--asim", required=True, help="CLI path or name on PATH")
    parser.add_argument("--demo", action="store_true", help="Compare the duplicate and repaired webhook using the same plan")
    parser.add_argument("--out", type=lambda arg: Path(arg).resolve(), help="New output folder (default: a unique subfolder of retry-runs)")
    args = parser.parse_args()
    binary = shutil.which(args.asim)
    if not binary:
        parser.error("Cannot find the executable. Use --asim ../asim from the generated webhook-test directory.")
    args.asim = Path(binary).resolve()
    if args.out:
        try:
            args.out.mkdir(parents=True, exist_ok=False)
        except FileExistsError:
            parser.error("Output already exists. Choose a fresh --out directory or omit --out.")
    else:
        runs = ROOT / "retry-runs"
        runs.mkdir(exist_ok=True)
        args.out = Path(tempfile.mkdtemp(dir=runs, prefix="demo-" if args.demo else "controls-"))
    if args.demo:
        return quick_demo(args.asim, args.out)
    print("Running seven synthetic checks with a disposable SQLite database.", flush=True)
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
