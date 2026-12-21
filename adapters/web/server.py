# SPDX-License-Identifier: Apache-2.0
"""Web dashboard adapter (front-end c), stdlib-only HTTP server.

Endpoints:
  GET  /                 dashboard HTML (canvas field view, metrics, log, replay slider)
  GET  /api/state        current metrics + latest field slice + events
  GET  /api/frame?tick=N one recorded frame for the replay scrubber
  GET  /api/events?since=N events with seq >= N
  POST /api/step         {"ticks": N} advance the engine N ticks (bounded)
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from adapters.common import build_frame, frame_to_dict, load_adapter_config  # noqa: E402
from core.sim import Engine  # noqa: E402

DEFAULT_CONFIG = ROOT / "params" / "fluidfly-1.0.json"
LATENCY_BUCKETS_MS = (0.5, 1.0, 2.0, 5.0, 10.0, 50.0, float("inf"))


class DashboardState:
    """Engine + bounded frame/event history for the web dashboard."""

    def __init__(self, config_path: str | Path = DEFAULT_CONFIG, *, closed_loop: bool = True,
                 max_frames: int = 600, max_events: int = 1000):
        self.config = load_adapter_config(config_path, closed_loop=closed_loop)
        self.engine = Engine(self.config)
        self.max_frames = int(max_frames)
        self.max_events = int(max_events)
        self.frames: List[Dict[str, Any]] = []
        self.events: List[Dict[str, Any]] = []
        self.latencies_s: List[float] = []
        self.reward_total = 0.0
        self._event_cursor = 0
        self._lock = threading.Lock()
        self._capture()

    def _capture(self) -> Dict[str, Any]:
        frame = build_frame(self.engine)
        data = frame_to_dict(frame)
        self.frames.append(data)
        if len(self.frames) > self.max_frames:
            self.frames = self.frames[-self.max_frames:]
        all_events = self.engine.events.events
        for ev in all_events[self._event_cursor:]:
            self.events.append({"seq": ev.seq, "tick": ev.tick, "kind": ev.kind, "data": dict(ev.data)})
            if ev.kind == "delivery":
                self.reward_total += float(ev.data.get("reward", 0.0))
        self._event_cursor = len(all_events)
        if len(self.events) > self.max_events:
            self.events = self.events[-self.max_events:]
        return data

    def step_once(self) -> Dict[str, Any]:
        with self._lock:
            t0 = time.perf_counter()
            self.engine.step()
            elapsed = time.perf_counter() - t0
            self.latencies_s.append(elapsed)
            if len(self.latencies_s) > self.max_frames:
                self.latencies_s = self.latencies_s[-self.max_frames:]
            return self._capture()

    def run_ticks(self, ticks: int) -> int:
        if not isinstance(ticks, int) or isinstance(ticks, bool) or ticks < 0:
            raise ValueError("ticks must be a non-negative integer")
        for _ in range(ticks):
            self.step_once()
        return ticks

    def latency_histogram(self) -> Dict[str, int]:
        counts = [0] * (len(LATENCY_BUCKETS_MS) + 1)
        for seconds in self.latencies_s:
            ms = seconds * 1000.0
            placed = False
            for i, edge in enumerate(LATENCY_BUCKETS_MS):
                if ms <= edge:
                    counts[i] += 1
                    placed = True
                    break
            if not placed:
                counts[-1] += 1
        labels = [f"<={edge:g}ms" if edge != float("inf") else ">50ms" for edge in LATENCY_BUCKETS_MS]
        return {label: count for label, count in zip(labels, counts)}

    def state_payload(self) -> Dict[str, Any]:
        with self._lock:
            latest = self.frames[-1] if self.frames else frame_to_dict(build_frame(self.engine))
            m = latest["metrics"]
            recent = self.frames[-20:]
            rendezvous_rate = (sum(f["metrics"].get("cores", 0.0) for f in recent) / len(recent)
                               if recent else 0.0)
            lat = self.latencies_s[-1] if self.latencies_s else 0.0
            return {
                "tick": latest["tick"],
                "time_s": latest["time_s"],
                "grid_dims": latest["grid_dims"],
                "re": m.get("reynolds", 0.0),
                "nu": m.get("nu_m2_s", 0.0),
                "cfl": m.get("cfl", 0.0),
                "mass_drift": m.get("mass_drift", 0.0),
                "pressure_residual": m.get("pressure_residual", 0.0),
                "max_speed_m_s": m.get("max_speed_m_s", 0.0),
                "rendezvous_rate_per_tick": rendezvous_rate,
                "latency_last_ms": lat * 1000.0,
                "latency_histogram": self.latency_histogram(),
                "reward_total": self.reward_total,
                "reward_signal": self.reward_total,
                "field": {"density": latest["density"], "speed": latest["speed"]},
                "events": self.events[-25:],
                "frame_count": len(self.frames),
                "first_tick": self.frames[0]["tick"] if self.frames else 0,
                "last_tick": latest["tick"],
            }

    def frame_payload(self, tick: int) -> Optional[Dict[str, Any]]:
        with self._lock:
            for frame in reversed(self.frames):
                if frame["tick"] == tick:
                    return frame
        return None

    def events_since(self, seq: int) -> List[Dict[str, Any]]:
        with self._lock:
            return [ev for ev in self.events if ev["seq"] >= seq]


DASHBOARD_HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>FLUIDFLY dashboard</title>
<style>
body{font-family:system-ui,sans-serif;background:#0b1020;color:#dbe7ff;margin:0;padding:18px}
h1{font-size:18px;margin:0 0 12px}
.grid{display:grid;grid-template-columns:minmax(320px,1.2fr) minmax(300px,1fr);gap:16px}
.panel{background:#121a33;border:1px solid #24345f;border-radius:8px;padding:12px}
.metrics{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}
.metric{background:#0b1430;border-radius:6px;padding:8px}
.metric .k{font-size:11px;color:#8fa8d8}.metric .v{font-size:18px;font-variant-numeric:tabular-nums}
canvas{width:100%;height:auto;image-rendering:pixelated;background:#050914;border-radius:6px}
pre{max-height:220px;overflow:auto;font-size:11px;line-height:1.35;margin:0;white-space:pre-wrap}
input[type=range]{width:100%}
</style></head><body>
<h1>FLUIDFLY live dashboard</h1>
<div class="grid">
  <div class="panel">
    <canvas id="field" width="240" height="240"></canvas>
    <div style="margin-top:8px">Replay scrubber <span id="scrubLabel">0</span>
      <input id="scrub" type="range" min="0" max="0" value="0">
    </div>
  </div>
  <div class="panel">
    <div class="metrics">
      <div class="metric"><div class="k">Re</div><div class="v" id="re">-</div></div>
      <div class="metric"><div class="k">nu (m^2/s)</div><div class="v" id="nu">-</div></div>
      <div class="metric"><div class="k">rendezvous / tick</div><div class="v" id="rendezvous">-</div></div>
      <div class="metric"><div class="k">reward signal</div><div class="v" id="reward">-</div></div>
      <div class="metric"><div class="k">latency last (ms)</div><div class="v" id="latency">-</div></div>
      <div class="metric"><div class="k">tick</div><div class="v" id="tick">-</div></div>
    </div>
    <h3 style="font-size:13px;margin:12px 0 6px">Latency histogram</h3>
    <pre id="hist"></pre>
    <h3 style="font-size:13px;margin:12px 0 6px">Live event log</h3>
    <pre id="log"></pre>
  </div>
</div>
<script>
let scrubbing=false;
function drawField(f){
  const c=document.getElementById('field'), ctx=c.getContext('2d');
  const d=f.density, rows=d.length, cols=d[0].length;
  const cw=c.width/cols, ch=c.height/rows;
  let lo=Infinity, hi=-Infinity;
  for(const row of d) for(const v of row){ if(v<lo)lo=v; if(v>hi)hi=v; }
  for(let y=0;y<rows;y++) for(let x=0;x<cols;x++){
    const t=hi>lo?(d[y][x]-lo)/(hi-lo):0;
    const r=Math.round(20+220*t), g=Math.round(40+120*t), b=Math.round(120+100*(1-t));
    ctx.fillStyle=`rgb(${r},${g},${b})`; ctx.fillRect(x*cw,y*ch,Math.ceil(cw),Math.ceil(ch));
  }
}
function renderLog(events){
  document.getElementById('log').textContent=events.map(e=>`t${e.tick} ${e.kind} ${JSON.stringify(e.data)}`).join('\\n');
}
async function refresh(){
  if(scrubbing) return;
  const s=await (await fetch('/api/state')).json();
  document.getElementById('re').textContent=s.re.toFixed(3);
  document.getElementById('nu').textContent=s.nu.toExponential(2);
  document.getElementById('rendezvous').textContent=s.rendezvous_rate_per_tick.toFixed(3);
  document.getElementById('reward').textContent=s.reward_signal.toFixed(2);
  document.getElementById('latency').textContent=s.latency_last_ms.toFixed(3);
  document.getElementById('tick').textContent=s.tick;
  document.getElementById('hist').textContent=JSON.stringify(s.latency_histogram,null,1);
  renderLog(s.events);
  drawField(s.field);
  const scrub=document.getElementById('scrub');
  scrub.min=s.first_tick; scrub.max=s.last_tick;
  if(!scrubbing) scrub.value=s.last_tick;
  document.getElementById('scrubLabel').textContent=scrub.value;
}
const scrub=document.getElementById('scrub');
scrub.addEventListener('input',async()=>{
  scrubbing=true; document.getElementById('scrubLabel').textContent=scrub.value;
  const f=await (await fetch('/api/frame?tick='+encodeURIComponent(scrub.value))).json();
  if(f && f.density) drawField(f);
});
scrub.addEventListener('change',()=>{ scrubbing=false; refresh(); });
refresh(); setInterval(refresh, 750);
</script></body></html>"""


class _Handler(BaseHTTPRequestHandler):
    state: DashboardState = None  # type: ignore[assignment]

    def log_message(self, fmt: str, *args: Any) -> None:
        return

    def _send(self, code: int, body: bytes, content_type: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj: Any, code: int = 200) -> None:
        self._send(code, json.dumps(obj, sort_keys=True, allow_nan=False).encode("utf-8"),
                   "application/json; charset=utf-8")

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)
        if path == "/":
            self._send(200, DASHBOARD_HTML.encode("utf-8"), "text/html; charset=utf-8")
        elif path == "/api/state":
            self._json(self.state.state_payload())
        elif path == "/api/frame":
            try:
                tick = int(qs.get("tick", ["-1"])[0])
            except ValueError:
                self._json({"error": "bad tick"}, 400)
                return
            frame = self.state.frame_payload(tick)
            if frame is None:
                self._json({"error": "tick not found", "tick": tick}, 404)
            else:
                self._json(frame)
        elif path == "/api/events":
            try:
                since = int(qs.get("since", ["0"])[0])
            except ValueError:
                self._json({"error": "bad since"}, 400)
                return
            self._json({"events": self.state.events_since(since)})
        else:
            self._json({"error": "not found"}, 404)

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path != "/api/step":
            self._json({"error": "not found"}, 404)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length) if length else b"{}"
            payload = json.loads(body.decode("utf-8"))
            ticks = int(payload.get("ticks", 1))
            if not (0 <= ticks <= 10000):
                raise ValueError("ticks out of range")
        except Exception as exc:
            self._json({"error": str(exc)}, 400)
            return
        self.state.run_ticks(ticks)
        self._json({"ok": True, "ticks": ticks, "state": self.state.state_payload()})


def create_server(config_path: str | Path = DEFAULT_CONFIG, *, host: str = "127.0.0.1",
                  port: int = 0, ticks: int = 60, closed_loop: bool = True,
                  max_frames: int = 600) -> Tuple[ThreadingHTTPServer, DashboardState]:
    """Create a configured HTTP server and dashboard state (port 0 picks a free port)."""
    state = DashboardState(config_path, closed_loop=closed_loop, max_frames=max_frames)
    state.run_ticks(ticks)

    class Handler(_Handler):
        pass
    Handler.state = state
    server = ThreadingHTTPServer((host, port), Handler)
    server.daemon_threads = True
    return server, state


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Parse CLI arguments and serve the web dashboard until interrupted."""
    parser = argparse.ArgumentParser(prog="fluidfly-web", description="FLUIDFLY web dashboard")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--ticks", type=int, default=60)
    parser.add_argument("--no-closed-loop", action="store_true")
    args = parser.parse_args(argv)
    server, _state = create_server(args.config, host=args.host, port=args.port,
                                   ticks=args.ticks, closed_loop=not args.no_closed_loop)
    host, port = server.server_address[:2]
    print(f"FLUIDFLY dashboard: http://{host}:{port}/  (Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
