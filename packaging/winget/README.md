# winget

Manifests for `winget install StarkChristian.StarkLLM`, in the folder layout of
[microsoft/winget-pkgs](https://github.com/microsoft/winget-pkgs) (`manifests/s/StarkChristian/StarkLLM/<version>/`).
One version is kept here: the newest stable release. **Nothing is submitted yet**; the steps below need the owner's OK.

| File | What |
|---|---|
| `manifests/s/StarkChristian/StarkLLM/<version>/` | version, installer and en-US locale manifest (schema 1.9.0): nullsoft installer from the GitHub release, SHA-256, per-user scope, silent switches `/S /currentuser`, publisher Christian Stark, Apache-2.0 |
| `update.sh <version>` | writes the folder for a release from the GitHub API (URL, SHA-256 digest, release date; cross-checked with `SHA256SUMS` when the release has one) and removes the older folder |
| `validate.py [--online]` | checks every manifest against the official winget JSON schema, the folder/version/URL rules and, with `--online`, the SHA-256 against GitHub; runs without Windows |

## New version

```sh
packaging/winget/update.sh 2.6.1
python3 packaging/winget/validate.py --online
```

The workflow `.github/workflows/winget.yml` runs on every change here: on a clean Windows machine `winget validate`
checks the manifest and `winget install --manifest` installs StarkLLM from it (download from the GitHub release, hash
check, silent per-user install, Apps & Features entry).

To try it on a PC:

```powershell
winget settings --enable LocalManifestFiles   # once, as administrator
winget validate --manifest packaging\winget\manifests\s\StarkChristian\StarkLLM\2.6.1
winget install --manifest packaging\winget\manifests\s\StarkChristian\StarkLLM\2.6.1
```

## Submit to microsoft/winget-pkgs (once, with the owner's OK)

winget installs only what is in microsoft/winget-pkgs. The first submission:

1. Run `update.sh` for the newest stable release and let `winget.yml` pass on the pull request here (validate + install).
2. Fork https://github.com/microsoft/winget-pkgs to the StarkChristian account (or use `wingetcreate`, which forks for
   you).
3. Copy `manifests/s/StarkChristian/StarkLLM/<version>/` into the same path of the fork, on a new branch, and open a
   pull request to `microsoft/winget-pkgs` `master` titled `New package: StarkChristian.StarkLLM version <version>`.
   Alternative in one step on Windows: `wingetcreate submit --token <token with public_repo> packaging\winget\manifests\s\StarkChristian\StarkLLM\<version>`.
4. The first pull request asks to sign the Microsoft Contributor License Agreement (a comment by the CLA bot; reply
   `@microsoft-github-policy-service agree`).
5. Microsoft's pipeline validates, scans the installer (SmartScreen, Defender) and installs it in a sandbox. Labels
   such as `Needs-Author-Feedback` mean a question or a change; answer in the pull request. A moderator merges; then
   `winget install StarkChristian.StarkLLM` works for everyone (usually within hours after the merge).

Later versions: `wingetcreate update StarkChristian.StarkLLM --version <v> --urls https://github.com/StarkChristian/StarkLLM/releases/download/v<v>/StarkLLM-v<v>-Setup.exe --submit`
(or `update.sh` and the same copy + pull request). Ideally once per stable release, after it is published.

## Signature

Since 2.1.2 the installer is signed ("Open Source Developer Christian Stark", Certum). `winget.yml` still switches
SmartScreen and the "Unknown Publisher" prompt off on its throwaway runner; that was needed for the unsigned 2.0.8
manifest and does not change anything on users' PCs.
