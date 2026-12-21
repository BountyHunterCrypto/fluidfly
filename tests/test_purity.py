# SPDX-License-Identifier: Apache-2.0
"""Core purity gate tests: the repo passes, and synthetic violations are caught."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.check_core_purity import check_core  # noqa: E402


def make_repo(td: Path, bad_source: str, dependencies=None):
    core = td / "core"
    core.mkdir(parents=True)
    manifest = {
        "dependencies": [] if dependencies is None else dependencies,
        "allowed_external_imports": ["math", "typing", "__future__"],
        "forbidden_import_prefixes": ["tkinter", "socket", "time", "adapters", "ports"],
    }
    (core / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (core / "__init__.py").write_text("", encoding="utf-8")
    (core / "mod.py").write_text(bad_source, encoding="utf-8")


class PurityTests(unittest.TestCase):
    def test_repository_core_is_pure(self):
        count, violations = check_core(ROOT)
        self.assertGreaterEqual(count, 6)
        self.assertEqual(violations, [])

    def test_forbidden_import_is_caught(self):
        with tempfile.TemporaryDirectory() as td:
            make_repo(Path(td), "import tkinter\n")
            _, violations = check_core(Path(td))
            self.assertTrue(any("forbidden import 'tkinter'" in v for v in violations))

    def test_network_and_display_and_clock_imports_caught(self):
        for module in ("socket", "http.client", "time", "adapters.headless"):
            with tempfile.TemporaryDirectory() as td:
                make_repo(Path(td), f"import {module}\n")
                _, violations = check_core(Path(td))
                self.assertTrue(violations, module)

    def test_unlisted_import_is_caught(self):
        with tempfile.TemporaryDirectory() as td:
            make_repo(Path(td), "import numpy\n")
            _, violations = check_core(Path(td))
            self.assertTrue(any("not in core/manifest.json" in v for v in violations))

    def test_relative_import_escape_is_caught(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            make_repo(repo, "from ...adapters import headless\n")
            _, violations = check_core(repo)
            self.assertTrue(any("escapes core" in v for v in violations))

    def test_declared_dependencies_fail(self):
        with tempfile.TemporaryDirectory() as td:
            make_repo(Path(td), "import math\n", dependencies=["numpy"])
            _, violations = check_core(Path(td))
            self.assertTrue(any("dependencies must be []" in v for v in violations))


if __name__ == "__main__":
    unittest.main()
