# Verify an HTTP handler against saved records

This project exercises a loopback HTTP server and a disposable SQLite database. There is no external network dependency and no API token. The demo runs on Python 3.10 or later with its standard library. Use the Linux x86-64 CLI and fresh output directories.

## From a duplicate to a CI check

From an unpacked Linux bundle, run the following in Bash. Keep the generated project separate from the bundle.

```sh
ASIM="$PWD/asim"
"$ASIM" init --template webhook webhook-test
cd webhook-test
printf 'duplicate\n' > .asim/fixture-mode
./.asim/check "$ASIM" old broken
```

Expect exit 1. Open `broken/report.html` and inspect the second A. The original A should be present twice. Use the same plan with the fixture that commits asynchronously and keeps one effect per key.

```sh
cp broken/plan.json .asim/plan.json
printf 'async\n' > .asim/fixture-mode
./.asim/check "$ASIM" repaired fixed
"$ASIM" ci-init --exercise
```

Expect exit 0 and one record per key. The executable `.asim/with-service` starts a loopback server on an unused port and closes it after the verifier exits. The job runs the same adapter and saved plan on push to main, on pull requests and on manual dispatch. Commit the source files, `.asim/` and the generated workflow. Exclude test outputs. Keep executable bits on all three scripts. The `wrong` fixture saves an extra cent and should fail. The `pending` fixture leaves work unfinished and should return exit 2.

## Run all seven controls

```sh
python3 run.py --asim /path/to/asim --out results
```

### What the seven schedules check

| Directory | Test |
| --- | --- |
| lost-response | The client sends A, verifies its commit via SQL, then is killed before reading the HTTP response. Two histories compare an unkeyed implementation with one that uses a stable business key. |
| changed-value | A second request with A’s key and a different amount must receive a conflict response and leave the original amount intact. |
| interrupted | The client sends all but the final byte of the request, then stops. The test server confirms an interrupted body. The subsequent retry must create a single effect. |
| overlap | Two or four simultaneous deliveries use one key. The runner requires a common measured interval across all HTTP calls and inspects the committed effects. |
| delayed | The endpoint returns 202. A pending-work query must observe the queue drain before the stored records can pass. |

Open a directory’s `report.html` to compare checkpoints. The included before and after implementations are deliberately different. The endpoint is a test fixture, with no production data or real payments.

## Use your own local service

Remove `.asim/fixture-mode` so the example can no longer run. Start your project’s handler with a disposable database. Use the same fixture-specific prefix in your service and SQL queries, with an isolated namespace for every test. Edit `settings.json` to match your API. Keep `adapter.py` unchanged if these conventions work for your service.

- `path` is a POST path on 127.0.0.1. The adapter only connects to the explicit local port and never follows redirects.
- `accepted` lists successful 2xx responses. `rejected` lists explicit 409 or 422 responses for conflicting payloads. A timeout or unrelated server error cannot prove correct rejection.
- `payloads` maps a synthetic tag to a JSON body. Exact string values `$fixture`, `$key` and `$business_id` become a unique run prefix, one letter and a stable prefixed key. The HTTP Idempotency-Key header uses that stable prefixed key.
- `read` is a trusted read-only SQLite query with the named parameter `:fixture`. Return two text columns containing the original letter and a canonical representation of the persisted result. Include every row within scope. Never group away duplicates.
- `pending` is optional. It must return one integer count of unfinished work in this fixture. Both queries execute against one consistent read-only snapshot per observation.

```sh
export ASIM_TEST_PORT=18765
export ASIM_TEST_DB=/absolute/path/to/test.sqlite
/path/to/asim exercise --build local-1 --out verification \
  --value USD/700/wallet --conflict-value USD/701/wallet \
  --crash --parallel --precommit --settle-ms 4000 \
  -- python3 adapter.py settings.json
```

For CI, replace `.asim/with-service` with your service launcher. It receives the verifier command and its arguments. Start the disposable service, wait for readiness, export `ASIM_TEST_PORT` and `ASIM_TEST_DB`, run `"$@"`, then shut down and return the verifier exit code. If the runner already supplies a test service and both variables, the existing launcher uses those settings when the fixture-mode file is absent. An absent service must block the test. The example uses SQLite. For another database, replace the read function in `adapter.py` with an independent, read-only query. Set `.asim/value.txt` to your synthetic effect tag, record a new plan if that tag changes and check the old and repaired builds before requiring CI.

For a post-commit kill, the reader must see no existing effect for that key before the request, then observe the new row independently. This mode stops a client, not the database or service. The receiver must wait for a complete request body for the interrupted-body test. Use only the scenarios appropriate to the contract. The runner cannot detect late work after a falsely settled snapshot, external side effects, or a query that hides records.
