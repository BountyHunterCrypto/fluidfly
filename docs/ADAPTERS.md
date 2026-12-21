# ADAPTERS.md — adding a front-end without reading core source

FLUIDFLY's core is headless. Every consumer is an adapter that depends on
`ports/` and core public types only. Adding an adapter requires **zero core
edits** and no rebuild.

## 1. The rule

```
adapters/*  ->  ports/  ->  core/
```

- `core/` never imports ports, adapters, plugins, display, network, or wall-clock.
- `ports/` defines protocols + two in-repo implementations + conformance kit.
- An adapter may import `ports.*` and public `core.*` APIs (`core.config`,
  `core.sim.Engine`, `core.record`, `core.math`). It must not reach into private
  engine internals or mutate core determinism.

## 2. Ports and conformance

| Port | Protocol | In-repo implementations |
|---|---|---|
| Renderer | `render(frame)`, `frames_rendered()` | `NullRenderer`, `TextRenderer`, `CanvasRenderer` |
| Input | `poll() -> InputEvent | None` | `NullInput`, `ScriptedInput`, `TapeInput` |
| Clock | `now_s()` | `FixedClock`, `SteppingClock` |
| Content pack | `get(key)`, `keys()` | `StaticContentPack`, `MemoryContentPack` |
| Storage | `put(key, bytes)`, `get(key)` | `MemoryStorage`, `FileStorage` |
| Metric sink | `write(samples)`, `flush()` | null/memory/stdout/CSV/JSONL/Parquet in `ports/metric_sinks.py` |

Run the conformance kit from your adapter's tests:

```python
from ports import check_renderer, check_input, check_clock, check_content_pack, check_storage, check_metric_sink
from ports import NullRenderer, TextRenderer, CanvasRenderer, NullInput, ScriptedInput, FixedClock
check_renderer(NullRenderer())
check_renderer(TextRenderer(stream=io.StringIO()))
check_renderer(CanvasRenderer())
check_input(NullInput(), [])
```

If your adapter adds a new port implementation, call the matching `check_*`
function. CI also runs `tests/test_ports.py` against every in-repo port.

## 3. Minimal adapter recipe

1. Create `adapters/<name>/__init__.py`, `__main__.py`, and a module.
2. Load config with `adapters.common.load_adapter_config(path, ticks=..., closed_loop=...)`.
3. Construct `core.sim.Engine(cfg)` (optionally `tape=InputTape.from_file(...)`).
4. Step the engine yourself; never call a renderer from inside a tick.
5. Build a `ports.renderer.Frame` with `adapters.common.build_frame(engine)`.
6. Present it through a `Renderer` (terminal, canvas, HTTP, Markdown, ...).
7. Add a `main(argv)` and `if __name__ == "__main__": raise SystemExit(main())`.
8. Add a test that calls the conformance kit and a smoke run with `ticks=5`.
9. Update `adapters/__main__.py` `ADAPTERS` tuple if you want
   `python -m adapters <name>` dispatch.
10. Add a README stating what the adapter does and what it must never do.

## 4. Worked example: fifth adapter (`adapters/notebook`)

`adapters/notebook/adapter.py` is a complete fifth adapter written from this
document alone. It defines `MarkdownRenderer` (conforms to `Renderer`), uses
`adapters.common.build_frame`, runs the engine, and prints Markdown:

```bash
python -m adapters.notebook --config params/fluidfly-1.0.json --ticks 50
```

## 5. Existing adapters

| Adapter | Launch | What it shows |
|---|---|---|
| Headless | `python -m adapters.headless --config params/fluidfly-1.0.json --ticks 200 --out artifacts/run.jsonl` | Scenario runner, event log, tape replay, snapshot, exit codes |
| TUI | `python -m adapters.tui --config params/fluidfly-1.0.json --ticks 100 --every 20` | ASCII field heatmap + metrics/log pane |
| Web | `python -m adapters.web --config params/fluidfly-1.0.json --port 8000 --ticks 60` | Re, nu, rendezvous rate, latency histogram, reward, live log, field canvas, replay scrubber |
| Creature sim | `python -m adapters.game --config params/fluidfly-1.0.json --seed 42 --ticks 200` | Genomes, metabolism, market, terrain exploration, player-driven plasticity cost |
| Notebook | `python -m adapters.notebook --config params/fluidfly-1.0.json --ticks 50` | Markdown renderer, fifth-adapter example |

All launch from config with no rebuild: `python -m adapters <name> ...` or
`python -m adapters.<name> ...`.

## 6. Never do this

- Do not import `core` private names (underscore-prefixed) or mutate
  `Engine` internals.
- Do not call a renderer, file write, HTTP, or wall clock from a simulation tick.
- Do not add a core import of an adapter/port.
- Do not require third-party packages for the reference adapters; stdlib only
  (optional `pyarrow` only for Parquet metric sink/compile).
- Do not describe the system as an upload, a mind, or a validated biological
  emulation.
