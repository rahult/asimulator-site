# First retry test

From this folder with Python 3.10+ and the Linux CLI run

```sh
/path/to/asim exercise --build sample-1 --out results \
  --value credit/USD/wallet-1/700 \
  --conflict-value credit/USD/wallet-1/701 \
  --crash --precommit --parallel -- python3 exercise.py
```

Open `results/report.html`. The runner launches a fresh adapter process for each action. The adapter invokes `example/credits.py` and reads persisted SQLite records independently. To test the detector, change the amount written in the application, use another output directory and confirm the run fails. Restore the original and rerun using `--replay results/plan.json`, the same value and conflict tags, and no scenario generation flags.

To integrate into CI, replace the sample operation, database setup and observation query with test-only versions for your own handler. Record the payload tag in `.asim/value.txt`. If your chosen schedule includes conflicts, put the alternate tag in `.asim/conflict.txt`. Copy a reviewed plan to `.asim/plan.json`. Verify that `.asim/adapter` is executable. Run `/path/to/asim ci-init --exercise` with a released binary and its checksum sidecar. With a vendored Linux CLI at `.asim/asim-linux-x86_64`, run `/path/to/asim ci-init --exercise --vendored` using the same binary and its checksum sidecar.

The sample only tests the included Python handler. A passing sample cannot establish a customer application's correctness.
