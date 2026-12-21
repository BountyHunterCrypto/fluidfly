# SPDX-License-Identifier: Apache-2.0
"""Metric sink implementations (Gate 4): null, memory, stdout, CSV, JSONL, Parquet.

Core only defines the sample type and bounded queue; sinks live behind the port
boundary so core stays free of terminal/file/third-party concerns. A blocked
sink only delays its consumer; the simulation tick never calls it.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import Any, List, Optional, Sequence, TextIO

from core.record import ATTRIBUTION_TEXT
from core.record.metrics import MetricSample

__all__ = [
    "NullMetricSink",
    "MemoryMetricSink",
    "StdoutMetricSink",
    "CsvMetricSink",
    "JsonlMetricSink",
    "ParquetMetricSink",
]


class NullMetricSink:
    """Discards every sample."""

    def write(self, samples: Sequence[MetricSample]) -> None:
        return None

    def flush(self) -> None:
        return None


class MemoryMetricSink:
    """Keeps samples in memory (useful for tests and notebooks)."""

    def __init__(self) -> None:
        self.samples: List[MetricSample] = []

    def write(self, samples: Sequence[MetricSample]) -> None:
        self.samples.extend(samples)

    def flush(self) -> None:
        return None


class StdoutMetricSink:
    """Writes one ``tick,name,value`` line per sample to a text stream."""

    def __init__(self, stream: Optional[TextIO] = None) -> None:
        self.stream = stream if stream is not None else sys.stdout
        self.written = 0
        self.stream.write(f"# attribution: {ATTRIBUTION_TEXT}\n")

    def write(self, samples: Sequence[MetricSample]) -> None:
        for s in samples:
            self.stream.write(f"{s.tick},{s.name},{s.value:.12g}\n")
            self.written += 1

    def flush(self) -> None:
        self.stream.flush()


class CsvMetricSink:
    """Writes samples to a CSV file with a stable ``tick,name,value`` header."""

    def __init__(self, path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._fh = self.path.open("w", newline="", encoding="utf-8")
        self._fh.write(f"# attribution: {ATTRIBUTION_TEXT}\n")
        self._writer = csv.writer(self._fh, lineterminator="\n")
        self._writer.writerow(["tick", "name", "value"])
        self.written = 0

    def write(self, samples: Sequence[MetricSample]) -> None:
        for s in samples:
            self._writer.writerow([s.tick, s.name, repr(float(s.value))])
            self.written += 1

    def flush(self) -> None:
        self._fh.flush()

    def close(self) -> None:
        self._fh.close()


class JsonlMetricSink:
    """Writes canonical JSONL samples."""

    def __init__(self, path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._fh = self.path.open("w", encoding="utf-8", newline="\n")
        self.written = 0
        header = {"attribution": ATTRIBUTION_TEXT, "kind": "header"}
        self._fh.write(json.dumps(header, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n")

    def write(self, samples: Sequence[MetricSample]) -> None:
        for s in samples:
            obj = {"name": s.name, "tick": s.tick, "value": float(s.value)}
            self._fh.write(json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n")
            self.written += 1

    def flush(self) -> None:
        self._fh.flush()

    def close(self) -> None:
        self._fh.close()


class ParquetMetricSink:
    """Buffers samples and writes a Parquet table via optional ``pyarrow``."""

    def __init__(self, path) -> None:
        self.path = Path(path)
        self.rows: List[dict] = []
        self.written = 0

    def write(self, samples: Sequence[MetricSample]) -> None:
        for s in samples:
            self.rows.append({"tick": int(s.tick), "name": s.name, "value": float(s.value)})
            self.written += 1

    def flush(self) -> None:
        try:
            import pyarrow as pa  # type: ignore
            import pyarrow.parquet as pq  # type: ignore
        except ModuleNotFoundError as exc:
            raise RuntimeError("ParquetMetricSink requires optional dependency pyarrow") from exc
        self.path.parent.mkdir(parents=True, exist_ok=True)
        schema = pa.schema([("tick", pa.int64()), ("name", pa.string()), ("value", pa.float64())])
        schema = schema.with_metadata({b"attribution": ATTRIBUTION_TEXT.encode("utf-8")})
        table = pa.Table.from_pylist(self.rows, schema=schema)
        pq.write_table(table, str(self.path))
