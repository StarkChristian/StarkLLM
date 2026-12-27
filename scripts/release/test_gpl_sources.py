#!/usr/bin/env python3
"""Tests for scripts/release/gpl_sources.py (the source files of the GPL parts that a release carries). No network.

    python3 scripts/release/test_gpl_sources.py        (from the repository root; exit 1 when a test fails)
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import gpl_sources  # noqa: E402

GOOD = {"kind": "url", "name": "x", "version": "1", "url": "https://example.org/x-1.tar.gz", "sha256": "a" * 64,
        "licence": "GPL-2.0-or-later", "why": "inside y"}


class Manifest(unittest.TestCase):
    def test_real_manifest_is_fine(self):
        reqs = (gpl_sources.ROOT / "backend" / "requirements.txt").read_text(encoding="utf-8")
        self.assertEqual(gpl_sources.problems(gpl_sources.load(), reqs), [])

    def test_names_what_is_wrong(self):
        self.assertEqual(gpl_sources.problems([GOOD]), [])
        self.assertTrue(gpl_sources.problems([{**GOOD, "sha256": "abc"}]))
        self.assertTrue(gpl_sources.problems([{**GOOD, "url": "http://example.org/x.tar.gz"}]))
        self.assertTrue(gpl_sources.problems([{**GOOD, "kind": "ftp"}]))
        self.assertTrue(gpl_sources.problems([{**GOOD, "licence": ""}]))
        self.assertTrue(gpl_sources.problems([GOOD, GOOD]))
        git = {"kind": "git", "name": "g", "version": "1", "url": "https://example.org/g.git", "commit": "b" * 39,
               "licence": "GPL-3.0-or-later", "why": "inside y"}
        self.assertTrue(gpl_sources.problems([git]))
        self.assertEqual(gpl_sources.problems([{**git, "commit": "b" * 40}]), [])

    def test_piper_version_must_follow_requirements(self):
        piper = {"kind": "pypi", "name": "piper-tts", "version": "1.9.2", "sha256": "c" * 64, "licence": "GPL-3.0-or-later",
                 "why": "Piper"}
        self.assertEqual(gpl_sources.problems([piper], "piper-tts==1.9.2\n"), [])
        self.assertTrue(gpl_sources.problems([piper], "piper-tts==1.9.3\n"))
        self.assertTrue(gpl_sources.problems([GOOD], "piper-tts==1.9.2\n"))

    def test_file_names(self):
        self.assertEqual(gpl_sources.file_name(GOOD), "source-x-1.tar.gz")
        self.assertEqual(gpl_sources.file_name({**GOOD, "url": "https://example.org/x-1.tar.xz"}), "source-x-1.tar.xz")
        self.assertEqual(gpl_sources.file_name({"kind": "git", "name": "g", "version": "2"}), "source-g-2.tar.gz")


class GitArchive(unittest.TestCase):
    def test_same_commit_same_bytes_and_a_wrong_commit_stops(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            repo.mkdir()
            git = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.org", *a], cwd=repo,  # noqa: E731
                                            check=True, capture_output=True, text=True).stdout.strip()
            git("init", "-q")
            (repo / "a.txt").write_text("one\n", encoding="utf-8")
            git("add", "a.txt")
            git("commit", "-q", "-m", "one")
            commit = git("rev-parse", "HEAD")
            first, second = Path(tmp) / "1.tar.gz", Path(tmp) / "2.tar.gz"
            gpl_sources.git_archive(str(repo), commit, "g-1", first)
            gpl_sources.git_archive(str(repo), commit, "g-1", second)
            self.assertEqual(first.read_bytes(), second.read_bytes())
            self.assertTrue(gpl_sources.tarfile.is_tarfile(first))
            with self.assertRaises(subprocess.CalledProcessError):
                gpl_sources.git_archive(str(repo), "0" * 40, "g-1", Path(tmp) / "3.tar.gz")


if __name__ == "__main__":
    unittest.main()
