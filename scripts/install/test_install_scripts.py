#!/usr/bin/env python3
"""Tests for the terminal installers in scripts/install (no Pester, no network, no Mac needed).

    python3 scripts/install/test_install_scripts.py        (from the repository root; exit 1 when a test fails)

install.ps1 (Windows):
  * static rules: ASCII only (Windows PowerShell 5.1 reads files without BOM as ANSI), the checks it must make
    (SHA-256, Authenticode status, signer, issuer), silent per-user install, and nothing that weakens security
  * syntax: parsed with pwsh when pwsh is installed (skipped otherwise; the workflow install-scripts.yml parses and
    runs it on Windows with Windows PowerShell 5.1 and PowerShell 7)
install.sh (macOS):
  * static rules: ASCII, POSIX sh syntax (sh -n, dash -n, bash -n), never xattr/sudo/Gatekeeper switches
  * behaviour: the whole flow runs against fake curl/uname/hdiutil/codesign/spctl/ditto (tests/fake tools on PATH):
    install, --no-run, wrong checksum, bad signature, wrong signer, not notarized, SHA256SUMS vs GitHub digest,
    "coming soon" without a Mac file, universal file for Intel, a folder that is not writable.
"""
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
import textwrap
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PS1 = os.path.join(HERE, "install.ps1")
SH = os.path.join(HERE, "install.sh")


def read(path):
    with open(path, "rb") as f:
        return f.read()


class StaticPs1(unittest.TestCase):
    def setUp(self):
        self.raw = read(PS1)
        self.text = self.raw.decode("ascii")

    def test_ascii_only(self):
        self.assertTrue(all(b < 128 for b in self.raw), "install.ps1 must be ASCII (umlauts as \\u escapes)")

    def test_verifies_before_running(self):
        t = self.text
        for needle in ["Get-FileHash -LiteralPath $path -Algorithm $alg -ErrorAction Stop", "certutil.exe') -hashfile $path $alg", "$got = Hash $file 'SHA256'", "Get-AuthenticodeSignature",
                       "-ne 'Valid'", "Christian Stark", "Certum", "releases/latest", "SHA256SUMS", "digest", "latest.yml",
                       "(Base64Hex $sha512) -ne (Hash $file 'SHA512')",
                       "$KnownKeyPins -notcontains (KeyPin $sig.SignerCertificate)", "PublicKey.EncodedKeyValue.RawData"]:
            self.assertIn(needle, t)
        # the installer runs only after both checks, and only once
        self.assertEqual(t.count("Start-Process -FilePath $file"), 1)
        run = t.index("Start-Process -FilePath $file")
        self.assertLess(t.index("$got = Hash $file 'SHA256'"), run)
        self.assertLess(t.index("Get-AuthenticodeSignature -LiteralPath $file"), run)
        self.assertLess(t.index("if ($NoRun)"), run)

    def test_constrained_language_mode(self):
        # App Control / AppLocker PCs run PowerShell in Constrained Language Mode: there only a few .NET types may be
        # called. [regex] is one of them; the TLS line is inside try/catch and only adds TLS 1.2 where it is allowed.
        code = "\n".join(l for l in self.text.splitlines() if not l.lstrip().startswith("#"))
        allowed = {"regex", "Net.ServicePointManager", "Net.SecurityProtocolType"}
        for typ in re.findall(r"\[([A-Za-z][\w.]*)\]::", code):
            self.assertIn(typ, allowed, "a .NET call that Constrained Language Mode refuses: [%s]::" % typ)
        tls = [l for l in code.splitlines() if "ServicePointManager" in l]
        self.assertEqual(len(tls), 1)
        self.assertIn("try {\n" + tls[0] + "\n    } catch { }", code)
        for blocked in ["::new(", "GetPublicKey()", "[Convert]", "[Text.Encoding]", "[IO.Path]",
                        "[math]", "[Environment]", "New-Object"]:
            self.assertNotIn(blocked, code)
        # an error of PowerShell itself in that mode ends with a pointer to the signed installer
        self.assertIn("LanguageMode -ne 'FullLanguage'", code)
        self.assertIn("https://starkllm.com/download instead", code)
        # Get-FileHash first; certutil only when it is refused, and a refused certutil also points to the download page
        hash_fn = code[code.index("function Hash("):code.index("function KeyPin(")]
        self.assertLess(hash_fn.index("Get-FileHash"), hash_fn.index("certutil.exe"))
        self.assertIn("+ $useSetup)", hash_fn)

    def test_silent_per_user(self):
        self.assertIn("'/S', '/currentuser'", self.text)
        self.assertNotRegex(self.text, r"(?i)-Verb\s+RunAs")  # no elevation
        self.assertNotIn("/allusers", self.text)

    def test_https_only(self):
        for url in re.findall(r"[a-z]+://[^\s'\"`)]+", self.text):
            self.assertTrue(url.startswith("https://"), url)

    def test_never_weakens_security(self):
        forbidden = [r"Set-ExecutionPolicy", r"Unblock-File", r"Set-MpPreference", r"Add-MpPreference",
                     r"SmartScreenEnabled", r"EnableSmartScreen", r"ServerCertificateValidationCallback",
                     r"SkipCertificateCheck", r"Import-Certificate", r"Cert:\\", r"Zone\.Identifier",
                     r"-ExecutionPolicy\s+Bypass"]
        for pattern in forbidden:
            self.assertNotRegex(self.text, pattern)

    def test_no_bare_exit(self):
        # "irm | iex" runs in the user's session: an exit there would close their PowerShell window
        exits = [l for l in self.text.splitlines() if re.search(r"\bexit\b", l) and not l.lstrip().startswith("#")]
        self.assertEqual(len(exits), 1, exits)
        self.assertIn("ExternalScript", exits[0])

    def test_options(self):
        for opt in ["[string]$Version", "[switch]$NoRun", "[switch]$Quiet", "STARKLLM_VERSION", "STARKLLM_NORUN"]:
            self.assertIn(opt, self.text)

    @unittest.skipUnless(shutil.which("pwsh"), "pwsh not installed (the Windows workflow parses it)")
    def test_parses_in_pwsh(self):
        cmd = ("$e=$null; [void][System.Management.Automation.Language.Parser]::ParseFile('%s',[ref]$null,[ref]$e); "
               "if ($e.Count) { $e | ForEach-Object { $_.ToString() }; exit 1 }" % PS1.replace("'", "''"))
        r = subprocess.run(["pwsh", "-NoProfile", "-Command", cmd], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class StaticSh(unittest.TestCase):
    def setUp(self):
        self.raw = read(SH)
        self.text = self.raw.decode("ascii")

    def test_ascii_only(self):
        self.assertTrue(all(b < 128 for b in self.raw))

    def test_syntax(self):
        for shell in ["sh", "dash", "bash", "zsh"]:
            if shutil.which(shell):
                r = subprocess.run([shell, "-n", SH], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, f"{shell}: {r.stderr}")

    def test_never_bypasses_gatekeeper(self):
        code = "\n".join(l for l in self.text.splitlines() if not l.lstrip().startswith("#"))
        for pattern in [r"\bxattr\b", r"\bsudo\s", r"master-disable", r"global-disable", r"--add\b",
                        r"com\.apple\.quarantine", r"--insecure", r"\bcurl\b[^\n]*\s-k\b"]:
            self.assertNotRegex(code, pattern)
        for needle in ["codesign --verify --deep --strict", "spctl --assess", "Notarized Developer ID", "--proto '=https'"]:
            self.assertIn(needle, code)


# --- install.sh against fake macOS tools ------------------------------------------------------------------------------

FAKE_CURL = r'''#!/bin/sh
# fake curl: serves $FAKE_ROOT/<last path part of the URL>; api.github.com -> release.json
out=""; code=""; url=""
while [ $# -gt 0 ]; do
  case "$1" in
    -o) out="$2"; shift 2 ;;
    -w) code="$2"; shift 2 ;;
    -A|-H|--proto) shift 2 ;;
    -*) shift ;;
    *) url="$1"; shift ;;
  esac
done
echo "$url" >> "$FAKE_ROOT/curl.log"
case "$url" in
  https://api.github.com/*/releases/latest) src="$FAKE_ROOT/release.json" ;;
  https://api.github.com/*/releases/tags/*) src="$FAKE_ROOT/release-${url##*/}.json" ;;
  https://github.com/*) src="$FAKE_ROOT/files/${url##*/}" ;;
  *) echo "fake curl: unexpected $url" >&2; exit 7 ;;
esac
if [ ! -f "$src" ]; then
  [ -n "$code" ] && { : > "$out"; printf 404; exit 0; }
  exit 22
fi
cp "$src" "$out"
[ -n "$code" ] && printf 200
exit 0
'''

FAKE_TOOLS = {
    "curl": FAKE_CURL,
    "uname": '#!/bin/sh\ncase "$1" in -s) echo Darwin ;; -m) echo "${FAKE_ARCH:-arm64}" ;; *) echo Darwin ;; esac\n',
    "sysctl": "#!/bin/sh\necho 0\n",
    "sw_vers": "#!/bin/sh\necho \"${FAKE_MACOS:-15.5}\"\n",
    "pgrep": "#!/bin/sh\nexit 1\n",
    "hdiutil": textwrap.dedent('''\
        #!/bin/sh
        if [ "$1" = attach ]; then
          while [ $# -gt 0 ]; do [ "$1" = -mountpoint ] && mp="$2"; shift; done
          mkdir -p "$mp" && cp -R "$FAKE_ROOT/app/StarkLLM.app" "$mp/"
        fi
        exit 0
        '''),
    "codesign": textwrap.dedent('''\
        #!/bin/sh
        case "$1" in
          --verify) [ "${FAKE_CODESIGN:-ok}" = ok ] ;;
          -dv) printf 'Executable=x\\nAuthority=Developer ID Application: %s (%s)\\nAuthority=Developer ID Certification Authority\\nTeamIdentifier=%s\\n' "${FAKE_SIGNER:-Christian Stark}" "${FAKE_TEAM:-BNZAX6P33N}" "${FAKE_TEAM:-BNZAX6P33N}" >&2 ;;
        esac
        '''),
    "spctl": textwrap.dedent('''\
        #!/bin/sh
        case "${FAKE_SPCTL:-ok}" in
          ok) printf '%s: accepted\\nsource=Notarized Developer ID\\n' "$5" >&2 ;;
          unnotarized) case "$*" in *execute*) printf 'x: accepted\\nsource=Developer ID\\n' >&2 ;; *) printf 'x: accepted\\nsource=Notarized Developer ID\\n' >&2 ;; esac ;;
          *) printf 'x: rejected\\n' >&2; exit 3 ;;
        esac
        '''),
    "ditto": '#!/bin/sh\nif [ "$1" = -x ]; then exit 1; fi\ncp -R "$1" "$2"\n',
}


class ShFlow(unittest.TestCase):
    VER = "9.8.7"

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="starkllm-sh-test-")
        self.bin = os.path.join(self.root, "bin")
        os.makedirs(self.bin)
        os.makedirs(os.path.join(self.root, "files"))
        os.makedirs(os.path.join(self.root, "app", "StarkLLM.app", "Contents"))
        for name, body in FAKE_TOOLS.items():
            p = os.path.join(self.bin, name)
            with open(p, "w") as f:
                f.write(body)
            os.chmod(p, os.stat(p).st_mode | stat.S_IEXEC)
        self.dest = os.path.join(self.root, "Applications")

    def tearDown(self):
        os.chmod(self.root, 0o755)
        if os.path.isdir(self.dest):
            os.chmod(self.dest, 0o755)
        shutil.rmtree(self.root, ignore_errors=True)

    def release(self, names=("mac-arm64.dmg",), digest_ok=True, sums=None, tag=None, file="release.json"):
        assets = []
        for suffix in names:
            name = f"StarkLLM-v{self.VER}-{suffix}"
            data = f"fake {name}\n".encode()
            with open(os.path.join(self.root, "files", name), "wb") as f:
                f.write(data)
            digest = hashlib.sha256(data if digest_ok else b"other").hexdigest()
            assets.append({"name": name, "size": len(data), "digest": f"sha256:{digest}",
                           "browser_download_url": f"https://github.com/StarkChristian/StarkLLM/releases/download/v{self.VER}/{name}"})
        if sums is not None:
            with open(os.path.join(self.root, "files", "SHA256SUMS"), "w") as f:
                f.write(sums)
            assets.append({"name": "SHA256SUMS", "size": len(sums), "digest": None,
                           "browser_download_url": f"https://github.com/StarkChristian/StarkLLM/releases/download/v{self.VER}/SHA256SUMS"})
        with open(os.path.join(self.root, file), "w") as f:
            json.dump({"tag_name": tag or f"v{self.VER}", "prerelease": False, "assets": assets}, f)

    def run_sh(self, *args, **env):
        e = {"PATH": self.bin + os.pathsep + os.environ["PATH"], "FAKE_ROOT": self.root, "TMPDIR": self.root,
             "HOME": self.root}
        e.update(env)
        return subprocess.run(["sh", SH, "--dir", self.dest, *args], capture_output=True, text=True, env=e)

    def installed(self):
        return os.path.isdir(os.path.join(self.dest, "StarkLLM.app"))

    def test_install(self):
        self.release()
        r = self.run_sh()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("[ok] SHA-256", r.stdout)
        self.assertIn("Signature valid: Developer ID Application: Christian Stark", r.stdout)
        self.assertIn("notarized", r.stdout)
        self.assertIn(f"StarkLLM {self.VER} is installed", r.stdout)
        self.assertTrue(self.installed())
        self.assertFalse(os.path.exists(os.path.join(self.dest, ".StarkLLM.app.installing")))

    def test_no_run_only_verifies(self):
        self.release()
        r = self.run_sh("--no-run")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Verified file:", r.stdout)
        self.assertFalse(self.installed())

    def test_checksum_mismatch(self):
        self.release(digest_ok=False)
        r = self.run_sh()
        self.assertEqual(r.returncode, 1)
        self.assertIn("SHA-256 mismatch", r.stderr)
        self.assertFalse(self.installed())

    def test_bad_signature(self):
        self.release()
        r = self.run_sh(FAKE_CODESIGN="bad")
        self.assertEqual(r.returncode, 1)
        self.assertIn("code signature of StarkLLM.app is not valid", r.stderr)
        self.assertFalse(self.installed())

    def test_wrong_signer(self):
        self.release()
        r = self.run_sh(FAKE_SIGNER="Someone Else")
        self.assertEqual(r.returncode, 1)
        self.assertIn("not signed with the Developer ID of Christian Stark", r.stderr)
        self.assertFalse(self.installed())

    def test_not_notarized(self):
        self.release()
        r = self.run_sh(FAKE_SPCTL="unnotarized")
        self.assertEqual(r.returncode, 1)
        self.assertIn("not accept StarkLLM.app as notarized", r.stderr)
        self.assertFalse(self.installed())

    def test_dmg_rejected(self):
        self.release()
        r = self.run_sh(FAKE_SPCTL="rejected")
        self.assertEqual(r.returncode, 1)
        self.assertIn("does not accept the disk image", r.stderr)

    def test_sha256sums_used_and_must_agree(self):
        name = f"StarkLLM-v{self.VER}-mac-arm64.dmg"
        good = hashlib.sha256(f"fake {name}\n".encode()).hexdigest()
        self.release(sums=f"{good}  {name}\n")
        r = self.run_sh()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("(SHA256SUMS)", r.stdout)
        self.release(sums=f"{'0' * 64}  {name}\n")
        r = self.run_sh()
        self.assertEqual(r.returncode, 1)
        self.assertIn("disagree", r.stderr)

    def test_coming_soon(self):
        self.release(names=("Setup.exe",))
        r = self.run_sh()
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("The Mac version of StarkLLM is coming soon", r.stdout)
        with open(os.path.join(self.root, "curl.log")) as f:
            self.assertEqual(len(f.read().splitlines()), 1)  # nothing downloaded besides the release information

    def test_intel_uses_universal(self):
        self.release(names=("mac-arm64.dmg", "mac-universal.dmg"))
        r = self.run_sh("--no-run", FAKE_ARCH="x86_64")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("mac-universal.dmg", r.stdout)

    def test_intel_is_told_that_the_app_needs_apple_silicon(self):
        self.release()
        r = self.run_sh(FAKE_ARCH="x86_64")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("needs Apple silicon", r.stderr)
        self.assertNotIn("coming soon", r.stdout)

    def test_older_macos_is_refused(self):
        self.release()
        r = self.run_sh(FAKE_MACOS="14.7")
        self.assertEqual(r.returncode, 1)
        self.assertIn("needs macOS 15 or newer", r.stderr)
        self.assertFalse(self.installed())

    def test_another_team_is_refused(self):
        self.release()
        r = self.run_sh(FAKE_TEAM="ABCDE12345")
        self.assertEqual(r.returncode, 1)
        self.assertFalse(self.installed())

    def test_version_option(self):
        self.release(file=f"release-v{self.VER}.json")
        r = self.run_sh("--no-run", "--version", self.VER)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r = self.run_sh("--version", "1.2.3")
        self.assertEqual(r.returncode, 1)
        self.assertIn("v1.2.3 was not found", r.stderr)
        r = self.run_sh("--version", "abc")
        self.assertEqual(r.returncode, 1)
        self.assertIn("must look like", r.stderr)

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root can write everywhere")
    def test_not_writable_no_sudo(self):
        self.release()
        os.makedirs(self.dest)
        os.chmod(self.dest, 0o555)
        r = self.run_sh()
        self.assertEqual(r.returncode, 1)
        self.assertIn("is not writable", r.stderr)
        self.assertIn('--dir "$HOME/Applications"', r.stderr)

    def test_not_macos(self):
        os.remove(os.path.join(self.bin, "uname"))
        if os.uname().sysname == "Darwin":
            self.skipTest("running on a Mac")
        r = self.run_sh()
        self.assertEqual(r.returncode, 1)
        self.assertIn("irm https://starkllm.com/install.ps1 | iex", r.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
