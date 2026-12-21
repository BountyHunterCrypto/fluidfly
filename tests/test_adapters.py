# SPDX-License-Identifier: Apache-2.0
"""Gate 5 adapter tests: headless, TUI, web dashboard, notebook, launcher."""
from __future__ import annotations

import io
import json
import sys
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from adapters.headless import run_headless  # noqa: E402
from adapters.notebook import run_notebook  # noqa: E402
from adapters.tui import render_screen, run_tui  # noqa: E402
from adapters.web import create_server  # noqa: E402
from core.config import load_config  # noqa: E402
from core.sim import Engine  # noqa: E402

PARAMS = ROOT / "params" / "fluidfly-1.0.json"


class HeadlessAdapterTests(unittest.TestCase):
    def test_headless_runs_writes_log_and_exit_codes(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "run.jsonl"
            rc = run_headless(PARAMS, ticks=5, out=out, quiet=True)
            self.assertEqual(rc, 0)
            self.assertTrue(out.exists())
            self.assertGreater(out.stat().st_size, 0)
        self.assertEqual(run_headless(ROOT / "params" / "missing.json", ticks=1, quiet=True), 2)

    def test_headless_closed_loop(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "loop.jsonl"
            rc = run_headless(PARAMS, ticks=10, out=out, closed_loop=True, quiet=True)
            self.assertEqual(rc, 0)
            text = out.read_text(encoding="utf-8")
            self.assertIn("closed_loop_init", text)
            self.assertIn("closed_loop", text)


class TuiAdapterTests(unittest.TestCase):
    def test_render_screen_has_heatmap_metrics_and_log(self):
        cfg = load_config(PARAMS)
        engine = Engine(cfg)
        engine.run(3)
        screen = render_screen(engine, width=16, height=4)
        self.assertIn("FLUIDFLY tick 3", screen)
        self.assertIn("metrics:", screen)
        self.assertIn("log:", screen)

    def test_run_tui_to_stream_non_animated(self):
        buf = io.StringIO()
        rc = run_tui(PARAMS, ticks=10, every=5, animate=False, stream=buf)
        self.assertEqual(rc, 0)
        output = buf.getvalue()
        self.assertGreaterEqual(output.count("FLUIDFLY tick"), 2)


class WebAdapterTests(unittest.TestCase):
    def test_dashboard_endpoints_and_replay(self):
        server, state = create_server(PARAMS, port=0, ticks=8, closed_loop=True)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            host, port = server.server_address[:2]
            base = f"http://{host}:{port}"
            html = urllib.request.urlopen(base + "/", timeout=5).read().decode("utf-8")
            for needle in ("Re", "nu", "rendezvous", "latency", "reward", "Replay scrubber", "field"):
                self.assertIn(needle, html)
            state_json = json.loads(urllib.request.urlopen(base + "/api/state", timeout=5).read())
            for key in ("re", "nu", "rendezvous_rate_per_tick", "latency_histogram",
                        "reward_signal", "events", "field", "last_tick"):
                self.assertIn(key, state_json)
            self.assertEqual(state_json["last_tick"], 8)
            self.assertGreaterEqual(len(state_json["events"]), 1)
            frame = json.loads(urllib.request.urlopen(base + "/api/frame?tick=4", timeout=5).read())
            self.assertEqual(frame["tick"], 4)
            self.assertIn("density", frame)
            req = urllib.request.Request(
                base + "/api/step", data=json.dumps({"ticks": 2}).encode("utf-8"),
                headers={"Content-Type": "application/json"}, method="POST",
            )
            stepped = json.loads(urllib.request.urlopen(req, timeout=5).read())
            self.assertTrue(stepped["ok"])
            self.assertEqual(stepped["state"]["last_tick"], 10)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)


class NotebookAdapterTests(unittest.TestCase):
    def test_notebook_renders_markdown(self):
        md = run_notebook(PARAMS, ticks=3)
        self.assertIn("### FLUIDFLY tick 3", md)
        self.assertIn("| metric | value |", md)
        self.assertIn("cfl", md)


if __name__ == "__main__":
    unittest.main()
