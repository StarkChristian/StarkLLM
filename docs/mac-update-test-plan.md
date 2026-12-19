# Mac: how the in-app update will be tested

Plan of 19 Dec 2026. Nothing of it is built. A Mac has no in-app update yet: `desktop/updates.js` turns it off on macOS
(`noUpdates`), asks GitHub nothing and says so in Settings. The test can only follow the feature.

## What has to exist first

1. Two signed and notarized versions. Squirrel.Mac replaces an app only with one that fits its signature, so ad-hoc builds
   prove nothing. The second one comes from a branch with a higher version number; it is never published.
2. The update switched on for macOS: `noUpdates` gone, and a way to install that is not the Windows one. StarkLLM starts
   the Windows installer itself (`installOnQuit` and its start of the Setup.exe); on a Mac electron-updater gives the zip
   to Squirrel.Mac (`quitAndInstall`).
3. `latest-mac.yml` and the zip among the kept files of `desktop-release-mac.yml`; today it keeps the dmg and the zip only.
   The dmg's checksum in that file is out of date, because the dmg gets its ticket afterwards. The update takes the zip.
4. The engine must have ended before the app is replaced, and Ollama must be left as it is.

## The stand-in for GitHub

`scripts/release/release-stand-in.js` plays GitHub's release pages on a throw-away Windows machine. On a Mac:

| Part | Windows today | Mac |
|---|---|---|
| Files it offers | Setup.exe, blockmap, `latest.yml` | zip, `latest-mac.yml`; the script lists whatever is in the folder, so no change |
| Certificate | New-SelfSignedCertificate, into the machine's trusted roots | openssl makes the .pfx; `sudo security add-trusted-cert` into the System keychain of the runner. Not known: whether a runner allows this without a question on the screen |
| Names | hosts file | `/etc/hosts`, then `dscacheutil -flushcache` |
| Port 443 | free for a normal user | to be tried; with `sudo` if the runner refuses it |
| Guard | stops outside GitHub Actions | stays: never on a Mac that somebody uses |

Squirrel.Mac fetches the zip from a small server that electron-updater opens on 127.0.0.1, not from the stand-in. The
network layer (netguard) must let that through and record only the real download.

## The test, on a clean macOS runner

1. Install the older signed version from its dmg into `/Applications`, with the download mark, and start it.
2. Make a workspace and a note, as `update-from-public.ps1` does. Put something into the Keychain store too.
3. The stand-in offers the newer version. Answer the app's questions ("Download and install", "Restart now"). A runner may
   not allow clicks in native windows; then a test switch that works only in GitHub Actions answers them. To be decided.
4. Check: the version in Info.plist; `codesign --verify --deep --strict`, `spctl --assess` and the same Team ID; the new
   engine answers; the workspace and the note are there; a copy of the database was made; the Keychain entry can be read
   without a question; no old process is left.

Cases that must leave the old version working:

- the zip was changed after signing, or its checksum is wrong
- the zip is signed by another team, or only ad-hoc
- the download stops half way
- the app runs from the dmg or from the Downloads folder: macOS then runs a read-only copy, which cannot be replaced. The
  app has to say "move StarkLLM to Applications" instead of failing
- fully offline: nothing is asked and nothing is loaded

## By hand, once, on the owner's Mac

Only with his OK, and beside his own StarkLLM with a test profile: the Keychain question from one signed version to the
next. The first signed start asked once, because an older ad-hoc build had made the entry.

## Open decisions

- Whether the first public Mac version already updates itself, or says where the new dmg is.
- Whether the update waits for the user to quit, as on Windows, or restarts at once.
