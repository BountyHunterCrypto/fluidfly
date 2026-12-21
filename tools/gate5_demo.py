#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Gate 5 proof: ports conformance + all four front-ends + fifth adapter.

Runs headless, TUI, web dashboard, creature sim, and notebook adapters from the
same config with no rebuild; verifies port conformance; exits non-zero on error.
"""
from __future__ import annotations

import io
import json
import sys
import tempfile
import threading
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from adapters.game import CreatureSim  # noqa: E402
from adapters.headless import run_headless  # noqa: E402
from adapters.notebook import MarkdownRenderer, run_notebook  # noqa: E402
from adapters.tui import render_screen, run_tui  # noqa: E402
from adapters.web import create_server  # noqa: E402
from core.config import load_config  # noqa: E402
from core.record import InputTape  # noqa: E402
from core.sim import Engine  # noqa: E402
from ports import (  # noqa: E402
    CanvasRenderer, FixedClock, MemoryContentPack, MemoryStorage, NullInput,
    NullRenderer, ScriptedInput, StaticContentPack, SteppingClock, TapeInput,
    TextRenderer, check_clock, check_content_pack, check_input, check_renderer,
    check_storage, sample_frame,
)
from ports.input import InputEvent  # noqa: E402

PARAMS = ROOT / "params" / "fluidfly-1.0.json"


def main() -> int:
    # Port conformance
    for renderer in (NullRenderer(), TextRenderer(stream=io.StringIO()), CanvasRenderer(), MarkdownRenderer()):
        check_renderer(renderer)
    check_input(NullInput(), [])
    check_input(ScriptedInput([InputEvent(1, "set_tau", {"tau": 0.7})]), [InputEvent(1, "set_tau", {"tau": 0.7})])
    tape = InputTape(); tape.append(1, "set_tau", {"tau": 0.7})
    check_input(TapeInput(tape), [InputEvent(1, "set_tau", {"tau": 0.7})])
    check_clock(FixedClock(1.0), 1.0)
    check_clock(SteppingClock(0.0, 0.5), 0.0)
    check_content_pack(StaticContentPack([("a", b"x")]))
    memory_pack = MemoryContentPack(); memory_pack.put("a", b"x")
    check_content_pack(memory_pack)
    check_storage(MemoryStorage())

    # Headless
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "gate5.jsonl"
        if run_headless(PARAMS, ticks=10, out=out, quiet=True) != 0:
            print("headless failed", file=sys.stderr); return 1
        headless_bytes = out.stat().st_size

    # TUI
    buf = io.StringIO()
    if run_tui(PARAMS, ticks=10, every=5, stream=buf) != 0:
        print("tui failed", file=sys.stderr); return 1
    tui_text = buf.getvalue()

    # Web dashboard
    server, state = create_server(PARAMS, port=0, ticks=6, closed_loop=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        host, port = server.server_address[:2]
        base = f"http://{host}:{port}"
        html = urllib.request.urlopen(base + "/", timeout=5).read().decode("utf-8")
        payload = json.loads(urllib.request.urlopen(base + "/api/state", timeout=5).read())
    finally:
        server.shutdown(); server.server_close(); thread.join(timeout=5)

    # Creature sim
    sim = CreatureSim(PARAMS, seed=42, terrain_size=10, initial_population=6, carrying_capacity=12)
    game_metrics = sim.run(60)

    # Notebook
    notebook_md = run_notebook(PARAMS, ticks=3)

    print("FLUIDFLY Gate 5 demo")
    print(f"  ports:             renderer/input/clock/content/storage conformance OK")
    print(f"  headless:          event log {headless_bytes} bytes")
    print(f"  tui:               {tui_text.count('FLUIDFLY tick')} screen(s), {len(tui_text)} chars")
    print(f"  web:               html {len(html)} chars, tick {payload['last_tick']}, "
          f"Re={payload['re']:.3f}, nu={payload['nu']:.3e}, events={len(payload['events'])}")
    print(f"  creature sim:      population={game_metrics['population']}, births={game_metrics['births']}, "
          f"deaths={game_metrics['deaths']}, explored={game_metrics['explored_fraction']:.3f}, "
          f"trades={game_metrics['market_trades']}")
    print(f"  notebook:          markdown {len(notebook_md)} chars")
    ok = (headless_bytes > 0 and "FLUIDFLY tick" in tui_text and payload["last_tick"] == 6
          and "Replay scrubber" in html and game_metrics["population"] > 0
          and "### FLUIDFLY tick 3" in notebook_md)
    if not ok:
        print("GATE 5 FAILED", file=sys.stderr)
        return 1
    print("GATE 5 OK: all adapters launched from config; ports conform")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
