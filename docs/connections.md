# Connections: StarkLLM and other apps through MCP

The **Connections** page (its own item in the sidebar of the desktop app) lets a non-technical user connect StarkLLM to
popular apps (Blender, ComfyUI, Obsidian, Zotero, Home Assistant ...) with a few clicks. It lists the checked catalog
that comes with StarkLLM, searched on the PC (nothing is sent), with groups, the marks of where each entry works
(Windows, Mac, phone: now, later, not on that system) and a switch for only what works on this computer. Entries of
another system are shown, marked, and cannot be installed there. Settings › Connections keeps `.mcpb` files, the call
log and the stop for all connections, with a button to the page. Each connection is an MCP server (Model Context Protocol). StarkLLM
installs it with runtimes it brings itself, so the user installs nothing, and runs it with the same rules as Settings ›
Local Tools: every tool starts switched off, every call asks the user first.

| Part | File |
|---|---|
| The catalog (data) | `desktop/connections/catalog.json` |
| Validation, forms, risk tiers, pins, the 0.0.0.0 rule | `desktop/connections-core.js` |
| The per-call rules and the audit log | `desktop/tool-policy.js` |
| Install commands (bundled uv and Node) | `desktop/runtimes.js`, `desktop/build/fetch-runtimes.js` |
| Secrets in Windows Credential Manager | `desktop/secret-store.js` |
| `.mcpb` bundles | `desktop/mcpb.js` |
| Obsidian's own certificate, pinned | `desktop/pinned-https.js` |
| StarkLLM's own OBS connector | `desktop/connectors/obs-mcp.js` |
| Electron glue (IPC, dialogs, installation) | `desktop/connections.js`, `desktop/mcp.js` |
| The page, its install sheet and form | `frontend/src/components/ConnectionsDirectory.jsx`, `ConnectionsInstall.jsx` |
| Settings page, tool card | `frontend/src/components/ConnectionsPanel.jsx`, `McpServers.jsx`, `ToolCallCard.jsx` |
| Tests | `desktop/test/connections.test.js`, `frontend/tests/connections.test.mjs` |

## What happens on "Install"

1. The page opens a sheet (who made it, where it runs, what it can reach, keys, what is downloaded from where, where it
   works, the fixed version, the licence), the steps the user does in the other app, and a form generated from the
   entry's fields (folder picker, secret, address, number, checkbox). An "advanced" entry (Windows control) shows its
   warning and needs a tick first.
2. The desktop app checks the answers (`applyForm`): required fields, absolute folders, addresses on this PC (or, for
   Home Assistant, Paperless-ngx and Nextcloud, on the home network; for Nextcloud also on the internet, only with
   https), never `0.0.0.0`.
3. The desktop app then asks once more in the system's own window (`native-confirm.js`): an advanced entry and one that
   may change files with their own questions, every other one with `installEntry` (publisher, not made by StarkLLM, the
   package and its host, or the address, and the folders). No answer, no installation.
4. It runs the pinned package through the bundled runtime, every step announced to netguard as `connection_install`
   (refused while "Fully offline" is on):
   * Python servers: `uv tool install --force --python <python.exe> <package>==<version>`, each in
     a folder of its own, `<profile>/connections/uv/t/<id>` (Excel and Word are one package: in a shared folder the second
     installation deleted the files under the running first one; `UV_NO_CONFIG=1`: the user's own uv or Python are not used
     or changed). On Windows the
     Python is the signed one of the Python Software Foundation in `resources/runtime/python3.x`, and the server starts
     with that `python.exe` instead of the unsigned launcher uv writes, because Smart App Control blocks unsigned files.
     Elsewhere uv downloads its own Python first (`uv python install <3.x>`);
   * Node servers: the bundled `node.exe` with npm: `npm install --prefix <profile>/connections/npm/<id> --ignore-scripts
     <package>@<version>`;
   * StarkLLM's own connectors (OBS) need no download: Electron runs them as Node.
5. Setup commands of the entry run once (Blender: `install-addon`; GIMP: `install-plugin`; DaVinci Resolve:
   `setup --clients manual`, which prepares its helper and does not touch other AI apps).
6. Secrets go to Windows Credential Manager (Web credentials, resource "StarkLLM Connections", user
   `<connection>/<field>`). `mcp-servers.json` holds only that name. They are read when the server starts and passed in
   its environment (or as an HTTP header); never on a command line, never in a file.
7. The server starts, its tools are listed, **all switched off**, and their name, description and input schema are pinned
   (SHA-256 of a canonical JSON).

Uninstall (Remove) stops the server, deletes its secrets, its npm, data or bundle folder, and `uv tool uninstall` when
no other connection uses the same package (Excel and Word share `mcp-office`).

## The runtimes in the installer

`npm run dist` runs `build/fetch-runtimes.js` first (`predist`): it downloads **uv 0.13.10** and **Node.js 24.22.3**
(Windows x64), checks each against the SHA-256 written in the script, and unpacks them to `build/runtime/` (not in
git). `package.json` copies that folder to `resources/runtime/`. To update a runtime: change version, URL and SHA-256
in the script (the SHA-256 from the publisher's release page: uv's `.sha256` asset, Node's `SHASUMS256.txt`), run
`npm run fetch-runtimes`, test an installation. In a run from source without the runtimes, Settings › Connections says
"runtime missing" for uv and npm entries; the OBS connector still works (Electron as Node).

The release workflow (`.github/workflows/desktop-release.yml`) calls electron-builder directly, so `predist` does not
run there: it runs `node build/fetch-runtimes.js` itself before the build and `--check-app <app>/resources` after it,
which fails the build when `resources/runtime` lacks uv, node or npm (2.7.0 rc1 shipped without them).
`desktop/test/runtimes-packaging.test.js` keeps both steps in the workflow. uv.exe keeps its publisher's signature
(OpenAI OpCo, LLC) and node.exe the OpenJS Foundation's
signature (`build/unsigned-allowlist.json`).

## Adding a catalog entry

Add an object to `entries` in `desktop/connections/catalog.json`; `node --test test/connections.test.js` checks it.

| Field | Meaning |
|---|---|
| `id` | lower-case id, `[a-z0-9-]` |
| `status` | `ready` (can be installed) or `planned` (shown, not installable) |
| `name` | a brand name (string) or `{ en, de, es, fr, it, tr }` |
| `description`, `needsApp`, `steps[]`, `advancedWarning` | six languages each, formal address (Sie, usted, vous, Lei, siz) |
| `category` | `files`, `documents`, `notes`, `research`, `mail`, `calendar`, `home`, `automation`, `3d`, `images`, `video`, `developer`, `office`, `system`; the page groups them |
| `platforms` | required: the systems it is offered on, `win32`, `darwin`, `linux`. The page shows the others marked |
| `tags` | required: words from `TAGS` in `connections-core.js` (`documents`, `pdf`, `letters`, `mail`, `photos` ...), each once. The page searches them in its own language too |
| `publisher`, `license`, `lastUpdate` (YYYY-MM-DD of the pinned release), `homepage` | shown on the card |
| `network` | `offline` (this PC only), `lan` (needs a row in privacy-network.md and `allowLan`), `cloud` |
| `allowInternet` | the address field marked `internet` may also be a host on the internet, only with `https://` (else `needs-https`). Only for a program of its own (`stdio`) that is handed the address, with `allowLan` and a row in privacy-network.md (Nextcloud on the user's own server, D16c). The page shows "Home network or internet", the question before installing says that the address is on the internet, and the list of connections shows "on the internet" |
| `package` | `{ runtime: "uv" \| "npm" \| "builtin" \| "none", name, version, bin, python, setup: [[args]], setupDownloads, setupPython, setupEnv, pythonEnv, dataDirEnv, sizeMb }`; `version` must be **exact** (`2.4.1`, `2026.11.27`, a pre-release such as `0.0.1a9`; never `^`, `~`, `latest`) |
| `package.setupPython`, `setupEnv` | the setup steps run with the python of the entry's own uv environment (`setup: [["-P", "-c", "<code>"]]`), with variables for the setup only (Docling: `HF_HUB_OFFLINE=0` there, `1` when it runs) |
| `package.setupDownloads` | where the setup downloads from: `pypi` or `huggingface` (`desktop/runtimes.js` `HOSTS`); announced to the network guard, named on the page and in the question before installing ([privacy-network.md](privacy-network.md) D15, D15b) |
| `package.dataDirEnv` | one variable name or a list: each is set to the entry's data folder (`connections/data/<id>`), which is removed with its last connection (Docling: `HF_HOME`, `DOCLING_CACHE_DIR`, `CACHE_DIR`) |
| `emptyResult` | `[{ tool, field?, minChars }]`: when the answer of the tool (or its JSON `field`) has fewer than `minChars` letters and digits (markup such as `<!-- image -->` does not count), the assistant gets a note in the language of StarkLLM instead: no text found, the pages may be scans, add the file to StarkLLM directly (`desktop/result-rules.js`) |
| `package.sizeMb` | `{ download, disk }`, about how many MB are downloaded and taken on the PC (measured in CI); shown on the page and in the question before installing |
| `transport` | `stdio` (a program) or `http` (Streamable HTTP; `url` on this PC, or on the LAN with `allowLan`) |
| `args`, `env` | arguments and environment; `{field}` is replaced with the form's value. A secret is never an argument |
| `fields[]` | `{ id, kind: folder \| secret \| url \| text \| number \| checkbox, label, hint, required, default, env, header, format, unlocks, lan, internet }`; `label: "@folder"` uses a shared text from `texts` |
| `readOnlyByDefault` | write and exec tools stay locked until a checkbox with `"unlocks": "write"` is ticked |
| `tiers` | `{ read: [...], write: [...], exec: [...] }`, names or `*` patterns. An exact name wins; among patterns the most dangerous tier wins |
| `defaultTier` | the tier of a tool no rule names (`exec` when unsure) |
| `blockedTools` | tools that can never be turned on (cloud, paid, raw API, shell) |
| `argRules` | rules for single arguments (`desktop/arg-rules.js`): `[{ tool, arg, allow: "file-in-folders", as: "path" \| "file-uri", refuseTypes: [".mp3"], onlyTypes: [".pdf"], sniff: "no-audio-video" }]`; `onlyTypes`: only these endings; `sniff`: the first bytes must not be a sound or video file, whatever its ending. The argument must name a file inside the folders chosen for the connection (a path, or a `file:` address of this computer; links on the way are followed and checked); web addresses, `data:`, other computers and the refused endings are not given. The server gets the real path that was checked, as a path or a `file:` address. Needs a folder field. Kept with the installed connection (`rules.argRules`) |
| `package.timezoneArg` | a flag such as `--local-timezone`: at each start StarkLLM adds it with this PC's time zone as an IANA name (`local-timezone.js`: ICU, else the Windows zone name mapped with CLDR's table, else UTC) |
| `blockedOnline` | the online services those tools would use (a brand string or every language); the sheet says that its tools for them cannot be turned on. Only with `blockedTools` |
| `untrustedOutput` | tools whose result is content from outside (notes, files, mail, web): see the chain rule below |

Before adding: read the server's code (tools, what it connects to, telemetry and how to switch it off, whether it
listens on a port), pin the version, write the tiers from the real tool names, block what goes to the cloud. Test with
a mock where the app is not at hand and say so in the PR.

## Safety model

On top of the yes in the chat (the tool card), the desktop app enforces (`tool-policy.js`, `mcp.js`):

* **Off by default.** Every tool of every connection starts off. Tools in `blockedTools` cannot be turned on; with
  `readOnly`, only read tools can.
* **Search inside files.** The Files server finds names only, so StarkLLM adds one reading tool of its own to that
  connection, `search_file_contents` (`file-search-core.js`): plain text files in the chosen folders only, no links
  followed, with limits on number, size and time, and it says what it did not search. It asks like every reading tool. It
  is on together with the tool that reads text files, until the user switches it.
* **What ran decides.** A tool that reports an error (`isError`) is shown as an error, logged as one, and its result starts
  with "Error:" for the model. When an answer claims a change and no tool that can change something ran successfully, the
  engine writes "Nothing was changed" behind it (`backend/app/services/change_claims.py`; the tier of each tool comes from
  here with `mcp:enabled-tools`).
* **Risk tiers.** *Read* tools may be "allowed for this session" (until StarkLLM closes or "Stop all connections"):
  then they run without asking. *Write* tools ask every time. *Exec / send / delete* tools ask every time, show the full
  arguments in red and **never** offer "allow for the session". Tools of `.mcpb` bundles and of servers added by hand have
  no rules of the catalog: each of them counts as exec, whatever its name or the server's own hints say. Such a
  call is always asked in a dialog of Windows.
* **Who may do what** (Settings › Privacy and permissions; `desktop/permissions-core.js`): per connection the user can
  close its reading tools, its changing tools or its tools that run, send or delete ("Never"), and can let its reading
  tools run without the card in every chat ("Allow"; still asked after content of another source). Changing tools ask
  at least, and run, send and delete tools always ask. A widening is asked once more in a dialog of the app. A closed
  tool is not offered to the model and is refused if called (`tool-policy.js` `standing`).
* **Pins.** Name, description and input schema of each tool are hashed at the first start. If a later start finds a
  changed or new tool, that tool is switched
  off and marked "changed"; it can only be turned on again after "I have reviewed the changes" and
  the yes in a dialog that shows each changed tool's description and inputs, now and before.
* **No 0.0.0.0.** A configuration with `0.0.0.0` or `::` in an argument, a variable or an address is refused (catalog,
  form, Local Tools, bundles), and HTTP connections must be on this PC. The exceptions are Home Assistant,
  Paperless-ngx and Nextcloud on the home network, which show "home network" and have their rows in
  privacy-network.md (D16, D16c); Nextcloud may also be on the internet, only with https (`allowInternet`).
* **Argument rules.** A tool whose argument could name a file or a web address gets, where the catalog says so
  (`argRules`), only a file inside the chosen folders; the check runs before the question of an exec tool, so the dialog
  shows the path the server will get. A refused argument comes back to the model as a result ("Nothing was done") and
  is in the call log.
* **Chain rule.** When a tool marked `untrustedOutput` (or any tool of a bundle or a hand-added server) returned a
  result in a chat, an exec/send/delete tool in that chat needs a second tick ("I have checked the arguments") and shows
  where the content came from. The model never runs such a tool by itself after reading a note, a file or a web page.
  The second tick is remembered for the chat: "Stop all connections" and a restart do not end it.
* **Asked by Windows' own dialog** (`native-confirm.js`), not by the page: adding a tool server by hand (the whole command),
  installing a bundle (command and SHA-256; a file that changed since its preview is not installed), installing an
  advanced entry or one that may change things, using changed tools again, and every
  call of an exec/send/delete tool (the full arguments, and the second tick when it is needed). Turning a tool on or off
  (`mcp:set-tool`) is a click on the page: it runs nothing.
* **Folders** of a connection or a bundle are the ones chosen in the folder dialog of this run (or a bundle's own default,
  which its question shows); a typed path is refused.
* **A connection without its folder** (Excel and Word added before 2.8.3): the first call, after the yes in the chat, or
  "Choose folder" in Settings asks for it (`connection-folder.js`: a question of its own, then the folder dialog). The
  connection starts again with the folder and the call goes on; its name, rights and tools stay.
* **Secrets** only in Windows Credential Manager; servers get the user's environment without secrets
  (`serverEnv`), plus their own.
* **Audit log** `connections-audit.jsonl` in the profile: time, connection, tool, tier, arguments (cut at 4000
  characters), size of the result, outcome (ok, refused, error), duration, and whether it ran by a session allowance.
  Shown under Settings › Connections › Call log.
* **Stop all connections** ends every server and forgets the session's allowances. "Fully offline" does the same.
* **Advanced entries** (Windows control) need an explicit "I understand the risk"; the PowerShell, Registry and
  FileSystem tools of Windows-MCP are excluded on its command line and blocked in StarkLLM.

## .mcpb bundles

Opening a `.mcpb` file with StarkLLM (file association), choosing it in Settings › Connections or dropping it there
shows the manifest first: name, author, version, licence, how it runs, the tools, the number of
files and the unpacked size. Nothing is unpacked before "Install bundle". The ZIP is read by StarkLLM's own reader
(`mcpb.js`): no ZIP64, no encryption, nothing outside the bundle's folder (`../`, drive letters), at most 256 MB packed
and 1 GB unpacked. `user_config` becomes the form (sensitive values go to Credential Manager); `node` runs with the
bundled Node, `python` with the uv-managed Python 3.12, a `binary` must be inside the bundle.

## Entries of v1

| Entry | How | Tested |
|---|---|---|
| Files | `@modelcontextprotocol/server-filesystem@2.4.1` (npm), folder picker, read-only by default | installed for real through the bundled-runtime path in Electron on Linux (`tools/connections-try.js`): 16 tools all off, write tools locked, a call without a yes refused, read with a yes, session allowance, a path outside the folder refused by the server, audit log, pins, network log; not yet on Windows |
| Obsidian | the Local REST API plugin's MCP endpoint `https://127.0.0.1:27124/mcp/`, API key, certificate pinned on first use | pinned HTTPS against a local test server; not yet with the real app |
| Zotero | `zotero-mcp-server==0.17.4` (uv), `ZOTERO_LOCAL=true`, scite tools blocked | installed for real with uv and started (35 tools listed) on Linux; not yet with the real app |
| Home Assistant | built-in MCP Server at `http://<ha>:8123/api/mcp`, long-lived access token as Bearer, LAN only, read-only by default | form and LAN rule; not yet with the real app. OAuth 2.1 + PKCE is still to do |
| Blender | `mcp-for-blender==2.3.3` (uv), `install-addon`, telemetry off, safe mode, `execute_blender_code` = exec, online tools blocked | `install-addon` needs Blender on the PC (without it the installation stops with Blender's "addons directory not found"); not yet with the real app |
| ComfyUI | `comfy-mcp==0.11.0` (uv), `COMFYUI_URL`, partner and account tools blocked | installed for real with uv and started (41 tools listed, partner tools shown as always off) on Linux; not yet with the real app |
| Git | `mcp-server-git==2026.11.27` (uv), `--repository <folder>` | installed for real with uv (managed Python 3.12) in Electron on Linux, `git_status` on a test repository; not yet on Windows |
| DaVinci Resolve | `davinci-resolve-mcp@5.7.2` (npm) with uv's Python 3.12, `setup --clients manual`, its files in StarkLLM's folder (`DAVINCI_RESOLVE_MCP_INSTALL_ROOT`); "Studio required" | installed for real on Linux; its setup's last check needs Resolve and is reported as a warning; not yet with the real app |
| GIMP 3.2 | `gimp-mcp-plugin==0.6.0` (uv), `install-plugin`, `call_api` blocked | `install-plugin` needs GIMP's config folder (start GIMP once); not yet with the real app |
| OBS Studio | StarkLLM's own connector (obs-websocket v5, port 4455, password in Credential Manager), seven tools | against a mock obs-websocket server (password handshake, all tools); started in Electron as Node; not yet with the real app |
| Excel, Word | `mcp-office[com]==0.7.0` (uv), `excelmcp` / `wordmcp`, read-only unless allowed, `run_macro` blocked, `EXCEL_ENABLE_MACROS=false` | Windows only (COM); not yet tried |
| Paperless-ngx | `paperless-ngx-mcp@3.6.1` (npm, Node 24), `PAPERLESS_PROFILE=organize` (no delete, mail, share or workflow tools), token in `PAPERLESS_API_KEY`, home network only, read-only by default; needs Paperless-ngx 3.6 | catalog, form and tiers; not yet with a real Paperless |
| Nextcloud | `nextcloud-mcp-server==0.282.1` (uv), `run --transport stdio` with notes, calendar, contacts, files, Deck and Tables, app password in `NEXTCLOUD_PASSWORD`, home network or (only with https) the internet, read-only by default | catalog, form and tiers; not yet with a real Nextcloud |
| Time | `mcp-server-time==2026.12.25` (uv), `--local-timezone` filled in by StarkLLM, three tools that read the clock | catalog and the time zone (a Windows zone name); not yet started |
| MarkItDown | `markitdown-mcp==0.0.1a9` (uv), folder picker, `convert_to_markdown` with an argument rule: only documents inside the folder (a list of endings, no sound or video by content), handed over as a `file:` address; plugins off, `ORT_DISABLE_TELEMETRY=1` | catalog, rule and call against the test server; not yet installed for real |
| Docling | `docling-mcp[local]==3.5.1` (uv); folder picker; `--transport stdio conversion generation`, `DOCLING_MCP_CONVERSION_MODE=local` (its default is a conversion service on the internet), read-only; `convert_directory_files_into_docling_document` blocked; the argument rule on `source` (documents inside the folder: no pictures, sound or video). Text recognition is off (`DOCLING_MCP_DO_OCR=false`): its models would be downloaded from another server the first time a scan is read; pages that are only a picture are not read, and for a document without text the assistant gets a note (`emptyResult`) instead of an empty answer. Its setup builds the pipeline the program uses and so fetches the models from Hugging Face into the data folder; then it runs with `HF_HUB_OFFLINE=1` | catalog, setup steps, question before installing; CI round on Windows and macOS (setup hosts, space measured from the outside, a PDF and a scanned PDF read with no network) |
| Windows control (advanced) | `windows-mcp==0.9.0` (uv, Python 3.14), `serve --exclude-tools PowerShell,Registry,FileSystem`, `ANONYMIZED_TELEMETRY=false` | Windows only; not yet tried |

Windows Credential Manager: the PowerShell script was run on Windows 11 for a read of a missing entry (loads the
PasswordVault, reads the request, answers "none"); storing and removing were tested with the store mocked only.

For OBS no third-party server was taken for v1: none was reviewed in enough depth to trust it with the stream key's
account, and the job is small. StarkLLM's connector has only the seven tools it needs (no generic "send any request"),
listens on no port and talks only to `127.0.0.1`.

## The iPhone app (plan; the app in `mobile/ios` does not have this yet)

The future StarkLLM app for iPhone will not run MCP servers itself (iOS does not allow starting other programs, and
the apps it would control - Blender, Resolve, OBS, Zotero - run on the PC). It uses the connections **through the PC**:

1. **StarkLLM on the PC as MCP server for the phone.** The phone already reaches the PC over the encrypted phone link
   ([android-companion.md](android-companion.md), [phone-away.md](phone-away.md): TLS with the PC's own certificate,
   pinned when pairing; away from home through the relay, which sees only encrypted bytes). A new allow-listed route on
   that link, `POST /phone/mcp`, speaks MCP (Streamable HTTP, JSON-RPC) and offers **only the tools the user turned on
   for the phone**: a second switch per tool ("also from the phone"), off by default. The desktop app proxies each call
   to the connection with exactly the rules above (tiers, pins, blocked tools, audit log with "from: iPhone").
2. **Approval stays with a person.** A read tool allowed for the session on the PC is not automatically allowed from the
   phone. Write and exec tools ask on the phone (the card shows the full arguments) and, for exec/send/delete, can be
   set to need a confirmation on the PC as well. The chain rule applies per phone chat.
3. **Secrets never leave the PC.** The phone gets tool names, descriptions and results, never an API key, token or
   password from Credential Manager.
4. **App Intents.** The iPhone app exposes a few App Intents ("Ask StarkLLM", "Run a connection tool", "Start
   recording in OBS", "Find in my Zotero library"), so Siri, Shortcuts and the Action button can use them. An intent
   sends the request over the phone link; iOS shows its own confirmation for intents that change something
   (`requestConfirmation`), and the PC still applies the tier rules. Intents are generated from the tools the user
   allowed for the phone (parameter types from the input schema; only simple types; others are not offered).
5. **Offline and privacy.** At home the link is direct (LAN); "Fully offline" on the PC closes it as today. The
   privacy table gets a row for "phone uses connections" (feature `phone_link`, no new host).

Order of work: the `/phone/mcp` route and the per-tool phone switch on the PC (testable with the Android app first),
then the iPhone app with the same pairing, then App Intents.

## n8n (the user's own instance)

Settings › Local Tools › **Your own n8n** (`desktop/n8n.js`, rules in `desktop/n8n-core.js`) connects the assistant to
the user's own n8n through n8n's built-in MCP server (`<address>/mcp-server/http`, turned on in n8n under
Settings › AI › Instance level MCP; "Connect a client" → access token, or paste the mcpServers JSON n8n shows). StarkLLM never clicks n8n's web page for this, and it does not bundle, host or install n8n: the
user runs n8n themself. UI text writes the name in lowercase ("n8n") and implies no partnership.

**Which n8n.** Use n8n 2.50.19 or newer, 3.7.5 or newer, or 3.8.1 or newer, and keep n8n up to date: older versions miss
fixes from n8n's makers. The help page says the same (all languages). The versions named below (2.49.9, 3.5) are only
the ones the tests and measurements were taken with; they are not a recommendation.

- **Setup:** the address (default `http://127.0.0.1:5678`; the MCP address pasted from n8n works too) and one of two
  ways to sign in. `n8n.json` keeps only the address, the added hosts and which way (`auth`: `oauth` or `token`).
  - **Sign in with n8n (recommended, 2.8.2; `desktop/n8n-oauth.js`).** Why: n8n's static instance-MCP token becomes
    invalid on every restart of n8n, because n8n makes new signing keys; the user had to make and paste a new token
    each time. An OAuth refresh token is kept in n8n's database and survives a restart. How: StarkLLM reads n8n's
    public metadata (`/.well-known/oauth-authorization-server` under the address, and
    `/.well-known/oauth-protected-resource/mcp-server/http` for the resource name), registers itself as a public client
    (RFC 7591, `token_endpoint_auth_method: none`, client name "StarkLLM", redirect
    `http://127.0.0.1:<free port>/callback`), and opens n8n's own authorize page in the user's default browser with the
    authorization code flow, PKCE S256 and a random `state` (both from `crypto.randomBytes`). The user signs in and
    allows StarkLLM in n8n's page; StarkLLM never sees the n8n password. A one-shot server on 127.0.0.1 (only that
    address, only `/callback`, only with the `Host` 127.0.0.1:<port>) takes the answer, checks the state, shows a
    plain-text "You can close this tab" page without script, and closes after the answer or after 5 minutes. Then the
    code is exchanged for tokens. The client id and the refresh token are connection secrets (`n8n/oauth-client`,
    `n8n/oauth-refresh`); the access token stays in memory.
  - **Using it:** the access token is sent as `Authorization: Bearer …`. When it has expired, or when n8n answers 401
    (after a restart of n8n), StarkLLM refreshes it once silently and repeats the call once. When n8n returns a new
    refresh token (rotation), it replaces the stored one. When the refresh is refused, the Settings page shows
    "Sign in to n8n again" (error code `signin-needed`) with a button, and the chat result says so.
  - **Scopes:** only what the tools below need, derived from their `needs` (the mapping is in `n8n-oauth.js`,
    `SCOPE_OF`), with n8n's own scope names (n8n 2.49.9, `mcp-scopes.js`): `workflow:read`, `workflow:write`,
    `workflow:execute`, `execution:read`. n8n lists only the tools of granted scopes, so without `workflow:write` no
    tool to create or change is offered (real n8n, 16 Dec 2026: the older names `workflow:create` and so on are not
    n8n's, and every write tool was hidden). An n8n that lists only older fine-grained names in `scopes_supported`
    gets those; otherwise only scopes n8n lists are asked for. Never `credential:*`, `project:*` or `agent:*`.
  - **Protected instance:** n8n can refuse every change with "This instance is protected". The chat result then says
    so plainly (nothing was changed), and Settings shows it with what the n8n admin can do.
  - **Rules:** every endpoint n8n names must be on the origin of the address the user entered (`localhost`,
    `127.0.0.1` and `[::1]` with the same scheme and port count as one place, because n8n names itself `localhost`
    by default); requests go to that address only, and redirects are refused. Otherwise the sign-in is refused
    (`oauth-other-origin`): enter the address n8n itself uses, or use a token. When n8n refuses the registration
    (`oauth-registration-refused`) or offers no OAuth, the Settings page says so and the token way stays.
  - **Disconnect** revokes the refresh token at n8n's revocation endpoint (best effort) and removes both secrets.
  - **Access token (the other way):** the MCP access token the user creates in n8n ("Use an access token instead").
    It is a connection secret (`secret-store.js`, key `n8n/mcp-token`), sent only as `Authorization: Bearer …` to
    that address. It stops working when n8n restarts.
  - **Health check and Reconnect (2.8.2, #577):** opening the panel and its **Reconnect** button run `n8n:health`:
    with a connection, one `tools/list` request; when that fails, or there is no connection, one new connect (a sign-in
    with OAuth renews itself there). The panel shows when n8n last answered. A timer does the same every 5 minutes: a
    connection that is up is checked, and one lost because n8n did not answer (or answered with an error) is tried
    again, so it comes back by itself; nothing that needs the user is retried. When n8n refuses the saved access token
    (on connect, on the health check or in a chat call), StarkLLM removes it from the secret store and the panel says
    so (`token-cleared`); a refused token pasted just now is removed too and the panel says "refused". In a chat call,
    a refusal also takes the n8n tools out of the chat until the user acts. A refused OAuth sign-in is not removed:
    signing in again replaces it and revokes it at n8n.

  No token, code or verifier is ever written to `n8n.json`, a log, the call log, a result or an error text (errors
  of the sign-in carry only a code).
- **Address rules** (`checkAddress`): this PC or the home network (netguard's `this_pc` and `lan` zones); an internet
  host only when the user added it under "Other hosts", and then only with https. Never `0.0.0.0`/`::`, never an
  address with a name and password, never one of StarkLLM's own ports (`local-allow.js` `isOwnAddress`).
- **Tools** (`ext__n8n__*`, offered first in the chat's tool list): `list_workflows`, `get_workflow`,
  `workflow_sdk_reference`, `search_nodes`, `get_node_types`, `validate_workflow`, `create_workflow_simple`, `create_workflow`,
  `update_workflow`, `set_workflow_schedule`, `test_workflow`, `run_workflow` (always `executionMode: manual`, never
  the live version), `get_execution`, `show_workflow_result`, `activate_workflow`, `deactivate_workflow`, `delete_workflow` (n8n archives it),
  `list_backups`, `restore_backup`. A tool is offered only when the n8n tools it needs exist (an older n8n offers fewer).
- **Edits** (`update_workflow`): n8n 2.49.9 takes a `setNodeParameter` path only as a JSON Pointer
  (`/rule/interval/0/triggerAtHour`); StarkLLM turns the usual spellings (`rule.interval[0].triggerAtHour`,
  `parameters.rule`, `rule`) into one and refuses `__proto__`, `constructor`, `prototype` and empty segments itself
  (`desktop/n8n-paths.js`). A node name the workflow does not have stops the batch before n8n with the real names and
  the closest one; a name that differs only in case or spaces is taken as the real one. `set_workflow_schedule`
  (`desktop/n8n-schedule.js`) sets the time of day of a Schedule Trigger (`triggerAtHour`/`triggerAtMinute`, or the
  minute and hour of a plain cron) and reads it back.
- **Results in the chat** (`desktop/n8n-results.js`; owner's demo, 17 Dec 2026): after `run_workflow` ends with
  success, StarkLLM reads the run back with `get_workflow_execution` (`includeData`, at most 25 items per node) and
  adds the output of its last step as text (a headline list as "- title (link)"; other data cut to 1500 characters),
  marked as data, with the line to show it to the user. `show_workflow_result` does the same for the newest finished
  run of a workflow (`search_workflow_executions`, scope `execution:read`), e.g. the 7:00 run of a switched-on
  workflow.
- **When n8n cannot be reached from the chat** (`n8n:open-page`, `frontend/src/utils/n8nReach.js`): a step of the
  newest answer that fails because n8n does not answer, its MCP access is off, the sign-in ended or the token was
  refused opens, once, the page the user needs in the default browser: n8n itself (`<address>/`, where n8n shows its
  own sign-in), n8n's MCP settings (`<address>/settings/mcp`), or StarkLLM's OAuth sign-in at n8n. The card says in
  one sentence what to do there; when the user comes back to StarkLLM (window focus) it checks n8n again (`n8n:health`)
  and offers the step again. StarkLLM does not run n8n, so it never starts it; every password is typed by the user in
  n8n's page.
- **Simple steps and templates** (`create_workflow_simple`, `desktop/n8n-simple.js`; 2.8.2): small local models
  (llama3.1:8b, qwen3.5:9b, qwen3:14b; Topol, 12 Dec 2026) could not write n8n Workflow SDK code. This tool takes
  plain JSON instead: a template id with a few fields (`schedule_rss_text`, `schedule_rss_email`, `schedule_rss_file`,
  `schedule_http_file`, `daily_call_url`, `every_minutes_call_url`, `webhook_set_respond`, `manual_http_if`,
  `manual_set`) or up to 20 steps in order, each `{type, name?, params}`.
  Step types: `manual_trigger`, `schedule_trigger`, `webhook_trigger` (step 1 only), `set_fields`, `http_request`,
  `if`, `wait`, `send_email` (no credentials: the user picks the mail account in n8n), `respond_to_webhook`, `code`
  (the result warns). Steps are connected in order; an `if` passes to the next step on its true branch. Every value is
  checked (types, names, unknown keys, URLs http/https only and without a name or password, times, paths, emails, at
  most 20 steps) before anything reaches n8n. StarkLLM then writes the SDK code itself, every value through
  `JSON.stringify`, in the form of n8n's SDK reference: no import line (n8n refuses imports), one `const` per node
  (`trigger`, `node`, `ifElse`), `export default workflow(…).add(…).to(…)`, `.onTrue(…)` for the IF. It goes the same
  way as `create_workflow` (`validate_workflow`, `create_workflow_from_code`, read-back). The workflow is created
  switched off and the read-back must show it off; switching it on stays `activate_workflow` with the yes. A copy of
  the new workflow is kept in the backups folder as `<time>-create.json`, and the call is in the call log.
  News (`desktop/n8n-news.js`): `schedule_rss_text` keeps the headlines as text (Schedule, RSS, the titles and links,
  a final "Headlines as text" step) for `run_workflow`/`show_workflow_result`. The mail template is built only when
  the user asks for a mail or gives an address ("als Text zeigen", "ohne E-Mail", "show me" in the ten languages get
  the text template; so do steps that write the feed to a file for a request to show it). A well-known source named
  without an address (Tagesschau, Spiegel, Zeit, FAZ, heise, DW, BBC and its Persian, Arabic, Chinese, Turkish and
  Spanish services, New York Times, Guardian, NPR, Al Jazeera, Le Monde, France 24, El País, ANSA, Repubblica, NTV,
  NHK; each checked on 17 Dec 2026) becomes its feed; any other source needs its address from the user. A feed address
  with a counting or repeated number in it (`…/1234567890.xml`) is refused as made up, with the real feed of that site
  when it is one of these.
  Fields the call left out (`desktop/n8n-fill.js`; Topol film v3, 17 Dec 2026: qwen3:14b sent `schedule_rss_text`
  without `time` and `url`, then a malformed retry): the chat card sends the user's latest question with the call,
  and StarkLLM fills a missing field from it only when it is unambiguous: one time of day ("7 Uhr", "07:00", "7am",
  "à 8h", "7点", "7時", Persian and Arabic digits; an evening word makes 7 into 19:00), one known news source (its feed),
  a mail address (only one), and the name after a naming word or a name-like word after "workflow". The result says
  what StarkLLM filled in. What is still missing becomes one concrete question for the model to ask, with the same
  call to repeat. The question is used only for this and is not stored in the workflow. When the model's
  `create_workflow_simple` call is malformed and the question names one known source and one time (and no mail or
  file), the card asks the app to build `schedule_rss_text` from the question; it runs like the call would have (no
  question, switched off; after content of other sources it needs the tick and is not built), and only a verified
  create replaces the "malformed" result for the model.
  When that question asks to run the new workflow now ("und führe ihn einmal aus", "run it once", "show me now",
  and the same in the ten languages; not "activate" and not a schedule such as "jeden Morgen"), the result tells the
  model to run it with `run_workflow` without asking again in words: since 2.9.2 every run asks for its own yes on the
  card, and the yes of the create does not count for it. It never switches it on.
  The message is read as written and also with German umlauts spelled out ("fuehre", "ausfuehren", "taeglich") and
  with accents left out. Results describe switching on in the user's words (say "activate it" and confirm the card);
  tool names are marked "for you", and every result that names a tool tells the model never to name tools to the
  user (`desktop/n8n-words.js`).
  The chat passes its model name; for an Ollama model of about 14B or less (the size in its tag), `create_workflow`,
  `workflow_sdk_reference` and `validate_workflow` say "NOT for your model: use create_workflow_simple"; otherwise
  they say "Advanced, for large models".
- **Questions** (owner's decision, 8 Dec 2026, kept on 15 Dec for 2.8.2; for 2.9.2 on 26 Dec: "always ask before
  running or testing a workflow"): everything runs without a question except `run_workflow`, `test_workflow`,
  `activate_workflow` and `delete_workflow`, which wait for the yes in the chat's tool card every time. The card of a
  run says it uses the real services; the card of a test run says which steps get test data and that the others run
  for real. `restore_backup` is the
  undo (it makes its own backup first) and runs without a question in the chat, also for a deleted workflow; the
  **Restore** button in Settings asks first in the panel's dialog. The card of activate and delete shows the
  workflow's name as n8n has it now; for an unknown workflow it says so and names the closest workflows (when a restore
  card asks, after content of other sources, it shows the backup's name and whether the workflow was deleted). When a tool gets a workflow n8n does not know, its result names the three
  closest workflow names (by name or id; only for something that can be a name or an id). As for every connection, once content of another
  source (documents, mails, web pages, another connection) is in the chat, a tool that changes or runs asks again with
  the second tick; n8n's own answers about itself do not count for this. **Outside data** (owner's decision, 21 Dec
  2026; one definition in `desktop/outside-data.js`): once the chat has read text that neither the user nor StarkLLM
  wrote (documents, mails, attachments, web pages, web search, web tasks, pictures, the result of another connection,
  and the output of an n8n run: `get_execution`, `run_workflow`, `test_workflow`, `show_workflow_result`), the chat is
  marked (per chat, kept across turns and restarts) and `create_workflow`, `create_workflow_simple`, `run_workflow`,
  `test_workflow`, `activate_workflow` and an `update_workflow` that adds or sets more than names, notes, tags or
  positions ask with the yes and the tick. The card says why it asks and shows the workflow, its node types and the
  addresses it can reach, as far as the call and n8n show them. The mark comes from where a text came from, never from
  what it says. In n8n's editor (web task) running and switching on are always clicks the user is asked about, and
  only StarkLLM's own templates are pasted. Every call is in the call log, marked `auto` when it ran
  without a question. The privacy switch (Offline, Confidential) turns the connection off.
- **Backups:** before `update_workflow`, `delete_workflow` and `restore_backup`, the workflow as n8n returns it is
  written to `<profile>/n8n-backups/<workflow id>/<time>-<action>.json` (importable in n8n); the last 20 of each
  workflow are kept. The tool card offers "Restore the version before this change", which calls `restore_backup`:
  n8n's `restore_workflow_version` with the backup's version id. Settings › Local Tools › Your own n8n lists the
  backups per workflow (name, time, what they were taken before, whether n8n still has the workflow) with a
  **Restore** button for each; it asks first and is in the call log (`n8n:backups`, `n8n:restore`).
  - **A deleted workflow** (in n8n's archive, or no longer found): n8n's MCP tools cannot unarchive, and n8n's SDK
    interpreter does not allow `workflow.fromJSON` (only the builders and methods allow-listed in
    `@n8n/workflow-sdk` `ast-interpreter/validators.ts`). So `desktop/n8n-import.js` writes the backup as SDK code:
    one `const` per node (`node`, `trigger` for trigger types, `sticky` for notes) with its type, version, name,
    parameters, position, credentials (id and name only, as in n8n's JSON), webhook id and node settings; every node
    added with `.add(…)`; every main connection with `.connect(source, output, target, input)`; statements of at most
    40 calls (the interpreter's evaluation depth). Every value goes through `JSON.stringify`. Then the same way as a
    create: `validate_workflow`, `create_workflow_from_code`, read-back. It is a NEW workflow (new id), switched off;
    the result is verified only when n8n reads back the backup's nodes (name and type) and main connections and the
    workflow is off. A copy is kept as `<time>-create.json` of the new id. Refused with the reason, and with the path
    of the backup file to import by hand: AI sub-node connections (`ai_*`), more than 200 nodes, two nodes of one name,
    a connection to a missing node. Restoring the same backup again creates nothing when a workflow of that name with
    the same graph is already in n8n.
- **Read-back:** after every write StarkLLM reads the workflow (or the run) back with `get_workflow_details` /
  `get_workflow_execution` and reports only that. A result says "NOT verified" when the read-back does not show the
  change (n8n's answer alone never counts as "saved"); the card shows "verified" or "not verified".

Tests: `desktop/test/n8n-core.test.js` (address rules, tool table, backups, every tool against a stand-in for n8n's
MCP server, `desktop/testdata/fake-n8n-mcp.js`, including an n8n that claims success without saving),
`desktop/test/n8n-chat.test.js` (the chat path through `mcp.js`: what runs without a question, the yes for activate
and delete, the second tick, the privacy switch, the token kept out of files and logs),
`desktop/test/n8n-simple.test.js` (templates and step types to SDK code, every check, the whole way through the
stand-in), `desktop/test/n8n-import.test.js` (a backup to SDK code: only the interpreter's allowed calls, values inside
JSON, both outputs of an IF, second inputs, notes, long workflows split, every refusal) and
`desktop/test/n8n-oauth.test.js` (the sign-in against the stand-in's OAuth endpoints: the full sign-in, a call after a
"restart" of n8n that refreshes silently, a refused refresh that asks to sign in again, a wrong state, an endpoint on
another origin, a refused registration that keeps the token way, Disconnect revoking, and no token in logs, the call
log or files). The stand-in follows n8n 2.49.9's public metadata only; the sign-in against a real n8n is still to be
tried.

## Tests

`desktop/test/connections.test.js` (run with the desktop tests): catalog validation, form generation and answers,
secret storage with Credential Manager mocked (secret on standard input, base64, never on the command line or in the
stored entry), risk tiers and the per-call rules (session allowance only for read, second tick after untrusted content,
"Stop all"), the audit log, schema pins (also against a mock MCP server whose description changes), the 0.0.0.0
refusal, `.mcpb` manifest parsing and bad bundles, install commands, netguard refusing downloads while offline, pinned
HTTPS, and the OBS connector against a mock obs-websocket server. `frontend/tests/connections.test.mjs`: the page's
helpers.

`desktop/tools/connections-try.js` installs real packages in Electron (Files, Git, a `.mcpb` bundle; more with
`MORE=zotero,comfyui,...`) from a runtime folder laid out like the installer's, and checks the rules end to end. It
downloads packages, so it is a manual check, not part of `node --test`.
