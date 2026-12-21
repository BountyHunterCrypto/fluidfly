# SPDX-License-Identifier: Apache-2.0
"""Typed metric samples, bounded non-blocking queue, and event-bus recorder.

The simulation tick never calls a sink. A listener offers samples into a
bounded queue; if the consumer is blocked and the queue is full, the sample is
dropped and ``dropped`` is incremented (never silently swallowed). The consumer
drains to any sink implementation outside core.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Protocol, Sequence, runtime_checkable

from .event_log import Event

__all__ = ["MetricSample", "BoundedMetricQueue", "MetricSink", "MetricRecorder"]


@dataclass(frozen=True)
class MetricSample:
    """One typed scalar sample at a simulation tick."""

    tick: int
    name: str
    value: float

    def __post_init__(self) -> None:
        if not isinstance(self.tick, int) or isinstance(self.tick, bool) or self.tick < 0:
            raise ValueError("tick must be a non-negative integer")
        if not isinstance(self.name, str) or not self.name:
            raise ValueError("name must be a non-empty string")
        if not isinstance(self.value, (int, float)) or isinstance(self.value, bool) or not math.isfinite(float(self.value)):
            raise ValueError("value must be a finite number")


@runtime_checkable
class MetricSink(Protocol):
    """Consumer-side sink protocol (implementations live outside core)."""

    def write(self, samples: Sequence[MetricSample]) -> None:
        """Consume one batch of samples."""
        ...

    def flush(self) -> None:
        """Flush any buffered samples to the underlying store."""
        ...


class BoundedMetricQueue:
    """Fixed-capacity non-blocking sample queue with explicit drop counter."""

    def __init__(self, capacity: int):
        if not isinstance(capacity, int) or isinstance(capacity, bool) or capacity < 1:
            raise ValueError("capacity must be an integer >= 1")
        self.capacity = capacity
        self._samples: List[MetricSample] = []
        self.dropped = 0
        self.offered = 0

    @property
    def pending(self) -> int:
        """Number of samples currently queued."""
        return len(self._samples)

    def offer(self, sample: MetricSample) -> bool:
        """Append if there is room; otherwise increment ``dropped`` and return False."""
        if not isinstance(sample, MetricSample):
            raise TypeError("sample must be a MetricSample")
        self.offered += 1
        if len(self._samples) >= self.capacity:
            self.dropped += 1
            return False
        self._samples.append(sample)
        return True

    def drain(self, max_samples: Optional[int] = None) -> List[MetricSample]:
        """Remove and return queued samples (all, or up to ``max_samples``)."""
        if max_samples is None or max_samples >= len(self._samples):
            samples = self._samples
            self._samples = []
            return samples
        if max_samples < 0:
            raise ValueError("max_samples must be >= 0")
        samples = self._samples[:max_samples]
        self._samples = self._samples[max_samples:]
        return samples


class MetricRecorder:
    """Event-bus listener that converts events into metric samples."""

    def __init__(self, engine, queue: BoundedMetricQueue):
        if not isinstance(queue, BoundedMetricQueue):
            raise TypeError("queue must be a BoundedMetricQueue")
        self.engine = engine
        self.queue = queue
        self._listener = self._on_event
        engine.bus.subscribe(self._listener)
        self._closed = False

    def _on_event(self, event: Event) -> None:
        tick = event.tick
        kind = event.kind
        d = event.data
        if kind == "field_tick":
            for name in ("pressure_residual", "max_speed_m_s", "cfl", "mass_drift",
                         "q_max_s2", "cores"):
                if name in d:
                    self.queue.offer(MetricSample(tick, name, float(d[name])))
        elif kind == "closed_loop":
            for key in ("spikes", "novelty", "value"):
                if key in d:
                    self.queue.offer(MetricSample(tick, key, float(d[key])))
            for i, a in enumerate(d.get("actuator", [])):
                self.queue.offer(MetricSample(tick, f"actuator_{i}", float(a)))
        elif kind == "delivery":
            if "reward" in d:
                self.queue.offer(MetricSample(tick, "reward", float(d["reward"])))
        elif kind == "force_clamped":
            if "clamped_components" in d:
                self.queue.offer(MetricSample(tick, "force_clamped_components", float(d["clamped_components"])))

    def drain_to(self, sink: MetricSink, max_samples: Optional[int] = None) -> int:
        """Drain queued samples into ``sink`` (called by the consumer, never by a tick)."""
        if not hasattr(sink, "write"):
            raise TypeError("sink must provide write(samples)")
        samples = self.queue.drain(max_samples)
        if samples:
            sink.write(samples)
        return len(samples)

    def close(self) -> None:
        """Unsubscribe the recorder from the engine bus (idempotent)."""
        if not self._closed:
            self.engine.bus.unsubscribe(self._listener)
            self._closed = True
