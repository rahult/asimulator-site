# asimulator 0.3.0

[Install the Linux CLI](PILOT.md) · [Review a real retry](https://asimulator.clear-ridge-650.runkeg.dev/evidence) · [Download the release](https://github.com/rahult/asimulator-site/releases/tag/v0.3.0)

This repository runs the [generated GitHub Actions check](.github/workflows/asimulator-ci.yml) against a disposable local webhook. Inspect the [latest job](https://github.com/rahult/asimulator-site/actions/workflows/asimulator-ci.yml) for the observed keys, first differing checkpoint, timing and offline report. The example uses synthetic data.

## Try a regression

With the Linux x86-64 CLI on your PATH and Python 3.10+ with SQLite, run the following from this checkout.

```sh
./.asim/check asim local-1 results
```

Open `results/report.html`. To see the failing control in a disposable clone, change `.asim/fixture-mode` to `duplicate` and rerun in a fresh directory. Restore `async` and repeat with the same plan. Check that both payments survive once after the retry.

[Connect your own handler](WEBHOOK.md) · [Schedule reference](docs/exercise.md) · [History checking](docs/histories.md) · [Read-only assistant tools](docs/agents.md)

Run tests against an isolated store. Review which effects the observer captures before relying on a result. The v2 trace example remains under `consumer/`. The CLI and examples are available under MIT or Apache-2.0. The [guided pilot](https://asimulator.clear-ridge-650.runkeg.dev/pilot#pilot) is a separate service.
