# Test a webhook retry

**Already ran the pilot quick start?** Stay in `webhook-test`. You already have the project, a plan and a GitHub Actions workflow. Continue with the demo below. Your first report is `results/report.html`. In a terminal, read `results/summary.md`.

Starting from the downloaded Linux x86-64 bundle instead? From its root run `./asim init --template webhook webhook-test`, then `cd webhook-test` once. This guide assumes Bash, Python 3.10+ with SQLite and the CLI in the parent directory. For a standalone checkout, set `ASIM` to the absolute executable path with `asim.sha256` beside it.

## See a duplicate and a repair

Run these commands **inside the generated project**. You can run them again. Each run creates fresh reports under `retry-runs/`.

```sh
ASIM="${ASIM:-$PWD/../asim}"
python3 -B run.py --asim "$ASIM" --demo
```

The first test **should fail**. Two separate payments, A and B, have the same value. Retrying A writes it a second time. At checkpoint 3 the old handler stored `AAB` where `AB` was expected. The demo requires that exact failure, then runs both implementations with the same saved plan. Expect a final PASS and a **Fixed** comparison. Open the printed `fixed/report.html` or read `fixed/summary.md`. The demo leaves your tracked configuration unchanged.

The demo is a synthetic control. It never proves your own handler is correct. To run the configured check again with a new output directory, use

```sh
out=$(mktemp -d)
./.asim/check "$ASIM" sample "$out/replayed"
cat "$out/replayed/summary.md"
```

The starter uses a disposable loopback server and a temporary SQLite database. Its default `.asim/fixture-mode` is `async`. The other modes are `duplicate` (extra write), `wrong` (an extra cent), `pending` (unfinished work) and `fixed` (synchronous repair). Only PASS exits 0. A failed invariant exits 1. Unconfirmed results exit 2. Both block the build.

## Run all seven HTTP checks

```sh
python3 -B run.py --asim "$ASIM"
```

Each run prints a fresh directory. Use `--out` only with an unused path. This suite uses its own disposable fixtures.

| Report | Observation |
| --- | --- |
| lost-response | Two schedules kill the HTTP client after a separate SQL connection confirms the commit and before the client reads the reply. |
| changed-value | A different amount under an existing key must be rejected without replacing the original value. |
| interrupted | A client stops one byte before completing a request. The receiver confirms the incomplete body. |
| overlap | Two or four deliveries must overlap and preserve one effect per key. |
| delayed | A 202 response requires the queue to drain before the observer accepts the result. |

## Connect your own test service

Use an isolated database, synthetic records and an endpoint on `127.0.0.1`. Keep production credentials out. Start the service yourself. The example below assumes a local test service on port 18765 backed by an existing SQLite file. Substitute your own port and absolute file path.

```sh
rm -f .asim/fixture-mode
export ASIM_TEST_PORT=18765
export ASIM_TEST_DB=/absolute/path/to/test.sqlite
```

Edit `settings.json` before running the next step.

- Set `path` to your POST path. `accepted` lists 2xx responses. `rejected` lists explicit 409 or 422 conflicts. A timeout cannot count as a rejected conflict.
- Each `payloads` key is a synthetic value tag. For example, `seats/2/blue` could map to `{"run":"$fixture","key":"$key","quantity":2,"section":"blue"}`. The adapter substitutes a run-specific prefix, a key letter and, for `$business_id`, a prefixed key. It sends the same stable identifier in the HTTP `Idempotency-Key` header on retries.
- `read` must select **all** saved effects for `:fixture`. Return two text columns, the original letter and the tag reconstructed from stored fields. Example SQL for a reservations table is `SELECT key, 'seats/' || quantity || '/' || section FROM reservations WHERE run=:fixture`. Preserve duplicate and unexpected rows. For another database, replace the snapshot reader in `adapter.py`.
- For asynchronous work, `pending` must return a single nonnegative integer for that fixture. Remove the example query for a synchronous handler without a pending table.

### Record your first plan

An old plan will reject a changed value tag. In this example the service reserves two seats in the blue section. Replace that tag with your own. Run it on the earlier implementation first. The `--record` option uses the starter schedule `A B A @100ms`, 10 seconds per call and four seconds to settle. It adds a changed-value check if `.asim/conflict.txt` exists. Omit that file for a single-value test.

```sh
printf 'seats/2/blue\n' > .asim/value.txt
trial=$(mktemp -d)
./.asim/check --record "$ASIM" before "$trial/before"
```

A known duplicate should exit 1. Inspect the actual failure and review `"$trial/before/plan.json"`. If setup failed or work was still pending, diagnose that before accepting a plan. Once you have confirmed the intended failure, start the repaired service and replay.

```sh
cp "$trial/before/plan.json" .asim/plan.json
./.asim/check "$ASIM" after "$trial/after"
cat "$trial/after/summary.md"
```

Use actual revision labels in your project. The saved plan contains fingerprints of both value tags. Avoid editing those hashes manually.

### Optional conflict and recovery tests

Use the following only if your service supports these behaviours, both payloads are defined in `settings.json`, and a different quantity under the same key is explicitly rejected. Replace both values together. Review the generated plan before adopting these schedules in CI.

```sh
printf 'seats/2/blue\n' > .asim/value.txt
printf 'seats/3/blue\n' > .asim/conflict.txt
trial=$(mktemp -d)
./.asim/with-service "$ASIM" exercise --build test-1 --out "$trial/verification" \
  --value "$(cat .asim/value.txt)" --conflict-value "$(cat .asim/conflict.txt)" \
  --crash --parallel --precommit --settle-ms 4000 -- ./.asim/adapter
```

```sh
cp "$trial/verification/plan.json" .asim/plan.json
./.asim/check "$ASIM" test-2 "$trial/replayed"
```

Both local and CI runs need `.asim/conflict.txt` for that plan. To remove the conflict check, remove the file and record a new single-value plan. For a post-commit kill the reader must observe the new row independently. Only the client is killed. The interrupted-body check requires a receiver that waits for a complete request body.

## Keep the check in GitHub Actions

Run `"$ASIM" ci-init --exercise` if the pilot has not created the workflow. An identical workflow is safe to reuse. A different workflow is preserved. Generate an upgrade in a fresh directory and review its diff.

For your own code, replace `.asim/with-service` with a launcher that starts your disposable service, waits for readiness, exports both test variables, runs `"$@"`, shuts the service down and returns the verifier’s exit code. If the runner supplies the service and both variables, the existing launcher uses them when the fixture-mode file is absent. Missing configuration must block execution.

Commit the service code, settings, `.asim/` and `.github/workflows/asimulator-ci.yml` together. Keep the three scripts executable. Keep generated reports and databases out of Git. Run the workflow on a clean checkout. Require the job in branch protection only after checking a failing control and a successful repair. The workflow verifies the pinned Linux executable, runs the saved plan and retains redacted reports for seven days.
