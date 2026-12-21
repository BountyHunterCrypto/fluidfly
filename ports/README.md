# ports/ — adapter contracts (Gate 5)

**Status:** Gate 5 complete. Every port ships at least two in-repo
implementations plus a conformance kit in `ports/conformance.py`.

**Contract:** each port is a small protocol with documented semantics and a
conformance test kit. Ports depend on `core`; `core` never imports `ports`.

## Ports and implementations

| Port | Protocol | In-repo implementations |
|---|---|---|
| Renderer | `render(frame)`, `frames_rendered()` | `NullRenderer`, `TextRenderer`, `CanvasRenderer` (+ `MarkdownRenderer` in adapters/notebook) |
| Input | `poll() -> InputEvent \| None` | `NullInput`, `ScriptedInput`, `TapeInput` |
| Clock | `now_s()` | `FixedClock`, `SteppingClock` |
| Content pack | `get(key)`, `keys()` | `StaticContentPack`, `MemoryContentPack` |
| Storage | `put(key, bytes)`, `get(key)` | `MemoryStorage`, `FileStorage` (rejects absolute keys and `..`) |
| Metric sink | `write(samples)`, `flush()` | `NullMetricSink`, `MemoryMetricSink`, `StdoutMetricSink`, `CsvMetricSink`, `JsonlMetricSink`, optional `ParquetMetricSink` |

## Conformance kit

```python
from ports import check_renderer, check_input, check_clock, check_content_pack, check_storage, check_metric_sink
```

Run `python -m unittest tests.test_ports -v` to exercise every in-repo
implementation; third-party adapters call the same `check_*` functions in their
own tests. `tools/gate5_demo.py` also runs the kit before launching all five
adapters.

## Boundaries

- `core/` never imports `ports/`, `adapters/`, or `plugins/`.
- No renderer call inside a tick; adapters build a `Frame` after stepping.
- File-system/terminal/HTTP/thread concerns stay in ports and adapters.
