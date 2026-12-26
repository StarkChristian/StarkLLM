#!/usr/bin/env python3
"""Tests for scripts/release/versions.py (one version source, all copies agree). No network.

    python3 scripts/release/test_versions.py        (from the repository root; exit 1 when a test fails)
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import versions  # noqa: E402


def package(name, version, lock=False):
    data = {"name": name, "version": version}
    if lock:
        data.update({"lockfileVersion": 3, "requires": True,
                     "packages": {"": {"name": name, "version": version, "dependencies": {"x": "^1.0.0"}},
                                  "node_modules/x": {"version": "1.2.3"}}})
    else:
        data["dependencies"] = {"x": "^1.0.0"}
    return json.dumps(data, indent=2) + "\n"


class Versions(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.write("desktop/package.json", package("starkllm-desktop", "2.8.1"))
        self.write("desktop/package-lock.json", package("starkllm-desktop", "2.8.1", lock=True))
        self.write("frontend/package.json", package("frontend", "2.8.1"))
        self.write("frontend/package-lock.json", package("frontend", "2.8.1", lock=True))
        self.write("backend/app/core/config.py",
                   'class Settings:\n    PROJECT_NAME: str = "StarkLLM"\n    VERSION: str = "2.8.1"  # shown\n')
        self.write("mobile/android/app/build.gradle.kts", 'android {\n        versionCode = 4\n        versionName = "0.4.0"\n}\n')
        self.write("mobile/ios/project.yml", 'settings:\n    MARKETING_VERSION: "1.0.0"\n    CURRENT_PROJECT_VERSION: "1"\n')

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def test_all_equal(self):
        self.assertEqual(versions.problems(self.root), ("2.8.1", []))

    def test_frontend_differs(self):
        self.write("frontend/package.json", package("frontend", "1.0.0-beta"))
        _, found = versions.problems(self.root)
        self.assertEqual(len(found), 1)
        self.assertIn("frontend/package.json", found[0])

    def test_lock_package_entry_differs(self):
        self.write("desktop/package-lock.json", package("starkllm-desktop", "2.8.1", lock=True).replace(
            '"version": "2.8.1",\n      "dependencies"', '"version": "2.8.0",\n      "dependencies"'))
        _, found = versions.problems(self.root)
        self.assertEqual(len(found), 1)
        self.assertIn('packages[""]', found[0])

    def test_backend_differs(self):
        self.write("backend/app/core/config.py", '    VERSION: str = "2.8.0"\n')
        _, found = versions.problems(self.root)
        self.assertIn("config.py", found[0])

    def test_source_must_be_release_or_beta(self):
        for v in ("2.8.1-rc1", "2.8", ""):
            self.write("desktop/package.json", package("starkllm-desktop", v))
            _, found = versions.problems(self.root)
            self.assertTrue(any("is not a version" in f for f in found), v)

    def test_readme_without_a_version_passes(self):
        self.write("README.md", "# StarkLLM Desktop\n\n**Packages:** `StarkLLM-v<version>-Setup.exe`, before 2.7.1 and since v2.2.\n")
        self.assertEqual(versions.problems(self.root), ("2.8.1", []))

    def test_readme_with_the_current_version_passes(self):
        self.write("README.md", "# StarkLLM Desktop (v2.8.1)\n\nStarkLLM Desktop v2.8.1, `StarkLLM-v2.8.1-Setup.exe`\n")
        self.assertEqual(versions.problems(self.root), ("2.8.1", []))

    def test_stale_readme_fails(self):
        self.write("README.md", "# StarkLLM Desktop (v2.8.0)\n\n**Version:** StarkLLM Desktop v2.8.0\n"
                   "`StarkLLM-v2.8.0-Setup.exe`\n")
        _, found = versions.problems(self.root)
        self.assertEqual(len(found), 3)
        self.assertTrue(all("README.md" in f and "'2.8.0'" in f for f in found))

    def test_readme_names_a_beta_that_is_not_the_source(self):
        self.write("README.md", "`StarkLLM-v2.8.1-beta.1-Setup.exe`\n")
        _, found = versions.problems(self.root)
        self.assertEqual(len(found), 1)

    def test_mobile_versions_are_independent_but_well_formed(self):
        self.assertEqual([m[:3] for m in versions.mobile_versions(self.root)],
                         [("Android", "0.4.0", "4"), ("iOS", "1.0.0", "1")])
        self.write("mobile/ios/project.yml", 'settings:\n    MARKETING_VERSION: "1.0"\n    CURRENT_PROJECT_VERSION: "1"\n')
        _, found = versions.problems(self.root)
        self.assertEqual(found, ["iOS version '1.0' is not X.Y.Z"])

    def test_set_changes_only_the_versions(self):
        before = {rel: (self.root / rel).read_text(encoding="utf-8") for rel, _ in versions.PACKAGES}
        versions.set_version(self.root, "2.8.2-beta.1")
        self.assertEqual(versions.problems(self.root), ("2.8.2-beta.1", []))
        lock = json.loads((self.root / "frontend/package-lock.json").read_text(encoding="utf-8"))
        self.assertEqual(lock["packages"]["node_modules/x"]["version"], "1.2.3")
        for rel, _ in versions.PACKAGES:
            after = (self.root / rel).read_text(encoding="utf-8")
            self.assertEqual(after.replace("2.8.2-beta.1", "2.8.1"), before[rel], rel)

    def test_set_refuses_other_labels(self):
        with self.assertRaises(SystemExit):
            versions.set_version(self.root, "2.8.2-rc1")

    def test_repository_agrees(self):
        _, found = versions.problems(HERE.parents[1])
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
