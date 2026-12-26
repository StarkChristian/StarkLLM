#!/usr/bin/env python3
"""Tests for scripts/release/pr_rules.py (no network).

    python3 scripts/release/test_pr_rules.py        (from the repository root; exit 1 when a test fails)
"""
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import pr_rules  # noqa: E402

PATTERNS = pr_rules.load_patterns(pr_rules.PATHS_FILE.read_text(encoding="utf-8"))
TRAILER = "Co-" + "Authored-By: Someone <a@b.c>"
CREDIT = "Generated " + "with a tool"
SKIP = "[skip" + " ci]"
WIDE = "".join(chr(ord(c) + 0xFEE0) if c != " " else "\u3000" for c in "Generated with") + " a tool"  # full-width


def check(commits=(("a" * 40, "Fix the date line"),), title="Fix", body="Why: ...", files=("frontend/src/App.jsx",),
          labels=()):
    return pr_rules.problems(list(commits), title, body, None if files is None else list(files), set(labels),
                             PATTERNS)


class Messages(unittest.TestCase):
    def test_clean_pull_request_passes(self):
        self.assertEqual(check(), [])

    def test_trailer_in_a_commit_fails(self):
        found = check(commits=[("a" * 40, "ok"), ("b" * 40, "Fix\n\n" + TRAILER.lower())])
        self.assertEqual(len(found), 1)
        self.assertIn("commit bbbbbbbbb", found[0])

    def test_credit_line_in_title_or_description_fails(self):
        self.assertIn("the title", check(title=CREDIT.upper())[0])
        self.assertIn("the description", check(body="text\n" + CREDIT)[0])

    def test_skip_markers_fail(self):
        self.assertTrue(check(commits=[("c" * 40, "docs " + SKIP)]))
        self.assertTrue(check(title="x [CI" + " SKIP]"))
        self.assertTrue(check(body="skip-checks" + ": true"))

    def test_similar_words_pass(self):
        self.assertEqual(check(body="the generated letter, with a date; skip the CI wait"), [])
        self.assertEqual(check(body="embeddings regenerated within the engine; co-author of the plan"), [])

    def test_disguised_forms_fail(self):
        for text in ("Co\u200b-Authored-By: x", "co authored by x", "co\u2013authored\u2013by x", WIDE, "generated\n  with x",
                     "[ skip  ci ]", "skip-checks:true", "SKIP-CHECKS :  TRUE", "[no\u00a0ci]"):
            self.assertTrue(check(body=text), repr(text))

    def test_empty_description_passes(self):
        self.assertEqual(check(body=None), [])

    def test_too_many_commits_fails(self):
        many = [(f"{i:040d}", "ok") for i in range(pr_rules.MAX_COMMITS)]
        self.assertTrue(any("commits" in p for p in check(commits=many)))


class SecondReview(unittest.TestCase):
    def test_listed_paths_need_the_label(self):
        for path in ("desktop/native-confirm.js", "desktop/webtask-core.js", "desktop/n8n-oauth.js", "desktop/mcp.js",
                     "desktop/phonelink.js", "desktop/data-key.js", "desktop/local-session.js", "desktop/updates.js",
                     "desktop/preload.js", "desktop/main.js", "backend/app/core/app_auth.py",
                     "backend/app/core/crypto.py", "backend/app/services/vault.py",
                     "backend/app/services/untrusted.py", ".github/workflows/checks.yml",
                     "scripts/release/second-review-paths.txt", "scripts/release/pr_rules.py"):
            found = check(files=["README.md", path])
            self.assertEqual(len(found), 1, path)
            self.assertIn(path, found[0])
            self.assertIn(pr_rules.LABEL, found[0])
            self.assertEqual(check(files=[path], labels=[pr_rules.LABEL]), [], path)

    def test_other_paths_need_no_label(self):
        for path in ("frontend/src/App.jsx", "desktop/models.js", "backend/app/services/date_check.py",
                     "backend/tests/test_vault.py", "docs/RULES.md", "mobile/android/app/build.gradle"):
            self.assertEqual(check(files=[path]), [], path)

    def test_paths_match_in_any_case(self):
        self.assertTrue(check(files=["Desktop/Main.JS"]))

    def test_every_pattern_matches_a_file(self):
        root = os.path.dirname(os.path.dirname(HERE))
        try:
            out = subprocess.run(["git", "-C", root, "ls-files"], check=True, capture_output=True, text=True).stdout
        except (OSError, subprocess.CalledProcessError):
            self.skipTest("not in a git checkout")
        tracked = out.splitlines()
        for pattern in PATTERNS:
            self.assertTrue(pr_rules.sensitive(tracked, [pattern]), f"{pattern} matches no file of the repository")

    def test_unknown_file_list_needs_the_label(self):
        self.assertTrue(check(files=None))
        self.assertEqual(check(files=None, labels=[pr_rules.LABEL]), [])

    def test_label_does_not_excuse_messages(self):
        self.assertTrue(check(title=CREDIT, labels=[pr_rules.LABEL]))

    def test_patterns_file_has_comments_and_patterns(self):
        self.assertIn(".github/workflows/**", PATTERNS)
        self.assertFalse(any(p.startswith("#") for p in PATTERNS))


if __name__ == "__main__":
    unittest.main(verbosity=1)
