# Install StarkLLM from the terminal

StarkLLM is a normal app with a window. You can install it with one line in the terminal instead of downloading the
file by hand; after that you open it from the Start menu (Windows) or from Applications (Mac) as usual.

## Windows

Open **Terminal** or **PowerShell** and type:

```powershell
winget install StarkChristian.StarkLLM
```

- winget is part of Windows 10 and 11. It downloads the installer from our GitHub release, checks it, and installs
  StarkLLM for your user account. No administrator rights are needed.
- A newer version later: `winget upgrade StarkChristian.StarkLLM` (StarkLLM also offers updates inside the app).
- Remove it: `winget uninstall StarkChristian.StarkLLM`. Your documents and chats stay on the PC.

## Mac

You need a Mac with Apple silicon, macOS 15 or newer, and [Homebrew](https://brew.sh). Open **Terminal** and type:

```sh
brew install --cask starkchristian/tap/starkllm
```

- Homebrew downloads the app from our GitHub release, checks it, and puts it into Applications.
- A newer version later: `brew upgrade --cask starkllm`.
- Remove it: `brew uninstall --cask starkllm`. Add `--zap` to remove the settings and data of StarkLLM too.

## State (2.9.0)

2.9.0 is the first version with a Mac build. The two PowerShell and `curl` scripts work from 2.9.0. winget and
Homebrew come shortly after the release: winget needs Microsoft to accept our first submission, and the Homebrew
tap is created by the owner once (see the READMEs below).

| System | Command | Status |
|---|---|---|
| Windows 10/11 (x64) | `winget install StarkChristian.StarkLLM` | manifests for 2.8.5 in `packaging/winget`; submitted by `.github/workflows/winget-submit.yml` after each release once the secret `WINGET_TOKEN` exists; nothing submitted yet |
| Windows 10/11 (x64) | `irm https://starkllm.com/install.ps1 \| iex` (PowerShell) | works |
| macOS 15 or newer (Apple silicon) | `brew install --cask starkchristian/tap/starkllm` | cask in `packaging/homebrew`; written to the tap by `.github/workflows/homebrew-tap.yml` after each release with a Mac file once the secret `HOMEBREW_TAP_TOKEN` exists; tap not created yet |
| macOS 15 or newer (Apple silicon) | `curl -fsSL https://starkllm.com/install.sh \| sh` | from 2.9.0; for an older release it says "coming soon" |

What the owner has to do once for each: `packaging/winget/README.md` and `packaging/homebrew/README.md`.

The scripts live in `scripts/install/` (source of truth) and are copied to the website repository as `public/install.ps1`
and `public/install.sh`, so they are served at https://starkllm.com/install.ps1 and /install.sh. **Keep both copies
identical**; after changing a script here, copy it to the website and deploy (and purge the Cloudflare cache for the
two URLs).

## Windows: install.ps1

```powershell
irm https://starkllm.com/install.ps1 | iex
```

Safer, in two steps: download, read, then run. Running it as a script block needs no change of the execution policy:

```powershell
irm https://starkllm.com/install.ps1 -OutFile install.ps1
notepad install.ps1
& ([scriptblock]::Create((Get-Content -Raw .\install.ps1))) -NoRun     # download and verify only
& ([scriptblock]::Create((Get-Content -Raw .\install.ps1)))            # verify and install
```

Options: `-Version 2.6.1` (that release instead of the latest), `-NoRun` (download and verify, print the path of the
checked installer, install nothing), `-Quiet` (only errors and the result). With `irm | iex` options cannot be passed;
the environment works instead: `$env:STARKLLM_VERSION='2.6.1'; $env:STARKLLM_NORUN='1'; $env:STARKLLM_QUIET='1'`.

### What it checks, in this order

1. Windows, 64 bit; adds TLS 1.2 for Windows PowerShell 5.1 (adds, never removes a protocol).
2. Asks the GitHub API without a token for the latest stable release (`/releases/latest`: no drafts, no pre-releases)
   or the tag `v<version>`. The download address must start with
   `https://github.com/StarkChristian/StarkLLM/releases/download/v<version>/`.
3. The expected SHA-256 of `StarkLLM-v<version>-Setup.exe`: from `SHA256SUMS` of the release if there is one, and the
   SHA-256 digest GitHub computed for the uploaded file. If both exist they must agree; if neither exists, it stops.
4. Downloads over HTTPS into `%TEMP%\StarkLLM-install-<version>\`, checks the size, then the **SHA-256**, then the
   **SHA-512 from latest.yml** (written by the release tool from the signed installer, and what the in-app updater
   checks).
5. **Authenticode** (`Get-AuthenticodeSignature`): status `Valid` (an intact file, a certificate chain Windows trusts),
   signer name exactly `Open Source Developer Christian Stark` and issuer name `Certum Code Signing <year> CA`
   (today `Certum Code Signing 2021 CA`), and the certificate's public key must be one of the known signing keys
   (`$KnownKeyPins`, the same list as `desktop/signer-pins.js`). Prints signer, issuer and whether it is time-stamped.
6. Any failed check deletes the download and stops; the installer has **not** run.
7. Runs the installer silently for the current user: `/S /currentuser`. No administrator rights; the NSIS installer is
   "assisted" (`oneClick: false`, `perMachine` not set), so per-user is its default. Installs to
   `%LOCALAPPDATA%\Programs\StarkLLM`, reads the real folder from the uninstall entry, prints it and removes the download.
   If StarkLLM is running it stops and asks to close it first.

Checksums come from `Get-FileHash`, or else from `certutil.exe -hashfile` of Windows, and the script calls no .NET
type except `[regex]`, so it also works where PowerShell runs in Constrained Language Mode (PCs with App Control or
AppLocker). If a step is still refused there, or no checksum tool may run, it stops with a message that points to the
signed installer on https://starkllm.com/download.

It never changes the execution policy, SmartScreen, Defender, certificates or the zone of the file. Messages are in
English, or German on a German Windows. Failures as a file (`.\install.ps1`) end with exit code 1; with `irm | iex` it
only prints the error, so the window stays open.

Rate limit: GitHub allows 60 API requests per hour per address without sign-in; the script makes one, and says so
when the limit is hit.

### Tests

* `python3 scripts/install/test_install_scripts.py` (Linux, Mac, CI): ASCII only (Windows PowerShell 5.1 reads files
  without BOM as ANSI, so German umlauts are `\u` escapes), the order of the checks, silent per-user install, HTTPS
  only, no security switch, exactly one `exit` (file mode only), no .NET call that Constrained Language Mode refuses;
  parses with `pwsh` when it is installed.
* `.github/workflows/install-scripts.yml` on Windows, with Windows PowerShell 5.1 and PowerShell 7: parse; a wrong
  version gives a clear message; `-NoRun` downloads and verifies the real latest release (SHA-256, SHA-512, signature
  by Christian Stark/Certum) and installs nothing, with Windows PowerShell 5.1 also in Constrained Language Mode; the
  unsigned 2.0.8 is refused (`NotSigned`) and deleted; Windows PowerShell 5.1 installs in the `irm | iex` way, the installed `StarkLLM.exe` is checked and uninstalled.

### SHA256SUMS

Releases up to 2.6.1 have no `SHA256SUMS`; the script then uses the digest GitHub shows for the file. The release tool
(`desktop/build/release-sign.js`) now also writes `SHA256SUMS`; upload it with the installer, `.blockmap` and
`latest.yml`, then the script checks both.

## macOS: install.sh (prepared)

```sh
curl -fsSL https://starkllm.com/install.sh | sh
curl -fsSL https://starkllm.com/install.sh | sh -s -- --version 2.7.0 --no-run
```

Two steps: `curl -fsSL -o install.sh https://starkllm.com/install.sh`, `less install.sh`, `sh install.sh`.

Options: `--version X.Y.Z`, `--no-run` (download and verify only), `--dir DIR` (instead of `/Applications`), `--quiet`.
Exit codes: 0 done, 1 error, 3 no Mac version in that release yet.

Releases up to 2.8.5 have no Mac file: for them it prints "The Mac version of StarkLLM is coming soon" after the
release lookup and exits with 3; nothing is downloaded.

For a release with a Mac file (2.9.0 and later) it will: pick `StarkLLM-v<version>-mac-arm64.dmg` (Apple silicon, also from a Rosetta
shell) or `-mac-x64.dmg` (Intel), else `-mac-universal.dmg` (`.zip` works too); check the SHA-256 (SHA256SUMS and/or
the GitHub digest, as on Windows); `spctl --assess --type open` for the disk image; mount it read-only; check
StarkLLM.app with `codesign --verify --deep --strict`, the authority `Developer ID Application: ... Christian Stark`
(and the team id once it is known: `TEAM_ID` in the script), and `spctl --assess --type execute` must report
`Notarized Developer ID`; copy it with `ditto` next to the target, check the copy again, then replace
`/Applications/StarkLLM.app`. It never removes the quarantine attribute, never changes Gatekeeper and never uses
`sudo`: if `/Applications` is not writable it suggests `--dir "$HOME/Applications"`.

What the Mac build has to deliver for this: the file names above, a Developer ID Application certificate in the name
of Christian Stark, hardened runtime, notarization with the ticket stapled, and `SHA256SUMS` in the release with a
line for the dmg (`desktop/build/join-sums.js` adds it to the Windows lines, docs/mac-release-page.md). JSON is
read with JavaScript for Automation (`osascript`), which every Mac has; `/usr/bin/python3` is not used on a Mac
because without the developer tools it opens an install dialog.

Tests: `test_install_scripts.py` runs the whole flow against fake `curl`, `uname`, `hdiutil`, `codesign`, `spctl` and
`ditto` (install, `--no-run`, wrong checksum, bad signature, wrong signer, not notarized, rejected disk image,
SHA256SUMS against the GitHub digest, coming soon, universal file for Intel, `--version`, folder not writable). The
workflow runs these on a real Mac too (with the real `osascript` and `shasum`), the real script against 2.8.5, which
must say "coming soon", and against the latest release with `--no-run`, which checks the real dmg from 2.9.0 on.

## winget and Homebrew

`packaging/winget/README.md`: manifests for the current release (English and German), `update.sh <version>`,
`validate.py` (official schema, without Windows) and the workflow that opens the pull request to microsoft/winget-pkgs
after a release. `packaging/homebrew/README.md`: the cask for our own tap `StarkChristian/homebrew-tap`, `update.py`
and the workflow that writes it into the tap after a release. Both workflows do nothing until the owner has added
their secret. Tests: `python3 packaging/test_packaging.py`.

## Website

The download page has a section "Install from the terminal" in all ten languages with copy buttons (Windows commands,
Mac "coming soon"). Check after a deploy:

```sh
curl -sI https://starkllm.com/install.ps1 | grep -i -E '^(HTTP|content-type)'
```

Windows PowerShell 5.1 reads the script as text with `irm` also when it is served as `application/octet-stream`
(checked); a `text/plain` content type is still the safer choice if the host allows setting it.
