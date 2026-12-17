# Inspect asimulator reports with a coding assistant

The 0.3.1 binary supports a read-only [Model Context Protocol server](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/stdio). It communicates over standard input and output. There is no HTTP listener, workspace search or tool for executing a command.

## Start with the four example runs

From an MCP client that launches a local process, set the executable to the absolute path of `asim` and the arguments to `["mcp"]`. This uses only the four recorded examples. The CLI does not install itself into client settings.

For a specific local run, use `["mcp","--report","/absolute/path/to/report.json"]`. Repeat the report option to compare several runs. Pass `--samples` to include bundled examples alongside explicit inputs. A server reads its inputs at startup and keeps a snapshot. Restart it to load a new run. A standard configuration entry looks like this. Replace both paths with local paths.

```json
{
  "mcpServers": {
    "asimulator": {
      "command": "/absolute/path/to/asim",
      "args": ["mcp", "--report", "/absolute/path/to/report.json"]
    }
  }
}
```

Use synthetic data and review reports before connecting an assistant. The process stays local, but the client may send tool results to its selected model provider. The server exposes a fixed projection of checkpoint data. A redacted hash is a fingerprint and may still identify a known value.

## Example investigation

Ask the assistant to list runs, inspect the first NATS failure and compare what each server saved after the restore. Request a replay plan for the second schedule. Save that JSON in the repository after review and supply the trusted adapter explicitly to `asim exercise --replay`.

| Tool | Arguments | Result |
| --- | --- | --- |
| `list_runs` | None | Counts and build fingerprints of the selected runs |
| `inspect_case` | One-based `run` and `case` integers | Synthetic aliases, effects at each checkpoint, measured overlap, crash/restore evidence, observed issue and suggested next investigation |
| `replay_plan` | One-based `run` and `case` integers | Schedule and payload fingerprint, with no executable paths or commands |
| `history_verdict` | None | Available with `--history history.json`. The [history checker](histories.md) runs once at startup |
| `retry_receipt` | None | Available with `--baseline before.json --candidate after.json`. The verifier runs once at startup and supports `--expect-build` |

The endpoint supports [per-request discovery](https://modelcontextprotocol.io/specification/2026-07-28/basic/lifecycle) and [legacy initialization](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle). A read-only tool cannot prove a report was captured honestly. The adapter, source revision and store selection remain part of the review.
