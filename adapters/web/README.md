# adapters/web — live dashboard (front-end c)

Stdlib-only HTTP server (`http.server`) serving an HTML/JS dashboard and JSON
endpoints. No third-party dependencies, no rebuild.

```bash
python -m adapters.web --config params/fluidfly-1.0.json --port 8000 --ticks 60
# open http://127.0.0.1:8000/
```

Panels: Reynolds number `Re`, kinematic viscosity `nu`, rendezvous cores per
tick, per-tick latency histogram, reward signal, live event log, field density
canvas, and a replay scrubber backed by recorded frames.

API: `GET /api/state`, `GET /api/frame?tick=N`, `GET /api/events?since=N`,
`POST /api/step {"ticks": N}`.

The server steps the engine and records frames/latencies; the dashboard polls
asynchronously. No renderer is called inside a simulation tick; core is
untouched.

Must never: import core private state, require network access beyond localhost
by default, or mutate core determinism.
