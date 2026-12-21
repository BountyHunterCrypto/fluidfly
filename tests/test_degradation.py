# SPDX-License-Identifier: Apache-2.0
"""P9: viscosity degradation raises latency while function persists."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.bench_degradation import latency_ticks  # noqa: E402


class DegradationLatencyTests(unittest.TestCase):
    def test_latency_rises_with_viscosity(self):
        latencies = [latency_ticks(tau) for tau in (0.51, 0.55, 0.62, 0.8)]
        self.assertTrue(all(t is not None for t in latencies))
        for a, b in zip(latencies, latencies[1:]):
            self.assertLessEqual(a, b)

    def test_extreme_viscosity_stays_alive_and_conserves_mass(self):
        from tools.bench_degradation import vortex_field
        field = vortex_field(8, 2.0)
        mass0 = field.mass
        for _ in range(20):
            field.step(pressure_sweeps=0)
        self.assertAlmostEqual(field.mass, mass0, delta=1e-9)
        self.assertTrue(field.kinetic_energy >= 0.0)


if __name__ == "__main__":
    unittest.main()
