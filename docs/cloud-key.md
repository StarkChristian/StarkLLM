# The key of an online AI service

Settings > Answers and AI model > For experts ("Online or other") can use an online AI service. Its key is kept like the passwords of
[Letters from e-mail](mail-import.md).

## Where the key is

| | Desktop app (Windows, macOS) | Desktop app without a key store | Page in a browser, no desktop app (Docker) |
|---|---|---|---|
| Kept in | the key store of the computer: Electron `safeStorage` (DPAPI on Windows, the Keychain on macOS); file `cloud-keys.json` in `protection` of the app's profile folder | memory of the desktop app | memory of the page |
| Until | the user removes it | the app is closed, or the account signs out | the page is closed or loaded again, or the account signs out |
| Who sends it | the engine | the engine | the page, with each question, to its own engine |

Settings says which of the three applies. The desktop app that uses an engine in Docker belongs to the first column.

* **One key per StarkLLM account.** Another account of this PC neither sees nor uses it.
* **The window hands a key over once.** Afterwards it learns that a key is saved and for which address. There is no call
  and no endpoint that gives the key out.
* **Only for its server.** The key is saved together with the address it was entered for. The engine puts it only on
  requests to that server (scheme, host and port). For another address the user enters that address's key.
* **The engine keeps it in memory.** The desktop app hands it over before a question that needs it
  (`POST /api/v1/cloud-key/internal/set`, only for the desktop app, encrypted for that one request,
  `desktop/engine-trust.js`). It is not written to the database, a file or a log.
* **Not for the phone.** A question from a paired phone never gets the key.

## What happens to it

* **A key of an earlier version** (it was kept in the window's storage) is handed over once, to the account that is signed
  in at that moment. It leaves the old place only after the key store confirmed it: written, and read back. Without a key
  store it stays where it is until the user removes or replaces it; Settings says so.
* **Signing out**: the engine forgets the key. A saved one is there again after the next sign-in.
* **An account that does not exist any more**: its key is removed when the app starts.
* **Closing the app**: the engine forgets all keys.
* **Backup**: never included. It is outside the data folder, and another computer or Windows user could not open it.
* **Removing it**: "Remove key" in Settings.

## Files

`desktop/cloud-key.js` (store, hand-over, IPC `cloud-key:*`), `desktop/account-of.js`,
`backend/app/services/cloud_keys.py`, `backend/app/api/cloud_key.py`, `frontend/src/utils/cloudKey.js`,
`frontend/src/components/CloudKeyField.jsx`. Tests: `desktop/test/cloud-key.test.js`,
`backend/tests/test_cloud_keys.py`, `frontend/tests/cloudKey.test.mjs`.
