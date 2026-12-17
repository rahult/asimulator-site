# Who owns this invoice?

Run a four-worker comparison on a temporary SQLite database with Python 3.10+ and the asimulator Linux binary.

```sh
python3 claim.py --asim /path/to/asim --workers 4 --out invoice-checks
```

Open `invoice-checks/unconditional-1.html` and `invoice-checks/atomic-1.html`. The first implementation reads an open invoice and then writes an owner without checking whether another worker won. The test synchronises workers so each of them reads the same stale value. The second implementation changes the owner only when the invoice is still open. A passing demonstration requires the first version to fail and the second to produce a complete witness with exactly one successful claim.

The Recorder in `recorder.py` wraps calls on one machine and captures invocation and response times using the monotonic clock in nanoseconds. Use only synthetic data. The raw JSON histories include the full values, while the HTML aliases keys and values. The downloadable receipts retain operation numbers and input fingerprints.

The optional PostgreSQL example needs psycopg2 and a private scratch database named `asim_claim_test`. Supply its local socket directory with `--postgres-socket`. The example creates and removes uniquely named test tables. It must not run against a production database.
