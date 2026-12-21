# ports/ — adapter contracts (Gate 5)

**Status:** planned for Gate 5. No port code is committed yet; this directory documents the contract so adapters arrive without core edits.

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
