# asimulator 0.3.1

[Install the Linux CLI](PILOT.md) · [Review a real retry](https://asimulator.clear-ridge-650.runkeg.dev/evidence) · [Download the release](https://github.com/rahult/asimulator-site/releases/tag/v0.3.1)

This repository runs the [generated GitHub Actions check](.github/workflows/asimulator-ci.yml) against a disposable local webhook. Inspect the [latest job](https://github.com/rahult/asimulator-site/actions/workflows/asimulator-ci.yml) for the observed keys, first differing checkpoint, timing and offline report. The example uses synthetic data.

## Try a regression

If you ran the [pilot quick start](https://asimulator.clear-ridge-650.runkeg.dev/pilot#install), stay in `webhook-test` and use `python3 -B run.py --asim ../asim --demo`. You can repeat it without creating another project.

From a clone of this repository with the Linux x86-64 CLI on PATH and Python 3.10+ with SQLite, run

```sh
python3 -B run.py --asim asim --demo
```

Expect an intentional failure on the old handler, then a passing replay and a **Fixed** comparison. Open the printed report or read the Markdown summary. The demo creates unique output directories. It leaves the plan and GitHub workflow unchanged.

[Connect your own handler](WEBHOOK.md) · [Schedule reference](docs/exercise.md) · [History checking](docs/histories.md) · [Read-only assistant tools](docs/agents.md)

Run tests against an isolated store. Review which effects the observer captures before relying on a result. The v2 trace example remains under `consumer/`. The CLI and examples are available under MIT or Apache-2.0. The [guided pilot](https://asimulator.clear-ridge-650.runkeg.dev/pilot#pilot) is a separate service.
