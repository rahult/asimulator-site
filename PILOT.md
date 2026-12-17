# Verify a webhook retry with asimulator 0.3.1

**Did you already paste the pilot commands?** You should be in `webhook-test`. Skip the installation and [continue with the same project](#see-the-failure-and-the-fix). The checks below use the active `exercise` workflow. The separate `check-retry` command is for teams that already capture JSON traces.

## Start from an empty directory

Use Linux x86-64 with glibc, Bash, curl, tar, coreutils and Python 3.10+ with SQLite. Run the following once in a new directory. The [release](https://github.com/rahult/asimulator-site/releases/tag/v0.3.1) includes checksums, a file manifest and an offline report viewer. No Rust installation or customer credentials are needed.

```sh
base=https://github.com/rahult/asimulator-site/releases/download/v0.3.1
archive=asimulator-retry-v0.3.1-linux-x86_64.tar.gz
curl -fsSLO "$base/$archive" &&
curl -fsSLO "$base/SHA256SUMS" &&
grep -F "  $archive" SHA256SUMS | sha256sum --check - &&
tar -xzf "$archive" &&
cd asimulator-retry-v0.3.1-linux-x86_64 &&
sha256sum --check MANIFEST.sha256 &&
ASIM="$PWD/asim" &&
"$ASIM" init --template webhook webhook-test &&
cd webhook-test &&
"$ASIM" ci-init --exercise &&
./.asim/check "$ASIM" sample results
```

Expect PASS. A separate local process sends two synthetic credits A and B, then retries A. A fresh database reader should find exactly one A and one B. Open `results/report.html` or read `results/summary.md`. The generated job is in `.github/workflows/asimulator-ci.yml`.

## See the failure and the fix

Run from the same `webhook-test` directory. If you opened a new shell, return to that directory first.

```sh
ASIM="${ASIM:-$PWD/../asim}"
python3 -B run.py --asim "$ASIM" --demo
```

The failure is intentional. The old handler saved `AAB`. Replaying its plan against the repaired handler must produce `AB` and a final PASS. The command prints a new report directory each time and does not replace your workflow. This tests bundled examples only.

[Connect your own webhook and save a plan](examples/webhook/README.md#connect-your-own-test-service) · [Active schedules and CI](docs/exercise.md) · [Concurrent histories](docs/histories.md) · [Assistant integration](docs/agents.md)

## Optional checks from the bundle root

Return to the unpacked folder containing `asim` for the rest of this guide. Run `./asim doctor --out self-test` with a fresh output name to verify the bundled HTTP and SQLite controls.

### Compare recorded traces

Use this separate workflow when you already have two v2 JSON observations of a synchronous handler. The verifier reads local files. The adapter supplies the observations.

```sh
out=$(mktemp -d)
python3 examples/retry/observe.py "$out"
./asim check-retry --baseline "$out/before.json" --candidate "$out/after.json"
```

Expect PASS. Use `before.json` again as the candidate to see FAIL. Use `missed.json` to see INCONCLUSIVE. Only PASS exits zero.

### Try the trace-only consumer

The included `consumer/` shows one customer-style Python handler with a frozen failing baseline. This example needs no Rust or asimulator source. Its CI adapter reads the real handler in `example/credits.py`. Substitute your own handler and known failing baseline before relying on the result.

```sh
cd consumer
../asim ci-init
export GITHUB_SHA=local-patch-1
out=$(mktemp -d)
bash .asim/observe.sh "$out/candidate.json"
../asim check-retry --baseline .asim/baseline.json --candidate "$out/candidate.json" \
  --expect-build "$GITHUB_SHA" --report "$out/receipt.json"
cat "$out/receipt.json"
```

To observe a bad patch in the example, remove the uniqueness constraint and conflict handling together in a disposable checkout. A second A must fail. For a stronger test, keep A correct but delete B when A is retried. That must also fail even though each per-delivery count still reads one.

### Adapt the trace-only consumer

1. Pick a single synchronous write. Decide what counts as a business key and which fields define the result. Use an empty, isolated test store for each build. Avoid credentials, production data and raw personal identifiers.
2. On the known broken revision, deliver **A, B, A**. A and B are different logical keys with an identical intended payload. After B close and reopen the store or handler, then issue the original A again. Record only completed invocations. Read each cumulative count independently from the committed store. Record the actual acknowledgement, never the expected one.
3. Reopen once more and read the entire isolated result set. Include unexpected rows and preserve duplicates. Compute each final effect tag from **persisted** values. Never copy the input tag as the answer. Use the same canonical representation on both sides. In our example the tag includes operation, unit, destination and integer amount. For sensitive fixtures use opaque keys and hashes of unambiguous canonical encodings.
4. Keep the confirmed baseline at `.asim/baseline.json`. Build the candidate from the checked-out code. Make `.asim/observe.sh OUTPUT` write a fresh candidate JSON to the path it receives. Fill `build` with the actual tested revision. CI passes `GITHUB_SHA` for a job testing the checkout. The bundled baseline is a teaching fixture only.
5. Run `/path/to/asim ci-init --dir /path/to/project`. Keep `asim.sha256` beside the executable or provide `--sha256` with the **raw Linux executable** hash in SHA256SUMS. Review and commit the workflow, the adapter and the synthetic baseline together. The generator preserves an identical workflow and refuses to replace a different one. On upgrade, generate in a fresh directory and review the diff.
6. Require the retry job to pass in branch protection. It runs on pull requests, pushes to main and manual dispatch. It downloads a specific CLI version, verifies the pinned SHA-256, runs the adapter, checks the build and retains only a redacted receipt for seven days. Run with disposable dependencies and no production secrets. Review any change to the adapter, baseline or pin.

## Evidence v2

See `consumer/.asim/baseline.json` and `consumer/.asim/observe.py`. Count-only v1 files are incomplete. Re-record both sides. All fields are required, unknown fields are rejected, and each file is limited to 1 MiB.

| Field | Meaning |
|---|---|
| `schema_version` | Integer 2 |
| `build` | Distinct, nonempty revision or build identity |
| `deliveries` | Exactly three records with `id`, `payload_tag`, integer `effects` so far for that key and Boolean `acknowledged` |
| `reopened_before_retry` | The adapter observed a fresh connection or restart before delivery three |
| `final_read_after_reopen` | The adapter observed final rows via an independent reopen after the last commit |
| `final_effects` | One record per stored effect, with `id` and `effect_tag`. The order is immaterial. Include every row. |

The baseline must demonstrate counts 1, 1, 2 and exactly the matching A, B, A effects. A candidate needs identical inputs, acknowledgements on all three deliveries, counts 1, 1, 1 and exactly the matching A and B effects. A missing retry, missing control, unconfirmed reopen, unusable baseline, changed input, malformed trace or stale revision cannot earn a pass.

| Exit | Meaning |
|---|---|
| 0 | PASS for this history only |
| 1 | FAIL for an observed violation. Operational errors such as an unwritable report also stop CI. |
| 2 | INCONCLUSIVE for inadequate evidence. Invalid command syntax also exits 2. |

Use `--json` for a machine verdict or `--report NEW_PATH` to save a receipt. The receipt uses BLAKE3 fingerprints, observation counts and a fixed reason. It excludes raw IDs, tags and payloads. Fingerprints are not proof of provenance. Review the adapter and its query. The CLI cannot detect fabricated evidence, missing rows hidden from the query, unobserved effects, races, delayed jobs, payment provider behaviour or delivery schedules outside this test.

## Support and distribution

[Email the pilot team](mailto:rahul.trikha@gmail.com?subject=asimulator%20retry%20pilot) for a private fit check. Send a stack description only. The guided pilot covers one isolated handler and a follow-up rerun. No hosted customer data, SLA or automatic renewal. The CLI and examples follow the repository's MIT OR Apache-2.0 licensing. See the included license texts and third-party notices.
