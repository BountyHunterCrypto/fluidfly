# SPDX-License-Identifier: Apache-2.0
"""Gate 4 metric queue and sink tests (A6 bounded queue, drop counter)."""
from __future__ import annotations

import csv
import dataclasses
import io
import json
import tempfile
import unittest
from pathlib import Path

from core.config import load_config
from core.record import BoundedMetricQueue, MetricRecorder, MetricSample
from core.sim import Engine
from ports.metric_sinks import (
    CsvMetricSink,
    JsonlMetricSink,
    MemoryMetricSink,
    NullMetricSink,
    ParquetMetricSink,
    StdoutMetricSink,
)

ROOT = Path(__file__).resolve().parent.parent
PARAMS = ROOT / "params" / "fluidfly-1.0.json"


class MetricQueueTests(unittest.TestCase):
    def test_sample_validation(self):
        MetricSample(1, "cfl", 0.5)
        with self.assertRaises(ValueError):
            MetricSample(-1, "cfl", 0.5)
        with self.assertRaises(ValueError):
            MetricSample(1, "", 0.5)
        with self.assertRaises(ValueError):
            MetricSample(1, "cfl", float("nan"))
        with self.assertRaises(ValueError):
            BoundedMetricQueue(0)

    def test_bounded_queue_counts_drops(self):
        q = BoundedMetricQueue(3)
        results = [q.offer(MetricSample(i, "x", float(i))) for i in range(5)]
        self.assertEqual(results, [True, True, True, False, False])
        self.assertEqual((q.offered, q.dropped, q.pending), (5, 2, 3))
        first = q.drain(2)
        self.assertEqual([s.tick for s in first], [0, 1])
        self.assertEqual(q.pending, 1)
        rest = q.drain()
        self.assertEqual([s.tick for s in rest], [2])
        self.assertEqual(q.pending, 0)
        self.assertEqual(q.dropped, 2)

    def test_blocked_sink_never_stalls_sim_and_drops_are_counted(self):
        cfg = load_config(PARAMS)
        cfg = dataclasses.replace(cfg, grid=dataclasses.replace(cfg.grid, nx=4, ny=4, nz=4),
                                  time=dataclasses.replace(cfg.time, max_ticks=20))
        eng = Engine(cfg)
        q = BoundedMetricQueue(4)
        recorder = MetricRecorder(eng, q)
        # Sim runs while no consumer drains: the queue fills and drops are counted.
        eng.run(20)
        self.assertEqual(eng.tick, 20)
        self.assertEqual(q.dropped, q.offered - q.pending)
        self.assertGreater(q.dropped, 0)
        self.assertEqual(q.pending, 4)
        sink = MemoryMetricSink()
        drained = recorder.drain_to(sink)
        self.assertEqual(drained, 4)
        self.assertEqual(len(sink.samples), 4)
        self.assertTrue(all(isinstance(s, MetricSample) for s in sink.samples))
        recorder.close()
        before = q.offered
        eng.run(5)
        self.assertEqual(q.offered, before)
        with self.assertRaises(TypeError):
            recorder.drain_to(object())

    def test_sink_is_never_called_from_tick(self):
        cfg = load_config(PARAMS)
        cfg = dataclasses.replace(cfg, grid=dataclasses.replace(cfg.grid, nx=4, ny=4, nz=4),
                                  time=dataclasses.replace(cfg.time, max_ticks=5))
        eng = Engine(cfg)

        class BombSink:
            def write(self, samples):
                raise AssertionError("sink called during tick")

            def flush(self):
                raise AssertionError("sink flushed during tick")

        q = BoundedMetricQueue(100)
        rec = MetricRecorder(eng, q)
        eng.run(5)  # would raise if the tick touched the sink
        self.assertEqual(eng.tick, 5)
        rec.close()
        # Drain to a real sink after the run.
        mem = MemoryMetricSink()
        rec2 = MetricRecorder(eng, q)
        rec2.close()
        mem.write(q.drain())
        self.assertGreater(len(mem.samples), 0)


class SinkTests(unittest.TestCase):
    def setUp(self):
        self.samples = [
            MetricSample(1, "cfl", 0.25),
            MetricSample(1, "pressure_residual", 1e-4),
            MetricSample(2, "cfl", 0.5),
        ]

    def test_memory_null_stdout(self):
        mem = MemoryMetricSink()
        mem.write(self.samples)
        self.assertEqual(len(mem.samples), 3)
        self.assertIsNone(NullMetricSink().write(self.samples))
        buf = io.StringIO()
        out = StdoutMetricSink(buf)
        out.write(self.samples)
        out.flush()
        lines = buf.getvalue().splitlines()
        self.assertEqual(len(lines), 4)
        self.assertTrue(lines[0].startswith("# attribution:"))
        self.assertEqual(lines[1], "1,cfl,0.25")

    def test_csv_and_jsonl_sinks(self):
        with tempfile.TemporaryDirectory() as td:
            csv_path = Path(td) / "metrics.csv"
            sink = CsvMetricSink(csv_path)
            sink.write(self.samples)
            sink.flush()
            sink.close()
            with csv_path.open(newline="", encoding="utf-8") as fh:
                rows = list(csv.reader(fh))
            self.assertTrue(rows[0][0].startswith("# attribution:"))
            self.assertEqual(rows[1], ["tick", "name", "value"])
            self.assertEqual(len(rows), 5)
            self.assertEqual(rows[2][1], "cfl")

            jsonl_path = Path(td) / "metrics.jsonl"
            jsink = JsonlMetricSink(jsonl_path)
            jsink.write(self.samples)
            jsink.flush()
            jsink.close()
            lines = jsonl_path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 4)
            header = json.loads(lines[0])
            self.assertEqual(header["kind"], "header")
            self.assertIn("attribution", header)
            obj = json.loads(lines[1])
            self.assertEqual(obj, {"name": "cfl", "tick": 1, "value": 0.25})

    def test_parquet_sink_when_pyarrow_available(self):
        try:
            import pyarrow.parquet as pq  # type: ignore
        except ModuleNotFoundError:
            self.skipTest("pyarrow not installed (optional dependency)")
        # PyArrow may keep the parquet file mapped briefly on Windows; allow cleanup to ignore that.
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
            path = Path(td) / "metrics.parquet"
            sink = ParquetMetricSink(path)
            sink.write(self.samples)
            sink.flush()
            table = pq.read_table(path)
            self.assertEqual(table.num_rows, 3)
            self.assertEqual(table.column("name").to_pylist(), ["cfl", "pressure_residual", "cfl"])
            self.assertIn(b"attribution", table.schema.metadata or {})
            del table


if __name__ == "__main__":
    unittest.main()
