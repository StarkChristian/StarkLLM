# Mac: how the app updates itself

Draft of 19 Dec 2026. The code is there and **switched off** (`appUpdates` in `desktop/platform-features.js`): a Mac
loads and installs nothing. It only tells the user about a newer version that has a file for the Mac, with a link to the
download page. The in-app update was never run with two real versions; `mac-update-test-plan.md` says how
that will be shown. The switch is turned on only after that test and with the owner's yes.

## What the user sees

The same as on Windows: the question at the first start, "Download and install", progress, "Restart now" or "When I quit".
Two messages are new:

- **StarkLLM cannot be replaced where it is** (opened from the dmg or from Downloads, or no right to change the folder):
  nothing is downloaded; the message says to move it to Applications.
- **macOS does not accept the new version:** the old one stays and keeps running. "Try again" or the download page.

## The steps, and who does them

| Step | Who |
|---|---|
| Ask GitHub for the newest release, decide, ask the user | `updates.js`, as on Windows |
| Can the app be replaced here? | `mac-update.js`, `canReplace` |
| Load the zip named in `latest-mac.yml`, check its SHA-512 | electron-updater |
| Copy the database | `updates.js`, as on Windows |
| Unpack the zip, check that it fits the signature of the running app | Squirrel.Mac, part of Electron (`mac-update.js`, `stage`) |
| Replace the app after it has ended, start it again after "Restart now" | Squirrel.Mac |

**The order matters.** Once Squirrel.Mac has accepted a version, it installs it at the next quit, and we know no way to take
that back. So the database is copied first; if that fails, macOS never gets the new version. This is why
`autoInstallOnAppQuit` stays off: with it, electron-updater would hand the zip over right after the download.

**A late answer.** We wait ten minutes for Squirrel.Mac and then say that the update could not be installed. It cannot be
told to stop, so it may still accept the version later and install it at the next quit. When that happens, the log says so and
the user gets the usual question, "Restart now" or "When I quit". A late error is only logged.

The Windows installer, its helper window and `installOnQuit` are not used on a Mac.

## What has to be shown with two signed versions

1. Squirrel.Mac accepts our own next version and refuses one that was changed or signed by somebody else.
2. "Restart now" really ends the app. StarkLLM holds back a quit for a moment to lock the engine and to close the router
   port; it must still end, be replaced and start again.
3. The engine's programs lie inside the app. They must have ended before it is replaced.
4. Ollama keeps running and is not touched.

## Still missing before the switch is turned on

- `latest-mac.yml` is not among the kept files of `desktop-release-mac.yml`, and a release has to carry it and the zip. Until
  then a Mac would find "no update files".
- A Mac user without admin rights, with the app already in Applications, gets the "move it" message too. It needs a text of
  its own.
- Nothing on the screen moves while macOS unpacks and checks about 600 MB after the download.
- The nine translations of the two new texts have not been read by a native speaker.
- The whole zip is kept for the next update (about 600 MB in the user's cache folder), so that only the changed parts are
  loaded then. To be decided whether that is wanted.

## For the owner to decide

- Does the first public Mac version already update itself, or does it only say where the new dmg is?
