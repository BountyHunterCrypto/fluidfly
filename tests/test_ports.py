# SPDX-License-Identifier: Apache-2.0
"""Gate 5 port tests: conformance kit and every in-repo port implementation."""
from __future__ import annotations

import io
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from adapters.notebook import MarkdownRenderer  # noqa: E402
from core.record import InputTape, MetricSample  # noqa: E402
from ports import (  # noqa: E402
    CanvasRenderer,
    CsvMetricSink,
    FileStorage,
    FixedClock,
    JsonlMetricSink,
    MemoryContentPack,
    MemoryMetricSink,
    MemoryStorage,
    NullInput,
    NullMetricSink,
    NullRenderer,
    ScriptedInput,
    StaticContentPack,
    StdoutMetricSink,
    SteppingClock,
    TapeInput,
    TextRenderer,
    check_clock,
    check_content_pack,
    check_input,
    check_metric_sink,
    check_renderer,
    check_storage,
    sample_frame,
)
from ports.input import InputEvent  # noqa: E402


class RendererPortTests(unittest.TestCase):
    def test_null_text_canvas_and_markdown_renderers_conform(self):
        null = NullRenderer()
        check_renderer(null)
        self.assertEqual(null.frames_rendered(), 2)
        text = TextRenderer(width=12, height=4, stream=io.StringIO())
        check_renderer(text)
        self.assertIn("FLUIDFLY tick 2", text.last_output)
        self.assertIn("metrics:", text.last_output)
        canvas = CanvasRenderer()
        check_renderer(canvas)
        self.assertEqual(canvas.last_frame().tick, 2)
        md = MarkdownRenderer(width=8, height=3)
        check_renderer(md)
        self.assertIn("### FLUIDFLY tick 2", md.last_output)


class InputPortTests(unittest.TestCase):
    def test_null_scripted_and_tape_inputs_conform(self):
        check_input(NullInput(), [])
        events = [InputEvent(1, "set_tau", {"tau": 0.7}), InputEvent(5, "inject_force", {"fx": 0.0})]
        scripted = ScriptedInput(events)
        check_input(scripted, events)
        self.assertEqual(scripted.remaining, 0)

        tape = InputTape()
        tape.append(1, "set_tau", {"tau": 0.7})
        tape.append(5, "inject_force", {"fx": 0.0})
        tape_input = TapeInput(tape)
        check_input(tape_input, events)
        self.assertEqual(tape_input.remaining, 0)


class ClockContentStoragePortTests(unittest.TestCase):
    def test_clocks_conform(self):
        check_clock(FixedClock(1.5), 1.5)
        stepping = SteppingClock(start_s=0.0, step_s=0.25)
        check_clock(stepping, 0.0)
        stepping.advance()
        check_clock(stepping, 0.25)

    def test_content_packs_conform(self):
        static = StaticContentPack([("b", b"beta"), ("a", b"alpha")])
        check_content_pack(static)
        self.assertEqual(static.keys(), ("a", "b"))
        memory = MemoryContentPack()
        memory.put("k", b"v")
        check_content_pack(memory)

    def test_storages_conform(self):
        memory = MemoryStorage()
        check_storage(memory)
        self.assertEqual(memory.get("nested/hello.bin"), b"fluidfly")
        with tempfile.TemporaryDirectory() as td:
            file_store = FileStorage(Path(td) / "store")
            check_storage(file_store)
            self.assertEqual(file_store.get("nested/hello.bin"), b"fluidfly")
            self.assertIsNone(file_store.get("missing"))


class MetricSinkPortTests(unittest.TestCase):
    def test_metric_sinks_conform(self):
        samples = [MetricSample(1, "cfl", 0.1), MetricSample(2, "mass", 1.0)]
        for sink in (NullMetricSink(), MemoryMetricSink()):
            check_metric_sink(sink)
        stdout = StdoutMetricSink(io.StringIO())
        check_metric_sink(stdout)
        self.assertGreaterEqual(stdout.written, 2)
        with tempfile.TemporaryDirectory() as td:
            csv_sink = CsvMetricSink(Path(td) / "m.csv")
            check_metric_sink(csv_sink)
            csv_sink.close()
            jsonl_sink = JsonlMetricSink(Path(td) / "m.jsonl")
            check_metric_sink(jsonl_sink)
            jsonl_sink.close()
            self.assertIn("tick,name,value", (Path(td) / "m.csv").read_text(encoding="utf-8"))
            self.assertIn('"name":"cfl"', (Path(td) / "m.jsonl").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
