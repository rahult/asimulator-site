# Exercise a real handler

The `exercise` command in asimulator 0.3.1 drives a local test adapter. It starts a fresh child for each operation, reads committed effects independently after every wave, and opens another reader at the end. It can compare two actual builds, kill a worker after commit, require measured overlap, restore a stream or reduce a failure. Use the [HTTP starter](../examples/webhook/README.md) for a local webhook. Use `check-retry` for previously captured v2 before-and-after traces.

## One minute with SQLite

Run from the extracted Linux bundle with Bash and Python 3.10+ with SQLite. Use a new output directory each time. No account, background service or production connection is needed.

```sh
asim="$PWD/asim"
out=$(mktemp -d)
"$asim" exercise --build sample --out "$out/run" \
  --value credit/USD/wallet-1/700 --conflict-value credit/USD/wallet-1/701 \
  --crash --precommit --parallel --random 3 --seed 984 \
  -- python3 consumer/exercise.py
printf 'Open %s/run/report.html\n' "$out"
```

The example imports the actual sample application in `consumer/example/credits.py`. It represents each credit by one independent row and verifies the key, currency, destination and cents. The concurrency fixture holds the first SQL statement briefly to make overlap observable. The verifier still requires the measured intervals to overlap.

## How to read a result

| Exit | Meaning | CI |
| --- | --- | --- |
| 0 | All requested checks passed on complete observations. | Allow this check |
| 1 | An observed invariant failed, or the runner could not execute or persist the report. | Block |
| 2 | Evidence was insufficient, or CLI options were invalid. | Block |

One failed case wins over inconclusive cases. Reports preserve every case, including an inconclusive outcome when the test missed the overlap. A process error or invalid reply is inconclusive. Always require a zero process exit. A test run ends at the first violation in each schedule. The runner proceeds to the next schedule in a separate store.

Open `report.html` offline to filter cases or inspect the expected and stored keys. The table marks the first bad checkpoint, sampled overlap, acknowledgements, confirmed kills and restores. A question mark means an unexpected effect. If the expected and saved keys match but the stored value is wrong, the failure names the key. Optional data stays out of the report. The output directory also includes machine-readable `report.json`, a JUnit XML report, Markdown summary, the complete `plan.json`, and a `replay.json` for non-passing cases only. These use fixture aliases, fixed diagnostic strings and BLAKE3 fingerprints. Fingerprints are not signatures and can reveal low-entropy guesses. Use synthetic inputs.

## Schedules and controls

| Option | What happens |
| --- | --- |
| Default | Six schedules vary key order, immediate and delayed retries, multiple keys and repeated delivery. |
| `--schedule 'A B A'` | Deliver A, deliver B, retry A. Repeat the flag to replace the default cases. All keys have the same intended value. |
| `--schedule 'B !A A'` | Kill the worker after A signals commit, read the store, then retry A. `--crash` adds two cases. |
| `--schedule '~A B A'` | Kill the worker before its transaction commits. Check that no A exists before sending B and retrying A. `--precommit` adds two cases. |
| `--schedule 'A B ^A A'` | Submit a changed payload under A’s existing key, require rejection and verify the original value survives. Set `--conflict-value` to a different tag. By itself this option adds a conflict case to the default suite. |
| `--schedule 'A B A @250ms'` | Wait 250 milliseconds and reopen the database. Each wait must be between 1 and 10,000 ms, with at most 30 seconds of explicit waits per schedule. |
| `--schedule 'B A+A'` | Start two workers together. Require actual overlap on the same key. `--parallel` adds cases with two and four workers. |
| `--schedule 'A B @restore A'` | Have the adapter restore a fresh backup before redelivery. Check the store immediately after recovery and again after retry. |
| `--random 30 --seed 9` | Append stable generated histories of 5–16 deliveries, with up to five key aliases. |
| `--repeat 5` | Run the full list five times in fresh fixtures. Any non-pass blocks. |
| `--settle-ms 5000` | Poll a reader that explicitly reports pending work. The default requires a settled snapshot on the first read. |
| `--timeout-ms 20000` | Bound each adapter invocation or entire parallel wave. Default 10 seconds. |
| `--shrink 32` | Try up to 32 extra fixture runs per failure. Keep only reductions reproducing the same violation, key and failing phase twice. |
| `--replay path/to/plan.json` | Rerun an explicit schedule list with the same effect tag. Provide the command and candidate build separately. |

A schedule requires a repeated business key and another control key. Letters A–Z are reserved for synthetic keys. Up to 64 waves, eight concurrent copies of one key per wave, and 256 cases including repeats are allowed. A crash needs a later normal delivery of the interrupted key. A restore must be followed by redelivery of a previously seen key. Reduction preserves these constraints and keeps all crash, restore and concurrency steps. It tries removing one sequential step at a time and does not guarantee a globally shortest trace. A plan captures dispatch order, not process scheduling, network responses or operating-system state.

## Replaying in CI

Version 2 exercise plans contain `timeout_ms` (1–300000, default 10000) and `settle_ms` (0–300000, default 0). Replaying a plan restores these settings on both builds. Explicit flags must match. To change a limit, generate a new plan and review the difference. A version 1 plan still accepts explicit flags and uses the defaults if omitted. Re-record older plans that need nondefault waits before adding them to CI. A scheduled wait happens between checkpoints. It cannot substitute for polling a pending write at the current checkpoint.

The job summary gives the first differing checkpoint in paired comparisons, test aliases for expected and saved effects, observed triggers and the timing limits. It includes up to ten cases, prioritising failures. Download the artifact and open `report.html` to inspect every schedule. A plan contains no command. Supply the same executable adapter, value tags and service lifecycle separately.

## Compare two versions

Provide two explicit trusted commands. Everything following the final `--` is the candidate command. Each gets a fresh fixture. Both must implement the same effect contract. For example, from a project with old and new adapters in separate directories:

```sh
"$asim" exercise --build patch-27 --out "$out/comparison" \
  --reference-build release-26 --schedule 'A B A' --expect-failure duplicate:A \
  --reference python3 old/adapter.py -- python3 new/adapter.py
```

Use actual build identities. The runner fingerprints the supplied labels but cannot authenticate the code a command loads. A reference failure and a passing candidate are marked fixed. Two passing versions are useful regression controls. With `--require-fix`, two passes become inconclusive. With `--expect-failure duplicate:A`, the reference must specifically duplicate A. Other signatures are `missing:A`, `value:A`, `rejected:A` and `unexpected`. A mismatch blocks the comparison. Every selected schedule must meet that condition. An incomplete reference cannot earn a passing comparison. Reduce failures on one build separately, then compare the two versions on the saved plan.

## Adapter contract

The process receives one JSON object via stdin. Stdout must contain only one JSON object, bounded to 1 MiB. Every request has `schema_version: 1`, `op`, a unique `token` and a `store` path to a private disposable directory shared by this schedule. Echo the token exactly. Stdout and stderr can contain sensitive data. The verifier suppresses adapter stderr unless you explicitly request `--debug-adapter`.

| Operation | Request additions | Reply besides token |
| --- | --- | --- |
| init | None | `{"op":"init"}` after creating an isolated, empty fixture |
| deliver | `key`, `value`, `barrier`, `crash_after_commit` | `{"op":"deliver","key":"A","acknowledged":true}` with the actual acknowledgement |
| read | None | `{"op":"read","rows":[{"key":"A","value":"unit"}],"settled":true}` |
| restore | None | `{"op":"restore","restored":true}` after the actual backup and restore succeed |
| prepare | `key`, `value` | Flush a line with `{"op":"prepared","key":"A"}` after the uncommitted write. Keep the transaction open until the worker is killed. |
| conflict | `key`, `value` containing the alternate tag | `{"op":"conflict","key":"A","rejected":true}` only after observing an explicit payload rejection by the application |

- If `crash_after_commit` is true, flush one newline-terminated `{"op":"committed","key":"A","token":"…"}` after durable commit and wait for the parent to kill this process. Do not send a normal acknowledgement. This is an adapter-process kill. A service behind that process can keep running.
- A changed-payload conflict tests a strict rejection policy. If your contract intentionally returns the first result for any reuse of the key, omit this probe. Both the conflict and crash steps require a later delivery of the original value. Commit the alternate synthetic tag to `.asim/conflict.txt` if using a saved conflict plan in CI.
- For a non-null `barrier`, prepare the client, create the request’s `barrier.ready` file, then wait for `barrier.release`. Measure the actual call using a system-wide monotonic clock and include integer `started_ns` and `finished_ns` in the reply. All calls must share a nonempty time interval.
- A reader opens a new connection and returns all committed records, including duplicate, unknown, missing or misdirected effects. Derive the tag from persisted values. The default tag is `unit`. The reader must decide when work is settled using a trustworthy completion indicator. A pending response returns `settled:false` and the current rows. A timeout cannot pass. This mode checks each settled checkpoint, not late effects after a reader falsely signals completion.
- The adapter is trusted code, run directly with your environment. Use only a disposable runner without production credentials. The runner cleans up its temporary directory. A fixture that creates external databases or servers must isolate and tear those down independently. Avoid detached subprocesses.

The included `consumer/exercise.py` is a complete SQLite implementation.

## Automate a project

Use `ci-init --exercise` to download the pinned release at job time. Use `--vendored` to check a copy kept in the consumer repository. From the root of the unpacked Linux bundle, use a disposable copy of the sample consumer.

```sh
demo=$(mktemp -d)
cp -R consumer "$demo/project"
cp asim "$demo/project/.asim/asim-linux-x86_64"
./asim ci-init --exercise --vendored --dir "$demo/project"
./asim exercise --out "$demo/test" --build first-test --value credit/USD/wallet-1/700 \
  --crash --parallel -- python3 "$demo/project/exercise.py"
cp "$demo/test/plan.json" "$demo/project/.asim/plan.json"
```

Review the generated workflow and adapter before committing them to a customer repository. It uses the checked-out code, verifies the Linux executable against the bundled checksum, runs the executable `.asim/adapter`, appends the Markdown result to the job summary and retains only reports and schedule files for seven days. A nonzero status blocks the job. An executable `.asim/with-service` can wrap the verifier to manage a disposable service. It must run the supplied arguments and return the command’s exit code. Optional files are `.asim/value.txt` for the expected tag, `.asim/plan.json` for explicit schedules and `.asim/prepare.sh` for the test environment. The adapter must have executable permissions in Git. Restrict write access to these files as you would any other test code. Use a Linux x86-64 runner with no production secrets. Require the job in branch protection after a verified failing control and passing repair.

Run `asim evidence --out evidence.html` to save a standalone viewer. It includes the four recorded test projects. Open a generated `report.json` privately or launch `report.html` directly. Choose the schedule, jump to the first difference, use Left and Right to inspect checkpoints, then open the receipt to download a replay plan. Use `summary.html` for a script-free filterable report. The viewer can detect structural inconsistencies in imported observations, but does not prove their origin.
