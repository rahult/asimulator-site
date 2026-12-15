# asimulator retry verification

[Try the seven cases](https://asimulator.clear-ridge-650.runkeg.dev/pilot) · [Download the Linux x86-64 CLI](https://github.com/rahult/asimulator-site/releases/tag/v0.2.0) · [Integration guide](PILOT.md)

This repository runs the generated [retry workflow](.github/workflows/asimulator-ci.yml) against a [sample credit handler](example/credits.py). It has no Rust workspace. The [adapter](.asim/observe.py) uses disposable SQLite stores, synthetic events and an independent final read. The [failing baseline](.asim/baseline.json) is fixed. Only the redacted verification receipt is retained by the workflow.

Use your own business key, expected effect, actual handler and independent query before relying on the verdict. A pass covers the observed sequential case only. For a guided session, [request a private fit call](mailto:rahul.trikha@gmail.com?subject=asimulator%20retry%20pilot). Send no code, secrets or customer data.

The CLI and example are available under MIT or Apache-2.0 at your option. The guided pilot is a separate service.
