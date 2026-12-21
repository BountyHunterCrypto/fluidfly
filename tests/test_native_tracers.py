# SPDX-License-Identifier: Apache-2.0
"""Optional native tracer kernel: bit-identical to pure Python, Q4 speed."""
from __future__ import annotations

import sys
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.agents import TracerSystem  # noqa: E402
from core.field import LBMField  # noqa: E402
from core.math import RngStreams  # noqa: E402


def _ensure_library():
    from plugins.native_tracers import library_path, native_available
    if native_available():
        return True
    try:
        from scripts.build_fast_tracers import build
        build()
        return native_available()
    except (Exception, SystemExit):
        # build() raises SystemExit when no compiler is available; skip cleanly.
        return False


class NativeSkipTests(unittest.TestCase):
    def test_missing_library_and_missing_compiler_skips_cleanly(self):
        # build() raises SystemExit when no compiler is available; this must
        # become a clean skip, not an error in the 3x3 CI matrix.
        with mock.patch("plugins.native_tracers.native_available", return_value=False), \
                mock.patch("scripts.build_fast_tracers.build", side_effect=SystemExit("no compiler")):
            self.assertFalse(_ensure_library())


class NativeTracerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.available = _ensure_library()
        if not cls.available:
            raise unittest.SkipTest("no native tracer library and no C compiler/ziglang available")

    def test_bit_identical_to_reference(self):
        from plugins.native_tracers import NativeTracerSystem
        field = LBMField(6, 6, 6, 1.0, 0.05, 0.62)
        field.initialize_equilibrium(1.0, 0.05, 0.0, 0.0)
        n, bounds = 50, (1000.0, 1000.0, 1000.0)
        streams_a = RngStreams(42)
        ref = TracerSystem(n, bounds, streams_a.get("agents"))
        rra = streams_a.get("agents")
        streams_b = RngStreams(42)
        nat = NativeTracerSystem(n, bounds, streams_b.get("agents"))
        rrb = streams_b.get("agents")
        for _ in range(10):
            ref.step(field, 0.05, 0.01, rra)
            nat.step(field, 0.05, 0.01, rrb)
        self.assertEqual(ref.state_dict(), nat.state_dict())
        self.assertEqual(rra.state, rrb.state)
        self.assertEqual(rra.inc, rrb.inc)
        # Diagnostics and restore mirror the reference contract.
        self.assertEqual(ref.centroid_m(), nat.centroid_m())
        self.assertAlmostEqual(ref.spread_m(), nat.spread_m(), places=12)
        saved = nat.state_dict()
        nat.restore([[0.0, 0.0, 0.0]] * n)
        self.assertEqual(nat.state_dict(), [[0.0, 0.0, 0.0]] * n)
        nat.restore(saved)
        self.assertEqual(nat.state_dict(), saved)
        with self.assertRaises(ValueError):
            nat.restore(saved[:-1])
        with self.assertRaises(ValueError):
            nat.restore([[0.0, 0.0]] * n)

    def test_native_step_validates_inputs(self):
        from plugins.native_tracers import NativeTracerSystem
        field = LBMField(6, 6, 6, 1.0, 0.05, 0.62)
        field.initialize_equilibrium(1.0, 0.05, 0.0, 0.0)
        nat = NativeTracerSystem(4, (6.0, 6.0, 6.0), RngStreams(42).get("agents"))
        rng = RngStreams(43).get("bench")
        with self.assertRaises(ValueError):
            nat.step(field, 0.0, 0.01, rng)
        with self.assertRaises(ValueError):
            nat.step(field, float("nan"), 0.01, rng)
        with self.assertRaises(ValueError):
            nat.step(field, 0.05, -0.01, rng)
        with self.assertRaises(ValueError):
            nat.step(field, 0.05, float("inf"), rng)
        with self.assertRaises(TypeError):
            nat.step(field, 0.05, 0.01, object())  # type: ignore[arg-type]
        with self.assertRaises(TypeError):
            nat.step(object(), 0.05, 0.01, rng)  # type: ignore[arg-type]

    def test_native_throughput_above_python(self):
        from plugins.native_tracers import NativeTracerSystem
        field = LBMField(6, 6, 6, 1.0, 0.05, 0.62)
        field.initialize_equilibrium(1.0, 0.05, 0.0, 0.0)
        count, ticks = 2000, 100
        nat = NativeTracerSystem(count, (6.0, 6.0, 6.0), RngStreams(42).get("agents"))
        rng = RngStreams(43).get("bench")
        t0 = time.perf_counter()
        for _ in range(ticks):
            nat.step(field, 0.05, 0.01, rng)
        elapsed = time.perf_counter() - t0
        rate = count * ticks / elapsed
        self.assertGreater(rate, 1_000_000.0)


if __name__ == "__main__":
    unittest.main()
