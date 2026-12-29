#!/usr/bin/env python3
"""Tests for the terminal packaging, without network, Windows or a Mac.

    python3 packaging/test_packaging.py        (PyYAML is needed for the workflow tests)

* packaging/homebrew/update.py: the cask written from a release, and every reason to write none
* the two release workflows (.github/workflows/winget-submit.yml, homebrew-tap.yml): they do nothing without their
  secret, never for a draft or pre-release, and the token is on no command line
* the winget manifests in the repository: one version, with an English and a German text
"""
import importlib.util
import os
import re
import unittest

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
spec = importlib.util.spec_from_file_location("cask_update", os.path.join(HERE, "homebrew", "update.py"))
cask = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cask)

SHA = "ab" * 32
V = "2.9.0"


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


def release(version=V, sha=SHA, mac=True, sums=True, **extra):
    base = f"https://github.com/StarkChristian/StarkLLM/releases/download/v{version}/"
    assets = [{"name": f"StarkLLM-v{version}-Setup.exe", "browser_download_url": base + f"StarkLLM-v{version}-Setup.exe",
               "digest": "sha256:" + "cd" * 32}]
    if mac:
        name = cask.dmg_name(version)
        assets.append({"name": name, "browser_download_url": base + name, "digest": f"sha256:{sha}"})
    if sums:
        assets.append({"name": "SHA256SUMS", "browser_download_url": base + "SHA256SUMS"})
    return {"tag_name": f"v{version}", "draft": False, "prerelease": False, "assets": assets, **extra}


def sums(sha=SHA, version=V):
    text = f"{'cd' * 32}  StarkLLM-v{version}-Setup.exe\n{sha} *{cask.dmg_name(version)}\n"
    return lambda url: text.encode()


class CaskFromRelease(unittest.TestCase):
    def test_sha_of_the_dmg(self):
        self.assertEqual(cask.sha_from_release(release(), V, read=sums()), SHA)

    def test_no_mac_file_is_its_own_case(self):
        with self.assertRaises(cask.NoMacFile):
            cask.sha_from_release(release(mac=False), V, read=sums())

    def test_draft_and_prerelease_are_refused(self):
        for key in ("draft", "prerelease"):
            with self.assertRaisesRegex(ValueError, "final releases only"):
                cask.sha_from_release(release(**{key: True}), V, read=sums())

    def test_another_tag_is_refused(self):
        with self.assertRaisesRegex(ValueError, "not v2.9.1"):
            cask.sha_from_release(release(), "2.9.1", read=sums())

    def test_sha256sums_must_agree(self):
        with self.assertRaisesRegex(ValueError, "disagree"):
            cask.sha_from_release(release(), V, read=sums(sha="ef" * 32))

    def test_sha256sums_must_list_the_dmg(self):
        with self.assertRaisesRegex(ValueError, "disagree"):
            cask.sha_from_release(release(), V, read=lambda url: b"")
        with self.assertRaisesRegex(ValueError, "no SHA256SUMS"):
            cask.sha_from_release(release(sums=False), V, read=sums())

    def test_no_digest_or_a_foreign_address(self):
        r = release()
        r["assets"][1]["digest"] = None
        with self.assertRaisesRegex(ValueError, "no SHA-256 digest"):
            cask.sha_from_release(r, V, read=sums())
        r = release()
        r["assets"][1]["browser_download_url"] = "https://example.com/" + cask.dmg_name(V)
        with self.assertRaisesRegex(ValueError, "unexpected download address"):
            cask.sha_from_release(r, V, read=sums())


class CaskText(unittest.TestCase):
    template = read("packaging", "homebrew", "starkllm.rb")

    def test_template_is_a_valid_placeholder(self):
        self.assertEqual(cask.check(self.template, released=False), [])
        self.assertIn("version or sha256 is still the placeholder of the template", cask.check(self.template))

    def test_render_sets_version_and_sha_only(self):
        text = cask.render(self.template, V, SHA)
        self.assertEqual(cask.check(text), [])
        self.assertIn(f'  version "{V}"\n  sha256 "{SHA}"\n', text)
        self.assertNotIn("0" * 64, text)
        body = lambda t: t[t.index('cask "starkllm" do'):]
        changed = [(a, b) for a, b in zip(body(self.template).splitlines(), body(text).splitlines()) if a != b]
        self.assertEqual(len(changed), 2)

    def test_render_refuses_bad_values(self):
        for version, sha in (("2.9", SHA), ("2.9.0-beta.1", SHA), (V, SHA.upper()), (V, "0" * 64), (V, "ab")):
            with self.assertRaises(ValueError):
                cask.render(self.template, version, sha)
        with self.assertRaises(ValueError):
            cask.render(self.template + '\n  version "1.0.0"\n', V, SHA)

    def test_check_names_what_is_wrong(self):
        good = cask.render(self.template, V, SHA)
        for change, word in (
            (lambda t: t.replace("mac-arm64.dmg", "mac-x64.dmg"), "url"),
            (lambda t: t.replace("https://github.com/StarkChristian/StarkLLM/releases", "https://example.com/x"), "url"),
            (lambda t: t.replace("  depends_on arch: :arm64\n", ""), "depends_on arch"),
            (lambda t: t.replace('">= :sequoia"', '">= :monterey"'), "sequoia"),
            (lambda t: t.replace('  app "StarkLLM.app"', '  auto_updates true\n  app "StarkLLM.app"'), "auto_updates"),
            (lambda t: t.replace('  app "StarkLLM.app"', '  app "StarkLLM.app"\n  postflight do\n  end'), "no scripts"),
            (lambda t: t.replace("https://starkllm.com/", "http://starkllm.com/"), "https only"),
        ):
            problems = cask.check(change(good))
            self.assertTrue(any(word in p for p in problems), (word, problems))

    def test_cask_matches_the_mac_build(self):
        # desktop/package.json decides the file name, the processor and the oldest macOS
        import json
        mac = json.loads(read("desktop", "package.json"))["build"]["mac"]
        self.assertEqual(mac["artifactName"], "StarkLLM-v${version}-mac-${arch}.${ext}")
        self.assertEqual({(t["target"], tuple(t["arch"])) for t in mac["target"]} & {("dmg", ("arm64",))}, {("dmg", ("arm64",))})
        self.assertEqual(mac["minimumSystemVersion"], "15.0")  # macOS 15 is Sequoia


class ReleaseWorkflows(unittest.TestCase):
    cases = (("winget-submit.yml", "WINGET_TOKEN"), ("homebrew-tap.yml", "HOMEBREW_TAP_TOKEN"))

    def load(self, name):
        text = read(".github", "workflows", name)
        return text, yaml.safe_load(text)

    def test_only_after_a_published_release_or_by_hand(self):
        for name, _ in self.cases:
            _, wf = self.load(name)
            on = wf[True]  # YAML reads the key "on" as true
            self.assertEqual(set(on), {"release", "workflow_dispatch"}, name)
            self.assertEqual(on["release"], {"types": ["published"]}, name)
            self.assertEqual(wf["permissions"], {"contents": "read"}, name)

    def test_gate_is_first_and_stops_without_the_secret(self):
        for name, secret in self.cases:
            _, wf = self.load(name)
            first_job = next(iter(wf["jobs"].values()))
            gate = first_job["steps"][0]
            self.assertEqual(gate["id"], "gate", name)
            self.assertEqual(gate["env"]["HAS_TOKEN"], "${{ secrets.%s != '' }}" % secret, name)
            run = gate["run"]
            self.assertTrue(run.startswith('echo "go=false" >> "$GITHUB_OUTPUT"\n'), name)
            # go=true is written once, at the very end, after the three ways out
            self.assertEqual(run.count("go=true"), 1, name)
            end = run.rindex("go=true")
            for way_out in ('"$PRERELEASE" = true ] || [ "$DRAFT" = true ]', "'^[0-9]+\\.[0-9]+\\.[0-9]+$'", '"$HAS_TOKEN" != true'):
                at = run.index(way_out)
                self.assertLess(at, end, (name, way_out))
                self.assertIn("exit 0", run[at:end], (name, way_out))
            # every later step of the job waits for the gate
            for step in first_job["steps"][1:]:
                self.assertRegex(step.get("if", ""), r"^steps\.(gate|cask)\.outputs\.go == 'true'$", (name, step))

    def test_later_jobs_wait_for_the_gate(self):
        _, wf = self.load("winget-submit.yml")
        self.assertEqual(wf["jobs"]["submit"]["needs"], "manifests")
        self.assertEqual(wf["jobs"]["submit"]["if"], "needs.manifests.outputs.go == 'true'")
        _, wf = self.load("homebrew-tap.yml")
        self.assertEqual(list(wf["jobs"]), ["cask"])
        self.assertEqual(wf["jobs"]["cask"]["steps"][-1]["if"], "steps.cask.outputs.go == 'true'")

    def test_token_only_in_env_of_one_step(self):
        for name, secret in self.cases:
            text, wf = self.load(name)
            uses = re.findall(r"\$\{\{\s*secrets\.(\w+)([^}]*)\}\}", text)
            self.assertEqual(sorted(u[0] for u in uses), [secret, secret], name)
            holders = [s for job in wf["jobs"].values() for s in job["steps"]
                       if any(v == "${{ secrets.%s }}" % secret for v in (s.get("env") or {}).values())]
            self.assertEqual(len(holders), 1, name)
            for job in wf["jobs"].values():
                for s in job["steps"]:
                    self.assertNotIn("secrets.", s.get("run", ""), name)
                    self.assertNotIn("--token", s.get("run", ""), name)

    def test_actions_are_pinned(self):
        for name in ("winget-submit.yml", "homebrew-tap.yml", "packaging.yml"):
            _, wf = self.load(name)
            for job in wf["jobs"].values():
                for s in job["steps"]:
                    if "uses" in s:
                        self.assertRegex(s["uses"], r"^actions/[a-z-]+@[0-9a-f]{40}$", name)

    def test_wingetcreate_is_checked_before_it_runs(self):
        _, wf = self.load("winget-submit.yml")
        steps = wf["jobs"]["submit"]["steps"]
        get = next(s for s in steps if "aka.ms/wingetcreate" in s.get("run", ""))
        self.assertIn("Get-AuthenticodeSignature", get["run"])
        self.assertIn("O=Microsoft Corporation", get["run"])
        self.assertLess(get["run"].index("throw"), get["run"].index("wingetcreate.exe --version"))
        self.assertLess(steps.index(get), next(i for i, s in enumerate(steps) if "wingetcreate.exe submit" in s.get("run", "")))


class WingetManifests(unittest.TestCase):
    base = os.path.join(ROOT, "packaging", "winget", "manifests", "s", "StarkChristian", "StarkLLM")

    def test_one_version_with_english_and_german(self):
        versions = sorted(os.listdir(self.base))
        self.assertEqual(len(versions), 1, versions)
        v = versions[0]
        pkg = "StarkChristian.StarkLLM"
        self.assertEqual(sorted(os.listdir(os.path.join(self.base, v))),
                         [f"{pkg}.installer.yaml", f"{pkg}.locale.de-DE.yaml", f"{pkg}.locale.en-US.yaml", f"{pkg}.yaml"])
        de = yaml.safe_load(read("packaging", "winget", "manifests", "s", "StarkChristian", "StarkLLM", v, f"{pkg}.locale.de-DE.yaml"))
        self.assertEqual((de["ManifestType"], de["PackageLocale"], de["PackageVersion"]), ("locale", "de-DE", v))
        self.assertIn("f\u00fcr", de["ShortDescription"])
        inst = read("packaging", "winget", "manifests", "s", "StarkChristian", "StarkLLM", v, f"{pkg}.installer.yaml")
        self.assertIn("Scope: user\n", inst)
        self.assertIn("  Silent: /S /currentuser\n", inst)
        self.assertIn(f"/download/v{v}/StarkLLM-v{v}-Setup.exe\n", inst)

    def test_update_script_stays_ascii(self):
        # German letters are \u escapes in the script; the manifest it writes has the real letters
        self.assertTrue(read("packaging", "winget", "update.sh").isascii())


if __name__ == "__main__":
    unittest.main(verbosity=1)
