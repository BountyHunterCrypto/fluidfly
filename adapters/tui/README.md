# adapters/tui — terminal UI (front-end b)

Renders a downsampled density heatmap plus a metrics and event-log pane using
`ports.renderer.TextRenderer`.

```bash
python -m adapters.tui --config params/fluidfly-1.0.json --ticks 100 --every 20
python -m adapters.tui --config params/fluidfly-1.0.json --closed-loop --ticks 60 --every 10
python -m adapters.tui --config params/fluidfly-1.0.json --ticks 40 --every 5 --animate --delay 0.05
```

`render_screen(engine)` returns a string and is used by tests; `run_tui` writes
to a stream. No renderer is called inside a tick.

Must never: import core private state, require a terminal for non-animated
mode, or hide simulation errors.
