# ports/ — adapter contracts (Gate 5)

**Status:** Gate 4 adds `ports/metric_sinks.py` (null, memory, stdout, CSV,
JSONL, optional Parquet sinks). The remaining port contracts (renderer, input,
clock, content pack, storage) and conformance kit are Gate 5.

**Contract:** each port is a small protocol/trait with documented semantics and a conformance test kit. Ports depend on `core`; `core` never imports `ports`. At least two in-repo implementations per port are required before the gate closes.

## Planned ports

| Port | Semantics | Planned in-repo implementations |
|---|---|---|
| Renderer | Present a frame snapshot; never called from a tick | Null renderer, capture renderer |
| Input | Poll external events; tape records every event for replay | Null input, scripted input |
| Metric sink | Record named scalar samples; telemetry is a consumer | Null sink, memory sink |
| Clock | Inject time; simulation logic never reads the wall clock | Fixed clock, stepping clock |
| Content pack | Read-only named byte blobs | Static pack, memory pack |
| Storage | Relative-key key/value store; reject `..` and absolute paths | Memory storage, file storage |

The full headless, TUI, web-dashboard, and creature-sim adapters arrive at Gate 5. Gate 2 ships no placeholder adapters.
