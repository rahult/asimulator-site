# Checking concurrent histories

Would a single correct register produce these results if concurrent operations happened in some valid order? Use `check-history` for completed and pending operations. Use asimulator 0.3.0 from the unpacked bundle.

## Try a stale read

```sh
bin="$PWD/asim"
"$bin" check-history examples/history/overlap.json --json
"$bin" check-history examples/history/stale.json --json
```

In both histories a subscription starts as `new`. One write changes it to `active`. One read sees `active`, and a second read returns `new`. The [overlapping case](../examples/history/overlap.json) admits the order 3, 1, 2. In the [stale case](../examples/history/stale.json) the first read completed before the second read began. No order can explain the results. The second command exits 1.

## Input

A single JSON document has `schema_version: 1`, an explicit initial value for every tested key and a nonempty `operations` array. A key is an opaque nonempty string. Values are strings or null for an absent register. Each operation supplies `key`, `call`, `return` and exactly one action.

| Action | Meaning |
| --- | --- |
| `{"read":"active"}` | Read returned this exact string. Use null to mean an absent key. |
| `{"write":"active"}` | Write replaced the register. |
| `{"append":"-paid"}` | Append a suffix, treating an absent key as an empty string. |
| `{"cas":{"from":"new","to":"active","swapped":true}}` | Compare and set. The observed boolean must agree with the previous value. Null for `from` means absent. |

Use nonnegative integer timestamps on one shared monotonic clock or ordered event indices. Intervals are closed. An operation must precede another if its return is strictly earlier than the other call. Ties can overlap. Convert clock domains and account for uncertainty before importing distributed logs.

If the result is unknown, set `return` to null and explicitly include the action. Use `swapped:null` for a pending CAS. A pending call can take effect any time after invocation, including after all completed operations. An unknown read adds no constraint. The checker never marks an incomplete history as passing. Avoid representing known rejected writes as successful ones. This model supports single-key operations, not multi-key atomicity, leases, transactions or arbitrary state machines.

## Reading the output

- **PASS** means every call completed and a legal real-time order exists. The witness lists one-based input operation numbers. The checker replays that order before issuing a pass.
- **FAIL** means there is no legal completion, even accounting for unknown outcomes. A failing key suffices. The reported prefix and blocked candidates show one dead end, not a minimal unsatisfiable history.
- **INCONCLUSIVE** means the history is invalid, the bounded search could not decide, or a legal completion needs missing observations. `compatible` is null for an undecided result, true for a possible completion, and false for a contradiction.

Use `--report fresh.json` to keep a receipt. It contains an input fingerprint and operation numbers. Raw keys and values stay private. Reports should still be treated as internal data. Default limits are 16 MiB of input, 100,000 operations, 300,000 explored states and 20 seconds of search. Use `--max-states` and `--timeout-ms` to adjust the search budget. Resource limits can produce inconclusive results.

## Independent validation

The corpus runner in the source repository translates exactly the Jepsen and partitioned KV cases named in [Porcupine v1.3.1’s tests](https://github.com/anishathalye/porcupine/blob/v1.3.1/porcupine_test.go). They include historical etcd logs. The runner compares compatibility with the upstream expectations and checks every successful witness using separate Python logic. Only the source fingerprints and measurements are retained. These are previously recorded histories, so the results do not establish the behavior of current etcd releases.

The following developer check requires the source repository, Go, Python and an absolute path to the release executable in `bin`.

```sh
go mod download github.com/anishathalye/porcupine@v1.3.1
corpus="$(go env GOMODCACHE)/github.com/anishathalye/porcupine@v1.3.1"
(cd "$corpus" && go test -count=1 -run '^(TestEtcdJepsen|TestKv(1|10|50)Client)')
python3 scripts/compare-porcupine.py "$bin" "$corpus" --out "$(mktemp -d)/results"
```

The source repository includes decisions and individual measurements in `docs/reviews/2026-12-17/history`. The Rust suite additionally compares 19,683 small schedules against a search without memoization or pruning.
