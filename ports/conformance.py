# SPDX-License-Identifier: Apache-2.0
"""Conformance kit for FLUIDFLY ports (Gate 5, A1/A2).

Third-party adapters and port implementations call these checks in their tests.
Every function returns ``None`` on success or raises ``AssertionError``.
"""
from __future__ import annotations

from typing import Optional, Sequence

from .clock import Clock
from .content_pack import ContentPack
from .input import InputEvent, InputSource
from .metric_sinks import MemoryMetricSink, NullMetricSink
from .renderer import Frame, Renderer
from .storage import Storage

__all__ = [
    "sample_frame", "check_renderer", "check_input", "check_clock",
    "check_content_pack", "check_storage", "check_metric_sink",
]


def sample_frame(tick: int = 1) -> Frame:
    """Build a small deterministic frame for conformance checks."""
    return Frame(
        tick=tick, time_s=0.05 * tick, grid_dims=(2, 2, 2),
        density=((1.0, 1.0), (1.0, 1.0)), speed=((0.0, 0.0), (0.0, 0.0)),
        metrics={"cfl": 0.0}, events=("sample",),
    )


def check_renderer(renderer: Renderer, frames: Optional[Sequence[Frame]] = None) -> None:
    """Verify a Renderer protocol implementation accepts frames and counts them."""
    if not isinstance(renderer, Renderer):
        raise AssertionError("renderer does not satisfy the Renderer protocol")
    frames = list(frames) if frames is not None else [sample_frame(1), sample_frame(2)]
    before = renderer.frames_rendered()
    for frame in frames:
        renderer.render(frame)
    after = renderer.frames_rendered()
    if after != before + len(frames):
        raise AssertionError(f"renderer frame count {after} != {before + len(frames)}")
    if hasattr(renderer, "last_output") and getattr(renderer, "last_output"):
        if not isinstance(renderer.last_output, str):
            raise AssertionError("TextRenderer.last_output must be str")
    if hasattr(renderer, "last_frame") and frames:
        if renderer.last_frame() != frames[-1]:
            raise AssertionError("CanvasRenderer did not retain the last frame")


def check_input(source: InputSource, expected: Sequence[InputEvent]) -> None:
    """Verify an InputSource returns the expected events in order, then None."""
    if not isinstance(source, InputSource):
        raise AssertionError("source does not satisfy the InputSource protocol")
    for want in expected:
        got = source.poll()
        if got != want:
            raise AssertionError(f"input expected {want!r}, got {got!r}")
    if source.poll() is not None:
        raise AssertionError("input returned an extra event")


def check_clock(clock: Clock, expected_now_s: float) -> None:
    """Verify a Clock reports the expected injected time."""
    if not isinstance(clock, Clock):
        raise AssertionError("clock does not satisfy the Clock protocol")
    if abs(clock.now_s() - expected_now_s) > 1e-12:
        raise AssertionError(f"clock now {clock.now_s()} != {expected_now_s}")


def check_content_pack(pack: ContentPack) -> None:
    """Verify a ContentPack exposes keys and returns bytes or None for missing keys."""
    if not isinstance(pack, ContentPack):
        raise AssertionError("pack does not satisfy the ContentPack protocol")
    keys = pack.keys()
    if not keys:
        raise AssertionError("content pack has no keys")
    for key in keys:
        if pack.get(key) is None:
            raise AssertionError(f"content pack key {key!r} is missing")
    if pack.get("__missing__") is not None:
        raise AssertionError("content pack returned a value for a missing key")


def check_storage(store: Storage) -> None:
    """Verify a Storage round-trips bytes and rejects unsafe keys."""
    if not isinstance(store, Storage):
        raise AssertionError("store does not satisfy the Storage protocol")
    if store.get("nested/hello.bin") is not None:
        raise AssertionError("storage returned a value for a missing key")
    store.put("nested/hello.bin", b"fluidfly")
    if store.get("nested/hello.bin") != b"fluidfly":
        raise AssertionError("storage round-trip mismatch")
    for bad in ("../escape", "/absolute", "C:/escape"):
        try:
            store.put(bad, b"x")
        except Exception:
            continue
        raise AssertionError(f"storage accepted unsafe key {bad!r}")


def check_metric_sink(sink) -> None:
    """Metric sink protocol check for ports.metric_sinks implementations."""
    if not hasattr(sink, "write") or not hasattr(sink, "flush"):
        raise AssertionError("metric sink must provide write(samples) and flush()")
    from core.record.metrics import MetricSample
    samples = [MetricSample(1, "cfl", 0.1), MetricSample(2, "mass", 1.0)]
    sink.write(samples)
    sink.flush()
    if hasattr(sink, "written") and sink.written < len(samples):
        raise AssertionError("metric sink did not account for written samples")
