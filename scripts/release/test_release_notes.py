#!/usr/bin/env python3
"""Tests for scripts/release/release_notes.py (a section for every published version; the release text). No network.

    python3 scripts/release/test_release_notes.py        (from the repository root; exit 1 when a test fails)
"""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import release_notes as rn  # noqa: E402

NOTES = """# StarkLLM Release Notes

## Version 2.8.1 — Help on board

- **Help on board.** A tour.

**Update from 2.0.7 or later:** Settings.

## Version 2.8.0 — One privacy switch

- **One privacy switch.**

### Known

- A known thing.

## Version 2.0.0 — Standalone *(v2.0.0)*

- First.

## Before 2.0: the research beta

Old text.
"""


class Sections(unittest.TestCase):
    def test_parse(self):
        secs = rn.sections(NOTES)
        self.assertEqual([(v, t) for v, t, _ in secs],
                         [("2.8.1", "Help on board"), ("2.8.0", "One privacy switch"), ("2.0.0", "Standalone *(v2.0.0)*")])
        self.assertIn("### Known", secs[1][2])
        self.assertNotIn("Old text", secs[2][2])

    def test_body_and_title(self):
        body = rn.release_body(NOTES, "2.8.1")
        self.assertTrue(body.startswith("## Version 2.8.1 — Help on board\n\n- **Help on board.**"))
        self.assertIn("**Update from 2.0.7 or later:** Settings.", body)
        self.assertNotIn("2.8.0", body)
        self.assertTrue(body.endswith(rn.FOOTER))
        self.assertEqual(rn.release_title(NOTES, "2.8.1"), "StarkLLM 2.8.1 — Help on board")

    def test_body_of_unknown_version(self):
        with self.assertRaises(SystemExit):
            rn.release_body(NOTES, "9.9.9")


class Check(unittest.TestCase):
    def test_complete(self):
        self.assertEqual(rn.problems(NOTES, "2.8.1", ["2.8.1", "2.8.0", "2.0.0", "1.0.0-beta", "2.1.0"]), [])

    def test_current_version_missing(self):
        found = rn.problems(NOTES, "2.8.2", ["2.8.1"])
        self.assertEqual(len(found), 1)
        self.assertIn("2.8.2", found[0])

    def test_test_build_needs_no_section_yet(self):
        self.assertEqual(rn.problems(NOTES, "2.8.2-beta.1", ["2.8.2-beta.1"]), [])

    def test_tag_missing(self):
        found = rn.problems(NOTES, "2.8.1", ["2.8.1", "2.7.2", "2.7.1"])
        self.assertEqual(found, ["RELEASE_NOTES.md: no section for the tag v2.7.1",
                                 "RELEASE_NOTES.md: no section for the tag v2.7.2"])

    def test_duplicate_empty_and_order(self):
        text = NOTES.replace("## Version 2.0.0 — Standalone *(v2.0.0)*\n\n- First.\n",
                             "## Version 2.8.1 — Again\n\n## Version 2.8.5 — Later\n\n- x\n")
        found = " | ".join(rn.problems(text, "2.8.1", []))
        self.assertIn("2.8.1 has more than one section", found)
        self.assertIn("the section of 2.8.1 is empty", found)
        self.assertIn("comes before 2.8.5", found)

    def test_repository_notes(self):
        text = (HERE.parents[1] / "RELEASE_NOTES.md").read_text(encoding="utf-8")
        published = ["2.0.%d" % i for i in range(16)] + ["2.1.2", "2.2.1", "2.3.0", "2.4.0", "2.5.0", "2.6.0",
                                                         "2.6.1", "2.7.0", "2.7.1", "2.7.2", "2.8.0", "2.8.1"]
        self.assertEqual(rn.problems(text, "2.8.1", published), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
