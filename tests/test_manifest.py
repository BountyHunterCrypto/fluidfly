# SPDX-License-Identifier: Apache-2.0
"""Unit tests for the manifest loader and validator (no network)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from data.manifest import (  # noqa: E402
    ManifestError,
    check_commercial,
    is_noncommercial_license,
    load_manifest,
    manifest_sha256,
    mini_yaml,
    select_entries,
    validate_manifest,
)

MANIFEST = ROOT / "data" / "manifest.yaml"


class ManifestTests(unittest.TestCase):
    def test_manifest_loads_and_validates(self) -> None:
        data = load_manifest(MANIFEST)
        self.assertEqual(data["version"], 1)
        self.assertGreaterEqual(len(data["files"]), 6)
        self.assertGreaterEqual(len(data["repos"]), 6)
        ids = {entry["id"] for entry in data["files"]}
        self.assertIn("flywire_v783_eon_connectivity", ids)
        self.assertIn("flywire_v783_proofread_connections", ids)
        # Gate 6 full CNS sources: verified SHA-256, license, and retrieval date.
        for required in ("malecns_v1_0_connectome_weights", "malecns_v1_0_annotations",
                         "malecns_v1_0_neurotransmitters", "banc_v888_meta",
                         "flywire_v783_synapses", "flywire_v783_skeletons"):
            self.assertIn(required, ids)
        by_id = {entry["id"]: entry for entry in data["files"]}
        for entry in data["files"]:
            self.assertRegex(entry["retrieved"], r"^\d{4}-\d{2}-\d{2}$")
        for required in ("malecns_v1_0_connectome_weights", "malecns_v1_0_annotations",
                         "malecns_v1_0_neurotransmitters", "banc_v888_meta",
                         "flywire_v783_synapses", "flywire_v783_skeletons"):
            self.assertEqual(by_id[required]["license"], "CC-BY-4.0")
            self.assertIn("full", by_id[required]["profiles"])
        full_files = select_entries(data, profile="full", kind="files")
        full_ids = {e["id"] for e in full_files}
        self.assertTrue({"malecns_v1_0_connectome_weights", "banc_v888_meta",
                         "flywire_v783_synapses", "flywire_v783_skeletons"} <= full_ids)
        core_ids = {e["id"] for e in select_entries(data, profile="core", kind="files")}
        self.assertNotIn("malecns_v1_0_connectome_weights", core_ids)
        self.assertNotIn("flywire_v783_synapses", core_ids)

    def test_mini_yaml_matches_pyyaml_when_available(self) -> None:
        text = MANIFEST.read_text(encoding="utf-8")
        mini = mini_yaml(text)
        validate_manifest(mini)
        try:
            import yaml  # type: ignore
        except ModuleNotFoundError:
            self.skipTest("PyYAML not installed")
        full = yaml.safe_load(text)
        self.assertEqual(mini, full)

    def test_profiles_select_expected_entries(self) -> None:
        data = load_manifest(MANIFEST)
        core_files = select_entries(data, profile="core", kind="files")
        minimal = select_entries(data, profile="minimal", kind="files")
        self.assertGreater(len(core_files), len(minimal))
        self.assertEqual(len(minimal), 2)
        core_repos = select_entries(data, profile="core", kind="repos")
        self.assertEqual({r["id"] for r in core_repos}, {"eon_fly_brain", "shiu_drosophila_brain_model"})
        with self.assertRaises(ManifestError):
            select_entries(data, profile="nope", kind="files")
        with self.assertRaises(ManifestError):
            select_entries(data, ids=["missing_id"], kind="files")

    def test_validation_rejects_bad_hash(self) -> None:
        data = load_manifest(MANIFEST)
        data["files"][0]["sha256"] = "not-a-hash"
        with self.assertRaises(ManifestError):
            validate_manifest(data)

    def test_validation_requires_retrieval_date(self) -> None:
        data = load_manifest(MANIFEST)
        del data["files"][0]["retrieved"]
        with self.assertRaises(ManifestError):
            validate_manifest(data)
        data = load_manifest(MANIFEST)
        data["files"][0]["retrieved"] = "yesterday"
        with self.assertRaises(ManifestError):
            validate_manifest(data)
        data = load_manifest(MANIFEST)
        del data["repos"][0]["retrieved"]
        with self.assertRaises(ManifestError):
            validate_manifest(data)

    def test_commercial_filter_refuses_noncommercial_entries(self) -> None:
        data = load_manifest(MANIFEST)
        check_commercial(data)  # current manifest is all commercially compatible
        self.assertTrue(is_noncommercial_license("CC-BY-NC-4.0"))
        self.assertTrue(is_noncommercial_license("CC BY-NC-SA 4.0"))
        self.assertFalse(is_noncommercial_license("CC-BY-4.0"))
        self.assertFalse(is_noncommercial_license("MIT"))
        bad = load_manifest(MANIFEST)
        bad["files"][0]["license"] = "CC-BY-NC-4.0"
        with self.assertRaises(ManifestError) as cm:
            check_commercial(bad)
        self.assertIn("non-commercial", str(cm.exception))

    def test_manifest_hash_is_stable(self) -> None:
        first = manifest_sha256(MANIFEST)
        second = manifest_sha256(MANIFEST)
        self.assertEqual(len(first), 64)
        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
