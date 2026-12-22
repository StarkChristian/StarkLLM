#!/usr/bin/env python3
"""Tests for the release gate scripts in scripts/release (no network, no git history needed).

    python3 scripts/release/test_release_gate.py        (from the repository root; exit 1 when a test fails)
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import check_gate  # noqa: E402

GATE_OK = """name: Checks
on: [pull_request]
jobs:
  changes:
    runs-on: ubuntu-latest
  frontend:
    needs: changes
    runs-on: ubuntu-latest
  style:
    runs-on: ubuntu-latest
  gate:
    if: always()
    needs: [changes, frontend]
    runs-on: ubuntu-latest
"""


class Gate(unittest.TestCase):
    def test_complete_gate_passes(self):
        self.assertEqual(check_gate.problems(GATE_OK), [])

    def test_missing_job_is_reported(self):
        text = GATE_OK.replace("needs: [changes, frontend]", "needs: [changes]")
        self.assertEqual(len(check_gate.problems(text)), 1)
        self.assertIn("frontend", check_gate.problems(text)[0])

    def test_unknown_job_is_reported(self):
        text = GATE_OK.replace("needs: [changes, frontend]", "needs: [changes, frontend, nothing]")
        self.assertIn("nothing", check_gate.problems(text)[0])

    def test_gate_must_always_run(self):
        text = GATE_OK.replace("    if: always()\n", "")
        self.assertIn("always()", check_gate.problems(text)[0])

    def test_no_gate(self):
        self.assertEqual(check_gate.problems("jobs:\n  a:\n    runs-on: x\n"), ["checks.yml has no gate job"])

    def test_needs_as_list(self):
        block = ["    needs:", "      - a", "      - b", "    runs-on: x"]
        self.assertEqual(check_gate.needs_of(block), {"a", "b"})

    def test_repository_workflow(self):
        root = os.path.dirname(os.path.dirname(HERE))
        with open(os.path.join(root, ".github/workflows/checks.yml"), encoding="utf-8") as f:
            self.assertEqual(check_gate.problems(f.read()), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
