# SPDX-License-Identifier: Apache-2.0
"""Config schema validation, migration, and stability constraint tests."""
import copy
import json
import tempfile
import unittest
from pathlib import Path

from core.config import (
    CURRENT_SCHEMA_VERSION,
    ConfigError,
    config_to_dict,
    load_config,
    migrate,
    validate_config,
)

ROOT = Path(__file__).resolve().parent.parent
PARAMS = ROOT / "params" / "fluidfly-1.0.json"


def default_raw():
    return json.loads(PARAMS.read_text(encoding="utf-8"))


class ConfigTests(unittest.TestCase):
    def test_default_parameter_file_loads(self):
        cfg = load_config(PARAMS)
        self.assertEqual(cfg.schema_version, CURRENT_SCHEMA_VERSION)
        self.assertEqual(cfg.seed, 42)
        self.assertEqual((cfg.grid.nx, cfg.grid.ny, cfg.grid.nz), (6, 6, 6))
        self.assertEqual(cfg.physics.tau, 0.62)
        self.assertEqual(cfg.physics.tau_min, 0.51)
        self.assertEqual(cfg.physics.tau_max, 2.0)
        self.assertTrue(cfg.invariants.enabled)
        self.assertEqual(cfg.invariants.mass_drift_tolerance, 1e-9)
        self.assertEqual(cfg.record.event_log_format, "fluidfly-eventlog-v1")
        self.assertEqual(validate_config(config_to_dict(cfg)), cfg)

    def test_tau_must_lie_inside_viscosity_ramp(self):
        raw = default_raw()
        raw["physics"]["tau"] = 2.5
        with self.assertRaises(ConfigError) as cm:
            validate_config(raw)
        self.assertTrue(any("outside viscosity ramp" in e for e in cm.exception.errors))
        raw = default_raw()
        raw["physics"]["tau_min"] = 3.0
        raw["physics"]["tau_max"] = 2.0
        with self.assertRaises(ConfigError) as cm:
            validate_config(raw)
        self.assertTrue(any("tau_max" in e for e in cm.exception.errors))

    def test_invariants_section_is_strict(self):
        raw = default_raw()
        raw["invariants"]["enabled"] = 1
        with self.assertRaises(ConfigError):
            validate_config(raw)
        raw = default_raw()
        raw["invariants"]["unknown"] = True
        with self.assertRaises(ConfigError):
            validate_config(raw)
        raw = default_raw()
        raw["invariants"]["mass_drift_tolerance"] = -1.0
        with self.assertRaises(ConfigError):
            validate_config(raw)

    def test_tau_must_exceed_half(self):
        for bad in (0.5, 0.4, 0.0, -0.2):
            raw = default_raw()
            raw["physics"]["tau"] = bad
            with self.assertRaises(ConfigError) as cm:
                validate_config(raw)
            self.assertTrue(any("tau" in e for e in cm.exception.errors))

    def test_unknown_and_missing_keys_fail_loud(self):
        raw = default_raw()
        raw["physics"]["magic"] = 1.0
        with self.assertRaises(ConfigError) as cm:
            validate_config(raw)
        self.assertTrue(any("unknown key" in e for e in cm.exception.errors))
        raw = default_raw()
        del raw["grid"]["dx_m"]
        with self.assertRaises(ConfigError) as cm:
            validate_config(raw)
        self.assertTrue(any("missing required key" in e for e in cm.exception.errors))

    def test_wrong_types_and_nonfinite_rejected(self):
        raw = default_raw()
        raw["seed"] = True
        with self.assertRaises(ConfigError):
            validate_config(raw)
        raw = default_raw()
        raw["physics"]["diffusion_m2_s"] = "fast"
        with self.assertRaises(ConfigError):
            validate_config(raw)
        raw = default_raw()
        raw["physics"]["tau"] = float("nan")
        with self.assertRaises(ConfigError):
            validate_config(raw)

    def test_cfl_and_diffusion_number_enforced(self):
        raw = default_raw()
        raw["physics"]["u_max_m_s"] = 25.0  # 25 * 0.05 / 1.0 = 1.25 > 1
        with self.assertRaises(ConfigError) as cm:
            validate_config(raw)
        self.assertTrue(any("CFL" in e for e in cm.exception.errors))
        raw = default_raw()
        raw["physics"]["diffusion_m2_s"] = 100.0  # 100 * 0.05 = 5 > 1/6
        with self.assertRaises(ConfigError) as cm:
            validate_config(raw)
        self.assertTrue(any("diffusion number" in e for e in cm.exception.errors))

    def test_future_version_rejected(self):
        raw = default_raw()
        raw["schema_version"] = CURRENT_SCHEMA_VERSION + 1
        with self.assertRaises(ConfigError):
            migrate(raw)
        with self.assertRaises(ConfigError):
            validate_config(raw)

    def test_v0_migration_is_recorded_and_valid(self):
        legacy = {"version": 0, "seed": 7, "tau": 0.6, "grid": [4, 4, 4], "dt": 0.05}
        migrated, steps = migrate(legacy)
        self.assertEqual(len(steps), 3)
        self.assertIn("v0->v1", steps[0])
        self.assertIn("v1->v2", steps[1])
        self.assertIn("v2->v3", steps[2])
        self.assertEqual(migrated["schema_version"], CURRENT_SCHEMA_VERSION)
        cfg = validate_config(migrated)
        self.assertEqual(cfg.seed, 7)
        self.assertEqual(cfg.grid.nx, 4)
        self.assertEqual(cfg.physics.tau, 0.6)
        self.assertEqual(cfg.physics.tau_min, 0.51)
        self.assertTrue(cfg.invariants.enabled)
        self.assertFalse(cfg.brain.enabled)
        legacy_bad = dict(legacy, bogus=1)
        with self.assertRaises(ConfigError):
            migrate(legacy_bad)

    def test_v1_migration_adds_v2_and_v3_fields(self):
        v1 = default_raw()
        v1["schema_version"] = 1
        for section in ("invariants", "agents", "brain", "coupling", "scalar"):
            v1.pop(section, None)
        del v1["physics"]["tau_min"]
        del v1["physics"]["tau_max"]
        migrated, steps = migrate(v1)
        self.assertEqual(len(steps), 2)
        self.assertIn("v1->v2", steps[0])
        self.assertIn("v2->v3", steps[1])
        self.assertEqual(migrated["schema_version"], CURRENT_SCHEMA_VERSION)
        cfg = validate_config(migrated)
        self.assertEqual(cfg.physics.tau_min, 0.51)
        self.assertEqual(cfg.physics.tau_max, 2.0)
        self.assertTrue(cfg.invariants.enabled)
        self.assertFalse(cfg.agents.enabled)
        self.assertFalse(cfg.brain.enabled)
        self.assertFalse(cfg.coupling.enabled)
        self.assertFalse(cfg.scalar.enabled)

    def test_v2_migration_adds_gate3_sections(self):
        v2 = default_raw()
        v2["schema_version"] = 2
        for section in ("agents", "brain", "coupling", "scalar"):
            v2.pop(section)
        migrated, steps = migrate(v2)
        self.assertEqual(len(steps), 1)
        self.assertIn("v2->v3", steps[0])
        cfg = validate_config(migrated)
        self.assertEqual(cfg.brain.backend, "surrogate")
        self.assertEqual(cfg.brain.clock_hz, 240.0)
        self.assertEqual(cfg.coupling.bridge, "linear")

    def test_gate3_sections_are_strict(self):
        raw = default_raw()
        raw["brain"]["backend"] = "magic"
        with self.assertRaises(ConfigError):
            validate_config(raw)
        raw = default_raw()
        raw["brain"]["full_cns_artifact"] = 5
        with self.assertRaises(ConfigError):
            validate_config(raw)
        raw = default_raw()
        raw["brain"]["full_cns_artifact"] = "artifacts/compiled/x"
        with self.assertRaises(ConfigError) as cm:
            validate_config(raw)
        self.assertTrue(any("full_cns_artifact" in e for e in cm.exception.errors))
        raw = default_raw()
        raw["brain"]["backend"] = "full-cns"
        raw["brain"]["full_cns_artifact"] = "artifacts/compiled/x"
        self.assertEqual(validate_config(raw).brain.full_cns_artifact, "artifacts/compiled/x")
        # A v3 config written before the optional key existed still validates.
        raw = default_raw()
        del raw["brain"]["full_cns_artifact"]
        self.assertEqual(validate_config(raw).brain.full_cns_artifact, "")
        raw = default_raw()
        raw["brain"]["kc_k"] = raw["brain"]["kc_cells"] + 1
        with self.assertRaises(ConfigError):
            validate_config(raw)
        raw = default_raw()
        raw["coupling"]["enabled"] = True
        with self.assertRaises(ConfigError) as cm:
            validate_config(raw)
        self.assertTrue(any("requires both" in e for e in cm.exception.errors))
        raw = default_raw()
        raw["coupling"]["bridge"] = "nope"
        with self.assertRaises(ConfigError):
            validate_config(raw)
        raw = default_raw()
        raw["coupling"]["reward_gamma"] = 1.5
        with self.assertRaises(ConfigError):
            validate_config(raw)

    def test_invalid_json_and_missing_file(self):
        with self.assertRaises(ConfigError):
            load_config(ROOT / "params" / "does-not-exist.json")
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad.json"
            p.write_text("{not json", encoding="utf-8")
            with self.assertRaises(ConfigError):
                load_config(p)

    def test_migration_does_not_mutate_input(self):
        legacy = {"version": 0, "seed": 7, "tau": 0.6, "grid": [4, 4, 4], "dt": 0.05}
        before = copy.deepcopy(legacy)
        migrate(legacy)
        self.assertEqual(legacy, before)


if __name__ == "__main__":
    unittest.main()
