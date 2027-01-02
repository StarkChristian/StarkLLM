# Mac: how the in-app update will be tested

Plan of 19 Dec 2026. The update itself is a draft that is switched off (`appUpdates` in `desktop/platform-features.js`, see
`mac-update-design.md`): a Mac that checks for updates is told about a newer version that has a file for the Mac, with a link to the download page, and installs nothing.

## How it runs

`.github/workflows/update-test-mac.yml` builds two versions from one commit (`scripts/release/mac-update-build.sh`), with the
update switched on in that checkout only, and lets the older one replace itself on a clean Mac (`.github/scripts/mac-update.mjs`).
Nothing is published; the two versions are built and tested in one CI job and never uploaded.

| Signature | Starts | Shows | Does not show |
|---|---|---|---|
| self-signed, made on the runner | with a pull request that changes the update, or by hand | the whole way through Squirrel.Mac, which accepts an app that fits the signature of the running one | Gatekeeper, notarization, the Team ID, library validation (off, as in the ad-hoc build) |
| Developer ID, notarized | by hand only (`signing: apple`) | the same with what users get | - |

Both versions hold the same code: only the version number differs, also in the engine. The number on the web pages is the
one of the engine package.

## The stand-in for GitHub

`scripts/release/release-stand-in.js`, the one of the Windows test. On a Mac: openssl makes a certificate authority that lives
two days, `security add-trusted-cert` puts it into the System keychain of the runner, `/etc/hosts` sends github.com to the
machine itself, and `sudo` opens port 443. It stops outside GitHub Actions: never on a Mac that somebody uses.

## The cases

The app is opened as the Finder does, and its own questions are answered by pressing their buttons through macOS's
accessibility. The old version must stay installed, whole and working after each of the first six:

1. "Later"
2. fully offline: nothing is asked, GitHub is not contacted
3. the app runs from the dmg: it says "move it to the Applications folder"
4. the zip was changed, its checksum is wrong
5. the download breaks off half way
6. the new version is signed ad-hoc, with the right checksum: only macOS can refuse it
7. the update: version and signature of the installed app (Team ID and Gatekeeper in the signed run), StarkLLM comes back by
   itself, one engine with the new version, the question of the first start does not come again, the workspace and the note
   are there, a copy of the database was made

Not covered: a zip signed by another team (needs a second Developer ID), a user without admin rights, an entry in the
Keychain read by the next version, "When I quit".

## By hand, once, on the owner's Mac

Only with his OK, and beside his own StarkLLM with a test profile: the Keychain question from one signed version to the
next. The first signed start asked once, because an older ad-hoc build had made the entry.

## Open decisions

- Whether the first public Mac version already updates itself, or says where the new dmg is.
