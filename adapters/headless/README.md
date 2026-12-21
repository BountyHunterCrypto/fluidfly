# adapters/headless — scenario runner (front-end a)

Loads a config, optionally replays an input tape, runs the engine, writes the
canonical event log and optional snapshot, prints a metrics table, and exits by
status code.

```bash
python -m adapters.headless --config params/fluidfly-1.0.json --ticks 200 --out artifacts/run.jsonl
python -m adapters.headless --config params/fluidfly-1.0.json --closed-loop --ticks 60
```

Exit codes: 0 ok, 2 config/tape/setup error, 3 simulation error, 4 I/O or
snapshot error.

Must never: import a renderer or call one inside a tick; hide an error behind a
zero exit code; write to core.
