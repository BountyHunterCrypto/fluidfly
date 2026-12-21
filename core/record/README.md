# core.record

Deterministic recording and replay primitives.

- `event_log.py` — canonical JSONL event log (`fluidfly-eventlog-v1`), sorted
  keys, compact separators, non-finite rejection, SHA-256.
- `tape.py` — `InputTape`: timestamped external inputs (non-decreasing ticks,
  canonical JSONL, `entries_for_tick` replay cursor, SHA-256).
- `snapshot.py` — content-addressed snapshots (`<sha256>.json`), current format
  v2 with `state_hash`/`hash_algorithm`, forward migration v0->v1->v2 with
  recorded diff, reload hash verification, tamper/future-version rejection.
- `metrics.py` — `MetricSample`, `BoundedMetricQueue` (non-blocking offer,
  explicit `dropped`/`offered` counters), `MetricSink` protocol, and
  `MetricRecorder` event-bus listener. The simulation tick never calls a sink.

Must never: write to a terminal, import display/network/third-party packages,
silently drop samples (drops are counted), or skip a hash/migration check.
