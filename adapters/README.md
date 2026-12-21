# adapters/ — every consumer arrives here (Gate 5)

**Status:** Gate 5 complete. Five adapters launch from config with no rebuild:
headless, TUI, web dashboard, creature sim, and notebook (the fifth-adapter
worked example in `docs/ADAPTERS.md`).

**Contract:** adapters depend on `ports` and core public types. They translate
between the outside world and the engine. Adding an adapter requires zero core
edits.

**Must never:** be called from inside a tick; reach into core private state;
require core to know about display, input devices, HTTP, or game engines.

## Launch

```bash
python -m adapters headless --config params/fluidfly-1.0.json --ticks 200 --out artifacts/run.jsonl
python -m adapters tui      --config params/fluidfly-1.0.json --ticks 100 --every 20
python -m adapters web      --config params/fluidfly-1.0.json --port 8000 --ticks 60
python -m adapters game     --config params/fluidfly-1.0.json --seed 42 --ticks 200
python -m adapters notebook --config params/fluidfly-1.0.json --ticks 50
```

Each module is also runnable directly: `python -m adapters.<name> ...`.

## Adapters

| Adapter | Path | What it does |
|---|---|---|
| Headless | `adapters/headless/` | Loads config, optional tape replay, runs engine, writes event log + optional snapshot, prints metrics, exits by status code. |
| TUI | `adapters/tui/` | Downsampled ASCII density heatmap + metrics + event-log pane via `ports.TextRenderer`; optional ANSI animation. |
| Web dashboard | `adapters/web/` | Stdlib HTTP server + HTML/JS canvas: Re, nu, rendezvous rate, latency histogram, reward signal, live event log, field view, replay scrubber, `/api/step`. |
| Creature sim | `adapters/game/` | 40-gene genomes, bodies, metabolism, market upgrades, terrain exploration, player-driven expression drift with plasticity cost proportional to delta. |
| Notebook | `adapters/notebook/` | Markdown renderer for notebook cells; fifth-adapter example built from `docs/ADAPTERS.md` alone. |

See `docs/ADAPTERS.md` for the port conformance kit and a step-by-step recipe
for adding a sixth adapter.
