# adapters/ — every consumer arrives here (Gate 5)

**Status:** planned for Gate 5. Gate 2 has no adapter crates or placeholder code; the deterministic proof runs through `tools/gate1_demo.py`.

**Contract:** adapters depend on `ports` and core public types. They translate between the outside world and the engine. Adding an adapter must require zero core edits.

**Must never:** be called from inside a tick; reach into core private state; require core to know about display, input devices, HTTP, or game engines.

## Planned adapters

| Adapter | Gate | Purpose |
|---|---|---|
| Headless scenario runner | 5 | Load config, run, write canonical event log, exit by status code. |
| TUI | 5 | Field heatmap and log pane. |
| Web dashboard | 5 | Re, nu, rendezvous rate, latency histogram, reward, live event log, field view, replay scrubber. |
| Creature sim | 5 | Dinosaur tracers with bodies, metabolism, genomes, market, terrain exploration. |
| Notebook | 5 | Scientific notebook adapter. |
