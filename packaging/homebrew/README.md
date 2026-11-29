# Homebrew (macOS) - draft

`starkllm.rb` is a draft cask for the Mac version of StarkLLM, which is being built. **Nothing is published:** there is
no tap repository yet and no Mac file in any release.

## When the first Mac release exists

1. The release carries `StarkLLM-v<version>-mac-arm64.dmg` and `StarkLLM-v<version>-mac-x64.dmg`, signed with the
   Developer ID of Christian Stark and notarized (the same names `scripts/install/install.sh` looks for).
2. Set `version` and both `sha256` values in `starkllm.rb` (from `SHA256SUMS` of the release, or the SHA-256 GitHub
   shows for each file).
3. With the owner's OK: create the public repository `StarkChristian/homebrew-tap` and put the file there as
   `Casks/starkllm.rb`.
4. Check on a Mac: `brew audit --cask --strict --online starkchristian/tap/starkllm`, then
   `brew install --cask starkchristian/tap/starkllm` and `brew uninstall --zap --cask starkllm`.

Users then install with

```sh
brew install --cask starkchristian/tap/starkllm
```

Homebrew checks the SHA-256 of the download and keeps the quarantine flag, so Gatekeeper checks the signature and the
notarization on the first start as usual. The official `homebrew/cask` repository wants an app that is already known
and used; our own tap needs no approval from anyone.

`auto_updates true`: the app updates itself (electron-updater), so `brew upgrade` leaves it alone unless `--greedy`.
