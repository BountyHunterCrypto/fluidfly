# SPDX-License-Identifier: Apache-2.0
"""Gate 3 coupling, scalar, and closed-loop tests (GATES X1-X5, scalar)."""
from __future__ import annotations

import dataclasses
import math
import unittest
from pathlib import Path

from core.config import load_config
from core.coupling import ForceAssembler, LinearBridge, SaturatingBridge, make_bridge
from core.field import LBMField
from core.scalar import ScalarField
from core.sim import Engine

ROOT = Path(__file__).resolve().parent.parent
PARAMS = ROOT / "params" / "fluidfly-1.0.json"


def closed_cfg(n=4, brain_n=16, agents=4, bridge="linear", *, ticks=1200, scalar=False):
    base = load_config(PARAMS)
    cfg = dataclasses.replace(
        base,
        grid=dataclasses.replace(base.grid, nx=n, ny=n, nz=n),
        time=dataclasses.replace(base.time, max_ticks=ticks),
        agents=dataclasses.replace(base.agents, enabled=True, count=agents),
        brain=dataclasses.replace(base.brain, enabled=True, backend="surrogate",
                                  n_neurons=brain_n, kc_cells=16, kc_k=4),
        coupling=dataclasses.replace(base.coupling, enabled=True, bridge=bridge,
                                     force_scale=0.0001, max_force=0.00025),
    )
    if scalar:
        cfg = dataclasses.replace(
            cfg,
            scalar=dataclasses.replace(base.scalar, enabled=True, source_cell=0, sink_cell=1,
                                       deposit_every=1, deposit_amount=1.0,
                                       delivery_threshold=0.001, decay_per_tick=0.0),
        )
    return cfg


class BridgeTests(unittest.TestCase):
    def test_two_bridges_are_swappable_and_parameterized(self):
        linear = make_bridge("linear", sensory_gain=2.0, readout_gain=3.0, bias=0.5)
        sat = make_bridge("saturating", sensory_gain=2.0, readout_gain=3.0, bias=0.5)
        self.assertIsInstance(linear, LinearBridge)
        self.assertIsInstance(sat, SaturatingBridge)
        self.assertEqual(linear.sensors_to_features([1.0, -1.0]), [2.5, -1.5])
        self.assertEqual(linear.readout_to_force([1.0, -1.0, 2.0]), (3.0, -3.0, 6.0))
        self.assertEqual(sat.sensors_to_features([1.0, -1.0]), [1.5, -0.5])
        self.assertEqual(sat.readout_to_force([1.0, -1.0, 2.0]), (1.5, -1.5, 2.0))
        with self.assertRaises(ValueError):
            make_bridge("unknown")
        with self.assertRaises(ValueError):
            linear.readout_to_force([1.0, 2.0])
        with self.assertRaises(ValueError):
            linear.sensors_to_features([float("nan")])

    def test_engine_selects_bridge_from_config(self):
        for name in ("linear", "saturating"):
            eng = Engine(closed_cfg(ticks=10, bridge=name))
            self.assertIsNotNone(eng.bridge)
            self.assertEqual(eng.bridge.name, name)


class ForceAssemblerTests(unittest.TestCase):
    def test_zero_actuator_on_rest_field_is_zero_force(self):
        field = LBMField(4, 4, 4, 1.0, 0.05, 0.62)
        fa = ForceAssembler(0.6, 0.35, 0.25, 0.0001, 0.01)
        fx, fy, fz = fa.assemble(field, [0.0, 0.0, 0.0])
        self.assertEqual(fx, [0.0] * field.n)
        self.assertEqual(fy, [0.0] * field.n)
        self.assertEqual(fz, [0.0] * field.n)
        self.assertEqual(fa.last_clamped, 0)

    def test_actuator_scaling_and_clamping_are_counted(self):
        field = LBMField(4, 4, 4, 1.0, 0.05, 0.62)
        fa = ForceAssembler(0.6, 0.35, 0.25, 0.0001, 1.0)
        fx, fy, fz = fa.assemble(field, [10.0, -10.0, 0.0])
        self.assertAlmostEqual(fx[0], 0.6 * 0.0001 * 10.0, delta=1e-15)
        self.assertAlmostEqual(fy[0], -0.6 * 0.0001 * 10.0, delta=1e-15)
        self.assertEqual(fz[0], 0.0)
        self.assertEqual(fa.last_clamped, 0)
        clamped = ForceAssembler(0.6, 0.35, 0.25, 0.0001, 0.001)
        fx2, _fy2, _fz2 = clamped.assemble(field, [100.0, 0.0, 0.0])
        self.assertEqual(fx2[0], 0.001)
        self.assertEqual(clamped.last_clamped, field.n)
        with self.assertRaises(ValueError):
            fa.assemble(field, [float("nan"), 0.0, 0.0])

    def test_force_changes_flow_and_conserves_mass(self):
        field = LBMField(4, 4, 4, 1.0, 0.05, 0.62)
        mass0 = field.mass
        fa = ForceAssembler(0.6, 0.35, 0.25, 0.0001, 0.01)
        force = fa.assemble(field, [10.0, 0.0, 0.0])
        field.step(force=force, pressure_sweeps=0)
        self.assertAlmostEqual(field.mass, mass0, delta=1e-9)
        self.assertGreater(field.max_speed_lattice, 0.0)
        self.assertGreater(sum(field.ux) / field.n, 0.0)


class ScalarFieldTests(unittest.TestCase):
    def test_deposit_validation_and_mass(self):
        sc = ScalarField(4, 4, 4)
        sc.deposit(0, 2.0)
        sc.deposit(0, 1.0)
        self.assertEqual(sc.values[0], 3.0)
        self.assertEqual(sc.mass(), 3.0)
        with self.assertRaises(IndexError):
            sc.deposit(-1, 1.0)
        with self.assertRaises(IndexError):
            sc.deposit(sc.n, 1.0)
        with self.assertRaises(ValueError):
            sc.deposit(0, -1.0)
        with self.assertRaises(ValueError):
            sc.deposit(0, float("nan"))

    def test_advection_diffusion_and_conservation(self):
        field = LBMField(4, 4, 4, 1.0, 0.05, 0.62)
        field.initialize_equilibrium(1.0, 0.5, 0.0, 0.0)  # uniform +x flow
        sc = ScalarField(4, 4, 4)
        sc.deposit(0, 1.0)
        sc.step(field, 0.0)
        self.assertAlmostEqual(sc.mass(), 1.0, delta=1e-12)
        self.assertAlmostEqual(sc.values[0], 0.5, delta=1e-12)
        self.assertAlmostEqual(sc.values[1], 0.5, delta=1e-12)
        sc.step(field, 0.0)
        self.assertAlmostEqual(sc.mass(), 1.0, delta=1e-12)
        self.assertGreater(sc.values[1], sc.values[0])
        self.assertGreater(sc.values[2], 0.0)

        rest = LBMField(4, 4, 4, 1.0, 0.05, 0.62)
        diff = ScalarField(4, 4, 4)
        diff.deposit(0, 1.0)
        for _ in range(50):
            diff.step(rest, 0.01)
        self.assertAlmostEqual(diff.mass(), 1.0, delta=1e-12)
        self.assertLess(diff.values[0], 1.0)
        self.assertGreater(diff.values[1], 0.0)
        self.assertEqual(diff.state_bytes(), diff.state_bytes())

    def test_decay(self):
        field = LBMField(4, 4, 4, 1.0, 0.05, 0.62)
        sc = ScalarField(4, 4, 4)
        sc.deposit(0, 1.0)
        sc.step(field, 0.0, decay_per_tick=0.1)
        self.assertAlmostEqual(sc.mass(), 0.9, delta=1e-12)
        with self.assertRaises(ValueError):
            sc.step(field, 0.0, decay_per_tick=1.5)


class ClosedLoopTests(unittest.TestCase):
    def test_closed_loop_runs_60_seconds_without_divergence(self):
        cfg = closed_cfg(ticks=1200)
        eng = Engine(cfg)
        eng.run(1200)
        self.assertEqual(eng.tick, 1200)
        self.assertEqual(eng.brain.steps, 240 * 60)  # 240 Hz over 60 s
        self.assertLessEqual(eng.diagnostics["cfl"], 1.0)
        self.assertLess(eng.diagnostics["mass_drift"], 1e-9)
        closed = [ev for ev in eng.events if ev.kind == "closed_loop"]
        self.assertTrue(closed)
        self.assertTrue(any(abs(a) > 0.0 for ev in closed for a in ev.data.get("actuator", [])))
        self.assertTrue(any(ev.data.get("spikes", 0) > 0 for ev in closed))

    def test_closed_loop_is_deterministic(self):
        cfg = closed_cfg(ticks=40)
        a, b = Engine(cfg), Engine(cfg)
        a.run(40)
        b.run(40)
        self.assertEqual(a.events.to_bytes(), b.events.to_bytes())
        self.assertEqual(a.state_hash(), b.state_hash())
        self.assertEqual(a.state_dict(), b.state_dict())

    def test_removing_brain_collapses_to_passive_baseline(self):
        base = load_config(PARAMS)
        passive_cfg = dataclasses.replace(
            base,
            grid=dataclasses.replace(base.grid, nx=4, ny=4, nz=4),
            time=dataclasses.replace(base.time, max_ticks=60),
            agents=dataclasses.replace(base.agents, enabled=True, count=4),
        )
        brain_cfg = closed_cfg(ticks=60)
        passive, brain = Engine(passive_cfg), Engine(brain_cfg)
        passive.run(60)
        brain.run(60)
        self.assertEqual(passive.diagnostics["kinetic_energy_lattice"], 0.0)
        self.assertGreater(brain.diagnostics["kinetic_energy_lattice"], 0.0)
        passive_closed = [ev for ev in passive.events if ev.kind == "closed_loop"]
        brain_closed = [ev for ev in brain.events if ev.kind == "closed_loop"]
        self.assertTrue(passive_closed and brain_closed)
        self.assertNotIn("actuator", passive_closed[-1].data)
        self.assertTrue(any(abs(a) > 0.0 for ev in brain_closed for a in ev.data["actuator"]))
        self.assertIsNone(passive.brain)
        self.assertIsNotNone(brain.brain)

    def test_scalar_delivery_reward_drives_td_update(self):
        cfg = closed_cfg(ticks=40, scalar=True)
        cfg = dataclasses.replace(cfg, coupling=dataclasses.replace(cfg.coupling, enabled=False))
        eng = Engine(cfg)
        eng.run(40)
        deliveries = [ev for ev in eng.events if ev.kind == "delivery"]
        self.assertGreater(len(deliveries), 0)
        self.assertEqual(deliveries[0].data["reward"], 1.0)
        self.assertIsNotNone(deliveries[0].data["td_delta"])
        self.assertGreater(eng.brain.td.updates, 0)
        self.assertGreater(eng.brain.total_reward, 0.0)
        self.assertAlmostEqual(eng.scalar.mass(), 40.0, delta=1e-9)

    def test_scalar_delivery_without_brain(self):
        base = load_config(PARAMS)
        cfg = dataclasses.replace(
            base,
            grid=dataclasses.replace(base.grid, nx=4, ny=4, nz=4),
            time=dataclasses.replace(base.time, max_ticks=30),
            scalar=dataclasses.replace(base.scalar, enabled=True, source_cell=0, sink_cell=1,
                                       deposit_every=1, deposit_amount=1.0,
                                       delivery_threshold=0.001, decay_per_tick=0.0),
        )
        eng = Engine(cfg)
        eng.run(30)
        self.assertGreater(sum(1 for ev in eng.events if ev.kind == "delivery"), 0)
        self.assertIsNone(eng.brain)


if __name__ == "__main__":
    unittest.main()
