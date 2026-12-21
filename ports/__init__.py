# SPDX-License-Identifier: Apache-2.0
"""FLUIDFLY ports: renderer, input, clock, content pack, storage, metric sinks.

Ports depend on core; core never imports ports. Adapters depend on ports and
core public types. Gate 5 ships two in-repo implementations for every port and
a conformance kit in ``ports.conformance``.
"""
from .clock import Clock, FixedClock, SteppingClock
from .conformance import (
    check_clock,
    check_content_pack,
    check_input,
    check_metric_sink,
    check_renderer,
    check_storage,
    sample_frame,
)
from .content_pack import ContentPack, MemoryContentPack, StaticContentPack
from .input import InputEvent, InputSource, NullInput, ScriptedInput, TapeInput
from .metric_sinks import (
    CsvMetricSink,
    JsonlMetricSink,
    MemoryMetricSink,
    NullMetricSink,
    ParquetMetricSink,
    StdoutMetricSink,
)
from .renderer import CanvasRenderer, Frame, NullRenderer, Renderer, TextRenderer
from .storage import FileStorage, MemoryStorage, Storage, StorageError

__all__ = [
    "Clock", "FixedClock", "SteppingClock",
    "ContentPack", "MemoryContentPack", "StaticContentPack",
    "InputEvent", "InputSource", "NullInput", "ScriptedInput", "TapeInput",
    "CsvMetricSink", "JsonlMetricSink", "MemoryMetricSink", "NullMetricSink",
    "ParquetMetricSink", "StdoutMetricSink",
    "CanvasRenderer", "Frame", "NullRenderer", "Renderer", "TextRenderer",
    "FileStorage", "MemoryStorage", "Storage", "StorageError",
    "check_clock", "check_content_pack", "check_input", "check_metric_sink",
    "check_renderer", "check_storage", "sample_frame",
]
