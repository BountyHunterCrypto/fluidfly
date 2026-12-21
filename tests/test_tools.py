# SPDX-License-Identifier: Apache-2.0
"""Smoke tests for repo tooling: purity, size, parameter docs, notebooks."""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(script: str, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(ROOT / script), *args],
        cwd=str(ROOT),
        text=True,
        capture_output=True,
    )


class ToolTests(unittest.TestCase):
    def test_core_purity_passes(self) -> None:
        proc = run("tools/check_core_purity.py")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("core purity: OK", proc.stdout)

    def test_public_docstrings_and_readme_contracts_pass(self) -> None:
        proc = run("tools/check_docstrings.py")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("docstring audit: OK", proc.stdout)

    def test_size_report_passes(self) -> None:
        proc = run("scripts/size.py")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("SIZE PASS", proc.stdout)

    def test_parameters_doc_is_current(self) -> None:
        proc = run("scripts/gen_params_doc.py", "--check")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_api_reference_is_current(self) -> None:
        proc = run("scripts/gen_api_doc.py", "--check")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("API_REFERENCE.md is up to date", proc.stdout)

    def test_workflows_cover_verify_drift_filter_and_release_assets(self) -> None:
        workflows = ROOT / ".github" / "workflows"
        names = {path.name for path in workflows.glob("*.yml")}
        self.assertGreaterEqual(len(names), 6)
        for required in ("ci.yml", "pr.yml", "nightly.yml", "verify.yml", "docs.yml", "release.yml"):
            self.assertIn(required, names)
        verify = (workflows / "verify.yml").read_text(encoding="utf-8")
        self.assertIn("steps.verify.outputs.rc == '2'", verify)
        self.assertIn("no drift issue opened", verify)
        release = (workflows / "release.yml").read_text(encoding="utf-8")
        self.assertIn('tags: ["v*"]', release)
        self.assertIn("gh release upload", release)

    def test_notebooks_are_valid_json(self) -> None:
        for path in sorted((ROOT / "notebooks").glob("*.ipynb")):
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(data.get("nbformat"), 4)
            self.assertTrue(data.get("cells"), f"{path} has no cells")


if __name__ == "__main__":
    unittest.main()
