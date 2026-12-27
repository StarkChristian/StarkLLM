# Homebrew (macOS)

`brew install --cask starkchristian/tap/starkllm` installs StarkLLM on a Mac from our own tap, the repository
`StarkChristian/homebrew-tap`. **Nothing is published yet** (checked 22 Dec 2026: the tap repository does not exist,
no release has a Mac file, and Homebrew's own cask repository has no StarkLLM). The first Mac release is planned
for 2.9.0.

| File | What |
|---|---|
| `starkllm.rb` | the cask, as a template (version `0.0.0`, sha256 zeros): the dmg from the GitHub release, Apple silicon, macOS 15 or newer, copies `StarkLLM.app`, `zap` list for a full removal |
| `update.py <version> [--out FILE]` | writes the cask for a release: version and the SHA-256 GitHub shows for `StarkLLM-v<version>-mac-arm64.dmg`, which must equal the line in `SHA256SUMS`. Exit 3 when the release has no Mac file |
| `update.py --check FILE` | the rules for a cask: release URL only, no scripts, no `auto_updates`, no placeholder |
| `.github/workflows/homebrew-tap.yml` | after a published final release with a Mac file: writes the cask and puts it into the tap as `Casks/starkllm.rb`. **Off until the secret `HOMEBREW_TAP_TOKEN` exists** |
| `../test_packaging.py` | tests for all of this without a Mac (`.github/workflows/packaging.yml`) |

## What the owner does once (Homebrew)

1. Create the **public** repository `StarkChristian/homebrew-tap` (the name must start with `homebrew-`), with a
   README (tick "Add a README file"). Nothing else goes in by hand.
2. GitHub → Settings → Developer settings → Personal access tokens → **Fine-grained tokens** → Generate new token:
   repository access "Only select repositories" → `homebrew-tap`; Repository permissions → **Contents: Read and
   write**; nothing else.
3. Repository StarkLLM → Settings → Secrets and variables → Actions → New repository secret: name
   **`HOMEBREW_TAP_TOKEN`**, value the token.

From then on every published final release that has `StarkLLM-v<version>-mac-arm64.dmg` and lists it in `SHA256SUMS`
(`docs/mac-release-page.md`) updates the tap. By hand: Actions → "Release published: Homebrew cask" → Run workflow →
the version. Without the secret, or for a release without a Mac file, the workflow only says so.

## Check on a Mac after the first release

```sh
brew tap starkchristian/tap
brew audit --cask --strict --online starkchristian/tap/starkllm
brew install --cask starkchristian/tap/starkllm
brew uninstall --zap --cask starkllm
```

`brew audit` has not run on this cask yet (no Mac file exists to audit against); what it reports is fixed in
`starkllm.rb` here, not in the tap.

## How it behaves

Homebrew checks the SHA-256 of the download and keeps the quarantine flag, so Gatekeeper checks the signature and the
notarization on the first start as usual. The Mac app does not install updates by itself (it tells about a new version),
so the cask has no `auto_updates`: `brew upgrade` brings the new version. The official `homebrew/cask` repository wants
an app that is already known and used; our own tap needs no approval from anyone.
