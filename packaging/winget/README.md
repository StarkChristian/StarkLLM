# winget

Manifests for `winget install StarkChristian.StarkLLM`, in the folder layout of
[microsoft/winget-pkgs](https://github.com/microsoft/winget-pkgs) (`manifests/s/StarkChristian/StarkLLM/<version>/`).
One version is kept here: the newest stable release. **Nothing is submitted yet** (checked 22 Dec 2026: microsoft/winget-pkgs
has no StarkLLM folder and no pull request for it). From 2.9.0 on the workflow below submits each release, once the
owner has added the secret.

| File | What |
|---|---|
| `manifests/s/StarkChristian/StarkLLM/<version>/` | version, installer, en-US (default) and de-DE locale manifest (schema 1.9.0): nullsoft installer from the GitHub release, SHA-256, per-user scope, silent switches `/S /currentuser`, publisher Christian Stark, Apache-2.0 |
| `update.sh <version>` | writes the folder for a release from the GitHub API (URL, SHA-256 digest, release date; cross-checked with `SHA256SUMS` when the release has one) and removes the older folder |
| `validate.py [--online]` | checks every manifest against the official winget JSON schema, the folder/version/URL/locale rules and, with `--online`, the SHA-256 against GitHub; runs without Windows |
| `.github/workflows/winget-submit.yml` | after a published final release: `update.sh`, `validate.py --online`, `winget validate`, then `wingetcreate submit` opens the pull request to microsoft/winget-pkgs. **Off until the secret `WINGET_TOKEN` exists** |
| `.github/workflows/winget.yml` | on changes here: a clean Windows machine installs StarkLLM from the manifest |
| `.github/workflows/packaging.yml` | on changes here: `packaging/test_packaging.py` and `validate.py --online` |

## What the owner does once (winget)

1. GitHub → Settings → Developer settings → Personal access tokens → **Tokens (classic)** → Generate new token:
   name "winget", an expiry date you like, scope **`public_repo`** only. (wingetcreate forks microsoft/winget-pkgs
   into the StarkChristian account and opens the pull request from there; a fine-grained token cannot do that.)
2. Repository StarkLLM → Settings → Secrets and variables → Actions → New repository secret: name **`WINGET_TOKEN`**,
   value the token.
3. The first pull request gets a comment by Microsoft's bot about the Contributor License Agreement. Answer in that
   pull request with the sentence the bot shows (`@microsoft-github-policy-service agree`). Once only.
4. Microsoft's pipeline validates, scans the installer and installs it in a sandbox; a moderator merges (the first
   time this can take some days). Questions arrive as comments in that pull request.

To send a version by hand (also the first one, before 2.9.0): Actions → "Release published: winget pull request" →
Run workflow → the version. Without the secret the workflow only says that the secret is missing.

## New version

```sh
packaging/winget/update.sh 2.8.5
python3 packaging/winget/validate.py --online
```

The workflow `.github/workflows/winget.yml` runs on every change here: on a clean Windows machine `winget validate`
checks the manifest and `winget install --manifest` installs StarkLLM from it (download from the GitHub release, hash
check, silent per-user install, Apps & Features entry).

To try it on a PC:

```powershell
winget settings --enable LocalManifestFiles   # once, as administrator
winget validate --manifest packaging\winget\manifests\s\StarkChristian\StarkLLM\2.8.5
winget install --manifest packaging\winget\manifests\s\StarkChristian\StarkLLM\2.8.5
```

## By hand instead of the workflow

On a Windows PC with [wingetcreate](https://github.com/microsoft/winget-create), after `update.sh <version>`:
`wingetcreate submit --prtitle "New version: StarkChristian.StarkLLM version <version>" packaging\winget\manifests\s\StarkChristian\StarkLLM\<version>`
(it asks for a GitHub sign-in). Or copy the folder into a fork of microsoft/winget-pkgs at the same path and open the
pull request to `master`.

## Signature

Since 2.1.2 the installer is signed ("Open Source Developer Christian Stark", Certum). `winget.yml` still switches
SmartScreen and the "Unknown Publisher" prompt off on its throwaway runner; that was needed for the unsigned 2.0.8
manifest and does not change anything on users' PCs.
