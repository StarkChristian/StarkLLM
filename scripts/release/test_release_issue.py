#!/usr/bin/env python3
"""Tests for scripts/release/release_issue.py (the release issue template is made from RELEASE_CHECKLIST.md).

    python3 scripts/release/test_release_issue.py        (from the repository root; exit 1 when a test fails)
"""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import release_issue  # noqa: E402

CHECKLIST = """# Release checklist

Intro text.

## Test builds

A paragraph without boxes.

## Before

- [ ] First step.
- [ ] Second step, which is long and goes on
      to a second line.

Some note between.

## Texts

- [ ] Website pull request, covering:
  - the changelog;
  - the help pages.
"""


class Template(unittest.TestCase):
    def test_render(self):
        text = release_issue.render(CHECKLIST)
        self.assertTrue(text.startswith("---\nname: Release\n"))
        self.assertNotIn("Test builds", text)
        self.assertNotIn("Some note between", text)
        self.assertIn("## Before\n\n- [ ] First step.\n- [ ] Second step, which is long and goes on\n"
                      "      to a second line.\n", text)
        self.assertIn("## Texts\n\n- [ ] Website pull request, covering:\n  - the changelog;\n  - the help pages.\n", text)
        self.assertTrue(text.rstrip().endswith("merge commit of the release pull request."))
        self.assertLess(text.index("## Texts"), text.index("## Tag"))

    def test_every_checklist_box_is_in_the_template(self):
        checklist = (HERE.parents[1] / "RELEASE_CHECKLIST.md").read_text(encoding="utf-8")
        text = release_issue.render(checklist)
        for line in checklist.splitlines():
            if line.startswith("- [ ] "):
                self.assertIn(line.rstrip(), text)

    def test_repository_template_is_current(self):
        root = HERE.parents[1]
        checklist = (root / "RELEASE_CHECKLIST.md").read_text(encoding="utf-8")
        have = (root / release_issue.TEMPLATE).read_text(encoding="utf-8").replace("\r\n", "\n")
        self.assertEqual(have, release_issue.render(checklist),
                         "run python3 scripts/release/release_issue.py --write")


if __name__ == "__main__":
    unittest.main(verbosity=2)
