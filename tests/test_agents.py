# SPDX-License-Identifier: Apache-2.0
"""Gate 3 tracer tests: advection, diffusion, periodic wrap, determinism, streams."""
from __future__ import annotations

import math
import unittest

from core.agents import TracerSystem
from core.field import LBMField
from core.math import RngStreams, derive_stream


class TracerTests(unittest.TestCase):
    def test_advection_follows_uniform_flow(self):
        field = LBMField(4, 4, 4, 1.0, 0.05, 0.62)
        field.initialize_equilibrium(1.0, 0.05, 0.0, 0.0)  # u_phys = 0.05*1/0.05 = 1 m/s
        tracers = TracerSystem(4, (1000.0, 1000.0, 1000.0), derive_stream(42, "agents"))
        x0 = sum(t.x_m for t in tracers.tracers) / 4
        rng = derive_stream(42, "agents")
        for _ in range(10):
            tracers.step(field, 0.05, 0.0, rng)
        x1 = sum(t.x_m for t in tracers.tracers) / 4
        self.assertAlmostEqual(x1 - x0, 1.0 * 0.05 * 10, delta=1e-9)

    def test_diffusion_mean_squared_displacement(self):
        field = LBMField(4, 4, 4, 1.0, 0.05, 0.62)  # rest field: pure diffusion
        n = 400
        tracers = TracerSystem(n, (1000.0, 1000.0, 1000.0), derive_stream(5, "agents"))
        start = [(t.x_m, t.y_m, t.z_m) for t in tracers.tracers]
        rng = derive_stream(5, "agents")
        steps, dt, d = 20, 0.05, 0.01
        for _ in range(steps):
            tracers.step(field, dt, d, rng)
        msd = 0.0
        for (x0, y0, z0), t in zip(start, tracers.tracers):
            msd += (t.x_m - x0) ** 2 + (t.y_m - y0) ** 2 + (t.z_m - z0) ** 2
        msd /= n
        expected = 6.0 * d * dt * steps  # 0.06 m^2
        self.assertAlmostEqual(msd, expected, delta=0.015)

    def test_periodic_wrap(self):
        field = LBMField(4, 4, 4, 1.0, 0.05, 0.62)
        field.initialize_equilibrium(1.0, 1.0, 0.0, 0.0)  # u_phys = 20 m/s -> 1 m/tick
        tracers = TracerSystem(1, (1.0, 1.0, 1.0), derive_stream(1, "agents"))
        tracers.tracers[0].x_m = 0.05
        tracers.tracers[0].y_m = 0.05
        tracers.tracers[0].z_m = 0.05
        tracers.step(field, 0.05, 0.0, derive_stream(1, "agents"))
        self.assertAlmostEqual(tracers.tracers[0].x_m, 0.05, delta=1e-9)
        self.assertAlmostEqual(tracers.tracers[0].y_m, 0.05, delta=1e-12)

    def test_deterministic_and_stream_partitioned(self):
        field = LBMField(4, 4, 4, 1.0, 0.05, 0.62)
        streams_a, streams_b = RngStreams(7), RngStreams(7)
        a = TracerSystem(20, (50.0, 50.0, 50.0), streams_a.get("agents"))
        b = TracerSystem(20, (50.0, 50.0, 50.0), streams_b.get("agents"))
        ra, rb = streams_a.get("agents"), streams_b.get("agents")
        for _ in range(30):
            a.step(field, 0.05, 0.01, ra)
            b.step(field, 0.05, 0.01, rb)
        self.assertEqual(a.state_dict(), b.state_dict())
        # The field stream was never touched by tracer draws.
        self.assertEqual(streams_a.get("field").next_u64(), RngStreams(7).get("field").next_u64())

    def test_state_roundtrip_and_validation(self):
        tracers = TracerSystem(5, (10.0, 10.0, 10.0), derive_stream(3, "agents"))
        snap = tracers.state_dict()
        field = LBMField(4, 4, 4, 1.0, 0.05, 0.62)
        rng = derive_stream(3, "agents")
        tracers.step(field, 0.05, 0.01, rng)
        self.assertNotEqual(snap, tracers.state_dict())
        tracers.restore(snap)
        self.assertEqual(snap, tracers.state_dict())
        with self.assertRaises(ValueError):
            TracerSystem(-1, (1.0, 1.0, 1.0), rng)
        with self.assertRaises(ValueError):
            TracerSystem(1, (0.0, 1.0, 1.0), rng)
        with self.assertRaises(ValueError):
            tracers.step(field, -0.05, 0.01, rng)


if __name__ == "__main__":
    unittest.main()
