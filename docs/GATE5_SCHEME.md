# FLUIDFLY — Gate 5 scheme in detail (ports + adapters)

This document explains what Gate 5 adds, how every port and adapter works, and
how the pieces connect. It describes the code currently in the repository.

**Status:** Gates 1–5 are implemented and tested (159 unit tests). Gate 6
(plugins/economy/evolution, full CNS data, performance, release) is next.

**What this is:** a deterministic, headless simulation engine with
connectome-constrained control and five config-launched adapters. **What it is
not:** a mind upload, a validated biological emulation, a network tool, or a
game. Say *connectome-constrained*, never "uploaded fly" or "uploaded mind".

---

## 1. System picture

```
                         +------------------------------+
                         |  params/fluidfly-1.0.json    |
                         |  schema v3 (core, all Gate   |
                         |  3 features disabled default)|
                         +--------------+---------------+
                                        |
              +-------------------------+--------------------------+
              |                                                    |
              v                                                    v
     +------------------+                                +---------------------+
     |  core/ (pure)    |                                |  adapters/*         |
     |  field, agents,  |<---- public APIs only --------|  headless, tui, web,|
     |  brain, coupling,|                                |  game, notebook     |
     |  scalar, record, |                                +----------+----------+
     |  sim, config,    |                                           |
     |  math            |                                           v
     +--------+---------+                                +---------------------+
              ^                                          |  ports/             |
              |                                          |  Renderer, Input,   |
              | never imports                            |  Clock, ContentPack,|
              |                                          |  Storage, MetricSink|
              +------------------------------------------+  + conformance kit   |
                                                         +---------------------+
```

Dependency direction:

```
adapters/*  ->  ports/  ->  core/
```

`core/` imports only the stdlib allow-list in `core/manifest.json` plus `math`
and `core.*`. `tools/check_core_purity.py` AST-scans `core/**/*.py`; CI fails on
any forbidden import. `adapters/` and `ports/` never appear in core.

---

## 2. Ports (`ports/`)

Every port is a `typing.Protocol` with at least two in-repo implementations and
a conformance check in `ports/conformance.py`.

| Port | Protocol | Implementations | Purpose |
|---|---|---|---|
| Renderer | `render(frame)`, `frames_rendered()` | `NullRenderer`, `TextRenderer`, `CanvasRenderer` (+ `MarkdownRenderer` in adapters/notebook) | Present a `Frame` snapshot; never called inside a tick |
| Input | `poll() -> InputEvent \| None` | `NullInput`, `ScriptedInput`, `TapeInput` | External events; `TapeInput` wraps `core.record.InputTape` |
| Clock | `now_s()` | `FixedClock`, `SteppingClock` | Injected time for adapters; sim logic never reads wall clock |
| Content pack | `get(key)`, `keys()` | `StaticContentPack`, `MemoryContentPack` | Read-only named byte blobs |
| Storage | `put(key, bytes)`, `get(key)` | `MemoryStorage`, `FileStorage` | Relative-key store; rejects absolute keys and `..` |
| Metric sink | `write(samples)`, `flush()` | null, memory, stdout, CSV, JSONL, optional Parquet (`ports/metric_sinks.py`) | Consumer-side telemetry; bounded queue in core counts drops |

### Frame

`ports.renderer.Frame` is a frozen snapshot:

```
tick, time_s, grid_dims (nx,ny,nz),
density (2D slice rows=y, cols=x), speed (2D slice),
metrics (dict), events (tuple of log lines)
```

`adapters.common.build_frame(engine)` builds it after stepping, including
`cfl`, `mass_drift`, `pressure_residual`, `max_speed_m_s`, `q_max_s2`, `cores`,
`nu_m2_s`, `reynolds`, and `reward_total`.

### Conformance kit

`ports/conformance.py` exports `check_renderer`, `check_input`, `check_clock`,
`check_content_pack`, `check_storage`, `check_metric_sink`, `sample_frame`.
`tests/test_ports.py` runs the kit against every in-repo implementation;
third-party adapters call the same checks in their tests.

---

## 3. Adapters (`adapters/`)

All adapters launch from config with no rebuild:

```bash
python -m adapters headless --config params/fluidfly-1.0.json --ticks 200 --out artifacts/run.jsonl
python -m adapters tui      --config params/fluidfly-1.0.json --ticks 100 --every 20
python -m adapters web      --config params/fluidfly-1.0.json --port 8000 --ticks 60
python -m adapters game     --config params/fluidfly-1.0.json --seed 42 --ticks 200
python -m adapters notebook --config params/fluidfly-1.0.json --ticks 50
```

`adapters/__main__.py` dispatches to `adapters.<name>` via `runpy`; each module
is also runnable directly. `adapters/common.py` provides
`load_adapter_config(path, ticks=..., closed_loop=...)`, `closed_loop_config`,
`build_frame`, `frame_to_dict`, `event_line`, `run_ticks`.

### a) Headless scenario runner (`adapters/headless/`)

`run_headless(config_path, ticks=None, out=None, tape=None, snapshot_dir=None,
closed_loop=False, quiet=False) -> int`:

1. Load and validate config (`core.config.load_config`); optional `--closed-loop`
   enables the Gate 3 loop; optional `--ticks` overrides `time.max_ticks`.
2. Optional `--tape` replays an `InputTape` via `Engine(cfg, tape=...)`.
3. `engine.run()`.
4. Optional `--out` writes canonical event log; optional `--snapshot-dir` writes
   a content-addressed snapshot via `core.record.SnapshotStore`.
5. Prints metrics: ticks, events, event-log SHA-256, state hash, CFL, mass drift,
   Reynolds, nu, cores last tick, reward total.
6. Exit codes: 0 ok, 2 config/tape/setup, 3 simulation, 4 I/O or snapshot.

### b) TUI (`adapters/tui/`)

- `render_screen(engine, width=48, height=12, log_tail=6)` builds a Frame and
  feeds `ports.TextRenderer`, returning a string: title line, ASCII density
  heatmap (ramp ` .:-=+*#%@`), metrics line, last log lines.
- `run_tui(config_path, ticks, every, animate, closed_loop, stream, delay_s)`
  steps the engine and writes a screen every `every` ticks (and the final tick).
  With `--animate` it emits `\x1b[2J\x1b[H` before each screen; `--delay` sleeps
  between frames (adapter-side only).
- `tests/test_adapters.py` checks screen content and non-animated stream output.

### c) Web dashboard (`adapters/web/`)

Stdlib-only `ThreadingHTTPServer` + HTML/JS canvas. No third-party deps.

`DashboardState(config_path, closed_loop=True, max_frames=600, max_events=1000)`:
- Owns `Engine`, bounded `frames` list, bounded `events` list, per-tick
  latency samples (wall-clock measured in the adapter, never in core), reward
  total.
- `step_once()` times `engine.step()` with `time.perf_counter()`, captures a
  frame, appends new events, updates reward total for `delivery` events.
- `run_ticks(n)` steps n times.
- `latency_histogram()` buckets milliseconds into `<=0.5, <=1, <=2, <=5, <=10,
  <=50, >50` ms.
- `state_payload()` returns: `tick`, `time_s`, `grid_dims`, `re`, `nu`, `cfl`,
  `mass_drift`, `pressure_residual`, `max_speed_m_s`,
  `rendezvous_rate_per_tick` (mean cores over last 20 frames), `latency_last_ms`,
  `latency_histogram`, `reward_total`, `reward_signal`, `field` (density + speed
  slices), `events` (last 25), `frame_count`, `first_tick`, `last_tick`.
- `frame_payload(tick)` returns one recorded frame for the replay scrubber.
- `events_since(seq)` returns events with `seq >= N`.

HTTP routes:

| Method | Path | Result |
|---|---|---|
| GET | `/` | HTML dashboard |
| GET | `/api/state` | JSON state payload |
| GET | `/api/frame?tick=N` | JSON frame or 404 |
| GET | `/api/events?since=N` | JSON events |
| POST | `/api/step` `{"ticks": N}` | advance engine (0..10000), return state |

Dashboard HTML includes: Re, nu, rendezvous rate, latency last + histogram,
reward signal, tick, live event log, field density canvas, replay scrubber
slider. JS polls `/api/state` every 750 ms; moving the slider fetches
`/api/frame?tick=N` and redraws.

`create_server(config_path, host, port, ticks, closed_loop, max_frames)` builds
state, runs `ticks` to populate history, and returns `(server, state)`; tests
bind port 0 and fetch endpoints.

### d) Creature sim (`adapters/game/`)

Built entirely in the adapter; core is untouched.

- **Genome:** 40 genes in [0,1]; `Genome.random(rng)`, `mutate(rng, rate,
  sigma)` keeps bounds, `to_dict`/`from_dict`. Derived traits: `size` (gene 0),
  `speed` (gene 1), `metabolism` (gene 2), `digestion` (gene 3), `sense`
  (gene 4), `behavior` (genes 10–15, six values).
- **Terrain:** `size x size` grid with resources 0.2–1.2 and obstacles;
  `resource_at`, `consume`, `passable`, `explored_fraction(visited)`.
- **Creature:** `creature_id`, `genome`, `x`, `y`, `heading`, `energy`,
  `currency`, `age`, `alive`, `behavior`, `plasticity_spent`, `upgrades`.
- **Market:** six items (`flagella`, `digestive_gland`, `metabolic_core`,
  `sensor_crown`, `armor_plates`, `plastic_brain`), each with cost, gene index,
  delta, and named force term; `buy` edits one gene, charges currency, records
  trade/spend; `buy_best_affordable` picks cheapest affordable.
- **Player:** scripted forager moving to the highest-resource passable neighbor;
  has a 6D behavior vector. Creatures within `influence_radius` (Manhattan)
  drift their expression toward the player's behavior.
- **Plasticity cost:** `apply_plasticity` computes clamped deltas, cost =
  `cost_coeff * sum(|delta|)`; if energy > cost, energy is deducted and behavior
  updated. Cost scales with delta, not expression level; zero delta is free.
- **CreatureSim loop per tick:** `engine.step()`, player step, then for each
  alive creature: age++, energy -= metabolism*(0.5+0.5*size); death at <= 0;
  optional field-velocity heading drift (closed-loop runs); random turn; move
  one passable cell; mark visited; consume resource (digestion-scaled) -> energy
  + currency; every 20 ticks try market purchase; player-influence plasticity;
  reproduce if energy > 1.8 and population < carrying_capacity (energy -= 1,
  mutated child spawned at parent cell, births++).
- **Metrics:** tick, population, births, deaths, mean_energy, mean_currency,
  market_trades, market_spent, plasticity_spent, explored_fraction,
  remaining_resource, carrying_capacity.

### e) Notebook / fifth adapter (`adapters/notebook/`)

`MarkdownRenderer` implements `Renderer`: Markdown heading, ASCII density
heatmap code block, metrics table, event tail. `run_notebook` steps the engine
and returns the Markdown. It is the worked example for `docs/ADAPTERS.md` (A7).

---

## 4. Launching from config

Every adapter takes `--config` pointing at a validated schema-v3 parameter file.
`adapters.common.load_adapter_config` loads it and optionally:
- overrides `time.max_ticks` with `--ticks`;
- enables a small Gate 3 closed loop with `--closed-loop` (8 tracers, 32-neuron
  surrogate brain, linear bridge, scalar field enabled).

No adapter edits core, and no adapter needs a rebuild. `adapters/__main__.py`
maps `python -m adapters <name> ...` to `adapters.<name>`.

---

## 5. Conformance and tests

`tests/test_ports.py` (6 tests): renderers (Null, Text, Canvas, Markdown),
inputs (Null, Scripted, Tape), clocks, content packs, storages, metric sinks.
`tests/test_adapters.py` (7 tests): headless run + exit codes + closed loop,
TUI screen/stream, web endpoints + replay + step, notebook Markdown.
`tests/test_game.py` (6 tests): genome round-trip/bounds/invalid, market,
plasticity cost scaling, twin determinism/seed sensitivity, carrying capacity /
exploration / plasticity, terrain consume/obstacles.
`tools/gate5_demo.py` runs the conformance kit and launches all five adapters
from `params/fluidfly-1.0.json`; prints a Gate 5 summary and exits non-zero on
failure.

```bash
python -m unittest tests.test_ports tests.test_adapters tests.test_game -v
python tools/gate5_demo.py
python scripts/ff.py test   # full 159-test suite + all gate demos + size
```

---

## 6. Honest limits and Gate 6 next

- Web dashboard is read-mostly: it records frames during a run and supports
  replay scrubbing and `/api/step`; it does not yet run an unbounded live
  background loop with backpressure.
- Creature sim is a deterministic procedural toy in the adapter; it is not a
  biological model and does not use the Gate 6 plugin system.
- The fifth adapter (notebook) was written by the same team; independent A7
  verification by an outside reader is still pending (marked PARTIAL in
  `GATE_STATUS.md`).
- Pure-Python performance remains below the Gate 6 1e6 tracer-steps/sec floor.
- Gate 6 adds: economy/genetics/evolution plugins (E3–E11), full CNS manifest
  entries (MaleCNS v1.0, BANC v888, synapse/skeleton tables), full-cns artifact
  path in config, `--commercial` mode, coverage tooling, installers/tags, and
  the remaining quality/release items.
