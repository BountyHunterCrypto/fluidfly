# SPDX-License-Identifier: Apache-2.0
"""Acceptance-gate document tests: GATES.md, DETERMINISM.md, README disclaimers."""
from __future__ import annotations

import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FORBIDDEN_CONTENT_NAMES = {"item", "items", "gene", "genes", "genome", "genomes",
                           "dino", "dinosaur", "egg", "eggs", "plugin", "plugins"}


class GateDocumentTests(unittest.TestCase):
    def test_gate_documents_present(self):
        for name in ("GATES.md", "DETERMINISM.md", "GATE_STATUS.md"):
            path = ROOT / name
            self.assertTrue(path.exists(), f"{name} missing")
            self.assertGreater(path.stat().st_size, 0, f"{name} is empty")

    def test_gate_status_covers_every_track(self):
        text = (ROOT / "GATE_STATUS.md").read_text(encoding="utf-8")
        for track in ("G0", "L", "P", "B", "R", "X", "D", "S", "A", "E", "Q", "Z"):
            self.assertIn(f"| {track}", text, f"track {track} missing from GATE_STATUS.md")
        self.assertIn("DETERMINISM.md", text)

    def test_determinism_doc_lists_pins(self):
        text = (ROOT / "DETERMINISM.md").read_text(encoding="utf-8").lower()
        for token in ("pcg64", "sha-256", "math.fsum", "wall clock", "input tape", "snapshot"):
            self.assertIn(token, text)

    def test_readme_states_what_this_is_not(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8").lower()
        self.assertIn("not a mind upload", text)
        self.assertIn("not a validated emulation", text)
        self.assertIn("connectome-constrained", text)

    def test_attribution_header_on_event_log_snapshot_metrics(self):
        from core.config import load_config
        from core.record import ATTRIBUTION_TEXT
        from core.sim import Engine
        cfg = load_config(ROOT / "params" / "fluidfly-1.0.json")
        eng = Engine(cfg)
        eng.run(1)
        self.assertEqual(eng.events.events[0].data.get("attribution"), ATTRIBUTION_TEXT)
        from core.record import make_snapshot
        self.assertEqual(make_snapshot(eng).get("attribution"), ATTRIBUTION_TEXT)

    def test_core_has_no_content_or_plugin_identifiers(self):
        # GATES E1/E2: core boots without plugins and knows no game content.
        for path in sorted((ROOT / "core").rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                names = []
                if isinstance(node, ast.Name):
                    names.append(node.id)
                elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    names.append(node.name)
                elif isinstance(node, ast.arg):
                    names.append(node.arg)
                elif isinstance(node, ast.alias):
                    names.append(node.name.split(".")[-1])
                for name in names:
                    self.assertNotIn(name.lower(), FORBIDDEN_CONTENT_NAMES,
                                     f"forbidden content identifier {name!r} in {path}")

    def test_g0_5_documents_present(self):
        for name in ("LICENSE", "NOTICE", "PROVENANCE.md", "CONTRIBUTING.md", "SECURITY.md"):
            path = ROOT / name
            self.assertTrue(path.exists(), f"{name} missing")
            self.assertGreater(path.stat().st_size, 0, f"{name} is empty")


if __name__ == "__main__":
    unittest.main()
