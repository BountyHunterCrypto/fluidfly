# SPDX-License-Identifier: Apache-2.0
"""Gate 2 field-layer tests: D3Q19 physics, invariants, Q-criterion, pressure, degradation."""
import dataclasses
import math
import unittest
from pathlib import Path

from core.config import load_config
from core.field import (
    CS2,
    LATTICE_VELOCITIES,
    LATTICE_WEIGHTS,
    OPPOSITE,
    CFLViolation,
    DiffusionNumberViolation,
    InvariantError,
    LBMField,
    MassDriftViolation,
    TauViolation,
    check_cfl,
    check_diffusion_number,
    check_mass_drift,
    check_tau,
    diffusion_number,
    kinematic_viscosity_lattice,
    kinematic_viscosity_m2_s,
)
from core.sim import Engine

ROOT = Path(__file__).resolve().parent.parent
PARAMS = ROOT / "params" / "fluidfly-1.0.json"


def small_cfg(n=4, **physics_overrides):
    cfg = load_config(PARAMS)
    grid = dataclasses.replace(cfg.grid, nx=n, ny=n, nz=n)
    time = dataclasses.replace(cfg.time, max_ticks=10)
    physics = dataclasses.replace(cfg.physics, **physics_overrides) if physics_overrides else cfg.physics
    return dataclasses.replace(cfg, grid=grid, time=time, physics=physics)


def vortex(n=8, amp=0.05):
    ux, uy = [], []
    for _z in range(n):
        for y in range(n):
            for x in range(n):
                ux.append(amp * math.sin(2.0 * math.pi * x / n) * math.cos(2.0 * math.pi * y / n))
                uy.append(-amp * math.cos(2.0 * math.pi * x / n) * math.sin(2.0 * math.pi * y / n))
    return ux, uy


def vortex_engine(n=8, **physics_overrides):
    cfg = small_cfg(n, **physics_overrides)
    eng = Engine(cfg)
    ux, uy = vortex(n)
    eng.initialize_field_equilibrium(1.0, ux, uy, 0.0)
    return eng


class D3Q19ModelTests(unittest.TestCase):
    def test_velocity_set_weights_and_opposites(self):
        self.assertEqual(len(LATTICE_VELOCITIES), 19)
        self.assertEqual(len(LATTICE_WEIGHTS), 19)
        self.assertAlmostEqual(sum(LATTICE_WEIGHTS), 1.0, delta=1e-15)
        for i, c in enumerate(LATTICE_VELOCITIES):
            opp = LATTICE_VELOCITIES[OPPOSITE[i]]
            self.assertEqual(opp, (-c[0], -c[1], -c[2]))
            self.assertEqual(OPPOSITE[OPPOSITE[i]], i)
        self.assertEqual(LATTICE_VELOCITIES[0], (0, 0, 0))

    def test_second_moment_is_cs2_identity(self):
        for a in range(3):
            for b in range(3):
                moment = sum(w * LATTICE_VELOCITIES[i][a] * LATTICE_VELOCITIES[i][b]
                             for i, w in enumerate(LATTICE_WEIGHTS))
                expected = CS2 if a == b else 0.0
                self.assertAlmostEqual(moment, expected, delta=1e-15)

    def test_viscosity_formula(self):
        self.assertAlmostEqual(kinematic_viscosity_lattice(0.62), 0.04, delta=1e-15)
        self.assertAlmostEqual(kinematic_viscosity_lattice(1.0), 1.0 / 6.0, delta=1e-15)
        self.assertAlmostEqual(kinematic_viscosity_m2_s(0.62, 1.0, 0.05), 0.8, delta=1e-12)
        with self.assertRaises(TauViolation):
            kinematic_viscosity_lattice(0.5)

    def test_tau_assertion(self):
        for bad in (0.5, 0.49, 0.0, -1.0, float("nan")):
            with self.assertRaises(TauViolation):
                check_tau(bad)
        with self.assertRaises(TauViolation):
            LBMField(4, 4, 4, 1.0, 0.05, 0.5)


class RestFieldTests(unittest.TestCase):
    def test_rest_field_stays_at_rest_and_conserves_mass(self):
        field = LBMField(4, 4, 4, 1.0, 0.05, 0.62)
        self.assertAlmostEqual(field.mass, 64.0, delta=1e-12)
        self.assertEqual(field.max_speed_lattice, 0.0)
        field.step(pressure_sweeps=3)
        self.assertAlmostEqual(field.mass, 64.0, delta=1e-12)
        self.assertEqual(field.max_speed_lattice, 0.0)
        self.assertEqual(field.q_max_s2, 0.0)
        self.assertEqual(field.pressure_residual, 0.0)
        self.assertEqual(field.cores_above(0.004), [])
        self.assertEqual(field.vorticity_max_s, 0.0)

    def test_engine_rest_ticks_report_residual_and_no_cores(self):
        eng = Engine(small_cfg(4))
        eng.run(12)
        self.assertEqual(eng.tick, 12)
        ticks = [ev for ev in eng.events if ev.kind == "field_tick"]
        self.assertEqual(len(ticks), 12)
        for ev in ticks:
            self.assertIn("pressure_residual", ev.data)
            self.assertEqual(ev.data["pressure_residual"], 0.0)
            self.assertEqual(ev.data["cores"], 0)
            self.assertEqual(ev.data["mass_drift"], 0.0)
        self.assertEqual([ev for ev in eng.events if ev.kind == "rendezvous"], [])
        self.assertEqual(eng.diagnostics["tick"], 12)


class InvariantTests(unittest.TestCase):
    def test_helper_boundaries(self):
        self.assertEqual(check_cfl(1.0), 1.0)
        with self.assertRaises(CFLViolation):
            check_cfl(1.000001)
        self.assertAlmostEqual(diffusion_number(0.01, 0.05, 1.0), 0.0005, delta=1e-15)
        self.assertAlmostEqual(check_diffusion_number(0.01, 0.05, 1.0), 0.0005, delta=1e-15)
        with self.assertRaises(DiffusionNumberViolation):
            check_diffusion_number(100.0, 0.05, 1.0)
        self.assertEqual(check_mass_drift(10.0, 10.0, 1e-9), 0.0)
        with self.assertRaises(MassDriftViolation):
            check_mass_drift(10.1, 10.0, 1e-9)

    def test_cfl_violation_raises_every_tick_check(self):
        eng = Engine(small_cfg(4))
        eng.initialize_field_equilibrium(1.0, 2.0, 0.0, 0.0)  # |u_lattice| = 2 -> CFL = 2
        with self.assertRaises(CFLViolation) as cm:
            eng.step()
        self.assertIsInstance(cm.exception, InvariantError)
        self.assertEqual(cm.exception.tick, 1)
        self.assertEqual(cm.exception.name, "cfl")
        self.assertGreater(cm.exception.value, 1.0)

    def test_diffusion_number_violation_raises_on_step(self):
        cfg = small_cfg(4)
        bad_physics = dataclasses.replace(cfg.physics, diffusion_m2_s=100.0)
        eng = Engine(dataclasses.replace(cfg, physics=bad_physics))
        with self.assertRaises(DiffusionNumberViolation) as cm:
            eng.step()
        self.assertEqual(cm.exception.tick, 1)
        self.assertGreater(cm.exception.value, 1.0 / 6.0)

    def test_mass_drift_violation_raises(self):
        eng = Engine(small_cfg(4))
        eng.mass_reference += 1.0
        with self.assertRaises(MassDriftViolation) as cm:
            eng.step()
        self.assertEqual(cm.exception.tick, 1)
        self.assertGreater(cm.exception.value, 0.0)

    def test_disabled_invariants_skip_checks_but_do_not_crash(self):
        cfg = small_cfg(4)
        cfg = dataclasses.replace(cfg, invariants=dataclasses.replace(cfg.invariants, enabled=False))
        eng = Engine(cfg)
        eng.mass_reference += 1.0
        eng.step()
        self.assertEqual(eng.tick, 1)


class FlowTests(unittest.TestCase):
    def test_vortex_mass_conserved(self):
        eng = vortex_engine(6)
        mass0 = eng.field.mass
        eng.run(20)
        self.assertAlmostEqual(eng.field.mass, mass0, delta=1e-10)
        self.assertLess(eng.diagnostics["mass_drift"], 1e-10)

    def test_pressure_residual_and_q_cores_published(self):
        eng = vortex_engine(8)
        cores_before = eng.field.cores_above(0.004)
        self.assertEqual(len(cores_before), 4)
        for core in cores_before:
            self.assertGreater(core["q_s2"], 0.004)
            self.assertEqual(set(core), {"cell", "x", "y", "z", "q_s2", "vorticity_s"})
        eng.step()
        self.assertGreater(eng.field.q_max_s2, 0.004)
        self.assertGreater(eng.field.pressure_residual, 0.0)
        self.assertGreater(eng.field.pressure_max, 0.0)
        tick_events = [ev for ev in eng.events if ev.kind == "field_tick"]
        self.assertEqual(len(tick_events), 1)
        self.assertGreater(tick_events[0].data["pressure_residual"], 0.0)
        self.assertEqual(tick_events[0].data["cores"], len(eng.last_cores))
        rendezvous = [ev for ev in eng.events if ev.kind == "rendezvous"]
        self.assertEqual(len(rendezvous), len(eng.last_cores))
        self.assertGreater(len(rendezvous), 0)
        q = eng.field.q_criterion
        nx, ny, nz = eng.field.nx, eng.field.ny, eng.field.nz
        for ev in rendezvous:
            self.assertGreater(ev.data["q_s2"], 0.004)
            idx = ev.data["cell"]
            x, y, z = idx % nx, (idx // nx) % ny, idx // (nx * ny)
            for dx, dy, dz in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
                nb = (x + dx) % nx + nx * ((y + dy) % ny + ny * ((z + dz) % nz))
                self.assertLessEqual(q[nb], q[idx] + 1e-15)

    def test_no_cores_above_high_threshold(self):
        eng = vortex_engine(8)
        eng.step()
        self.assertEqual(eng.field.cores_above(1e9), [])

    def test_zero_pressure_sweeps_reports_zero_residual(self):
        eng = vortex_engine(8, pressure_sweeps=0)
        eng.step()
        self.assertEqual(eng.field.pressure_residual, 0.0)
        self.assertEqual(eng.field.pressure_max, 0.0)

    def test_f_zero_coasts_to_dispersal_and_stays_alive(self):
        eng = vortex_engine(8)
        ke0 = eng.field.kinetic_energy
        speed0 = eng.field.max_speed_lattice
        eng.run(40)
        self.assertEqual(eng.tick, 40)
        self.assertLess(eng.field.kinetic_energy, ke0 * 0.5)
        self.assertLess(eng.field.max_speed_lattice, speed0)
        self.assertAlmostEqual(eng.field.mass, eng.mass_reference, delta=1e-10)
        self.assertEqual(eng.diagnostics["tick"], 40)
        self.assertEqual(len([ev for ev in eng.events if ev.kind == "field_tick"]), 40)

    def test_viscosity_ramp_degrades_quietly_and_clamps_are_logged(self):
        low = vortex_engine(8, tau=0.62)
        high = vortex_engine(8, tau=1.5)
        low.run(10)
        high.run(10)
        self.assertLess(high.field.kinetic_energy, low.field.kinetic_energy)
        self.assertLess(high.field.max_speed_lattice, low.field.max_speed_lattice)

        eng = vortex_engine(8)
        self.assertEqual(eng.ramp_tau(10.0), eng.config.physics.tau_max)
        self.assertEqual(eng.ramp_tau(-10.0), eng.config.physics.tau_min)
        clamped = [ev for ev in eng.events if ev.kind == "viscosity_clamped"]
        self.assertEqual(len(clamped), 2)
        self.assertGreater(clamped[0].data["requested_tau"], eng.config.physics.tau_max)
        eng.run(5)
        self.assertEqual(eng.tick, 5)
        with self.assertRaises(TauViolation):
            eng.set_tau(0.5)
        with self.assertRaises(TauViolation):
            eng.set_tau(eng.config.physics.tau_max + 0.5)

    def test_jacobi_residual_monotone_across_sweeps(self):
        field = LBMField(8, 8, 8, 1.0, 0.05, 0.62)
        ux, uy = vortex(8)
        field.initialize_equilibrium(1.0, ux, uy, 0.0)
        field.step(pressure_sweeps=0)
        residuals = []
        for sweeps in range(1, 6):
            field._solve_pressure(sweeps)
            residuals.append(field.pressure_residual)
        self.assertGreater(residuals[0], 0.0)
        for prev, cur in zip(residuals, residuals[1:]):
            self.assertLessEqual(cur, prev + 1e-18)

    def test_viscosity_ramp_traverses_full_range_without_divergence(self):
        eng = vortex_engine(8)
        lo, hi = eng.config.physics.tau_min, eng.config.physics.tau_max
        eng.set_tau(lo)
        seen = [eng.tau]
        while eng.tau < hi - 1e-12:
            eng.ramp_tau(0.15)
            seen.append(eng.tau)
            for _ in range(2):
                eng.step()
            self.assertTrue(math.isfinite(eng.field.kinetic_energy))
            self.assertTrue(math.isfinite(eng.field.max_speed_lattice))
            self.assertLess(eng.field.max_speed_lattice, 1.0)
            self.assertLess(eng.diagnostics["mass_drift"], 1e-9)
        self.assertAlmostEqual(seen[-1], hi, delta=1e-12)
        self.assertGreaterEqual(min(seen), lo)

    def test_ten_thousand_tick_coast_conserves_mass_and_disperses(self):
        eng = vortex_engine(4)
        ke0 = eng.field.kinetic_energy
        speed0 = eng.field.max_speed_lattice
        mass0 = eng.field.mass
        eng.run(10000)
        self.assertEqual(eng.tick, 10000)
        self.assertLess(eng.field.kinetic_energy, ke0 * 1e-6)
        self.assertLess(eng.field.max_speed_lattice, speed0 * 1e-3)
        self.assertLess(eng.diagnostics["mass_drift"], 1e-9)
        self.assertAlmostEqual(eng.field.mass, mass0, delta=1e-9)
        self.assertEqual(sum(1 for ev in eng.events if ev.kind == "field_tick"), 10000)

    def test_guo_forcing_changes_flow_and_conserves_mass(self):
        field = LBMField(4, 4, 4, 1.0, 0.05, 0.62)
        n = field.n
        mass0 = field.mass
        fx = [1e-4] * n
        zeros = [0.0] * n
        field.step(force=(fx, zeros, zeros), pressure_sweeps=0)
        self.assertAlmostEqual(field.mass, mass0, delta=1e-9)
        self.assertGreater(sum(field.ux) / n, 0.0)
        self.assertGreater(field.max_speed_lattice, 0.0)


class EventBusTests(unittest.TestCase):
    def test_subscribers_observe_events_without_changing_log(self):
        eng = Engine(small_cfg(4))
        seen = []
        listener = lambda ev: seen.append((ev.seq, ev.kind))
        eng.bus.subscribe(listener)
        eng.run(3)
        kinds = [k for _, k in seen]
        self.assertEqual(kinds.count("field_tick"), 3)
        seqs = [s for s, _ in seen]
        self.assertEqual(seqs, list(range(seqs[0], seqs[0] + len(seqs))))
        eng.bus.unsubscribe(listener)
        before = len(seen)
        eng.run(2)
        self.assertEqual(len(seen), before)
        self.assertEqual(eng.log_hash(), eng.events.sha256_hex())


if __name__ == "__main__":
    unittest.main()
