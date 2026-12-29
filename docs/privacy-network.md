# Every outgoing connection of StarkLLM

StarkLLM's promise: StarkLLM sends nothing unless you turn on an online feature. The exceptions are named here: the
model downloads at the first start, the update check (if you allow it), web tasks you start and the phone link away
from home through the StarkLLM relay. This page lists **every
way the app, its engine and the programs it starts can reach the network** (state of this branch, roadmap phase 3), and
how each one is recorded and switched off. Settings > Privacy and permissions shows the same connections live, and the
"Fully offline" switch there refuses all of them. How to check all this yourself: [verify-privacy.md](verify-privacy.md).

Two layers do the work, and a test fails when code goes around them:

| Layer | Where | Test |
|---|---|---|
| **Desktop app** (Electron main process and the app window) | `desktop/netguard.js`: every request of the main process is announced to it; `webRequest` hook on the window's session | `desktop/test/netguard.test.js`: reads all desktop sources, fails on a new way to connect and on a web address that is not listed here |
| **Engine** (Python backend; since 2.2.1 it runs directly on Windows with its own Python, in Docker Desktop only when the user chooses that in the tray menu) | `backend/app/core/netguard.py`: the only module that may use an HTTP client; a check in `socket` as second line of defence | `backend/tests/test_network_layer.py`: greps the backend for `requests`, `httpx`, `urllib`, raw sockets, and for libraries with their own client that run outside the guard |

The log (`network-log.jsonl` in the app's profile folder, `data/network_log.jsonl` in the engine's data folder) holds
**time, host, port, purpose (feature), bytes sent and received, result**. It never holds a path, a query, a search
term, a file name or a body. It stays on the PC and is exported only by the user (CSV or JSON, Settings > Privacy and
permissions).

## The table

"User-controlled": can the user prevent it? "Default": is it on in a fresh install? "Offline": what the "Fully
offline" switch does to it. Feature = the key shown in the list.

### Desktop app (Electron main process)

| # | What | Host | When | Why | User-controlled | Default | Offline | Feature |
|---|---|---|---|---|---|---|---|---|
| D1 | Update check | `api.github.com` (releases/latest) | at start, tray menu "Check for Updates", Settings > About | tell about a newer version (sends no data except what any HTTPS request carries) | yes: asked once at the first start; tray switch | **off until the user agrees** | not done, a manual check says why | `update_check` |
| D2 | Update download | `github.com` and the release file host it redirects to | only after "Download and install" | replace the app | yes, every time | off | refused | `update_download` |
| D3 | Link "download page" | `www.starkllm.com` | only when the user clicks it | open in the user's own browser | yes | - | opens the browser (not a connection of the app) | - |
| D4 | Ollama installer | `ollama.com`, then the release file host it redirects to | only after "Install Ollama for me" | install the local AI runtime | yes | off | refused | `ollama_install` |
| D5 | Engine images (only when the engine runs in Docker Desktop) | `ghcr.io` (token, manifests: by the app; layers: by Docker) | start of an installed app when the engine is missing or older than the app | get the engine of this version | not optional for a first start (the app cannot run without the engine); one time per version | on, when needed | skipped: the engine files already on the PC are used; without them the app says what to do | `engine_download` |
| D5b | Engine package (without Docker) | `github.com` (release of the app's version) and the release file host it redirects to | start of an installed app when the engine package of this version is neither inside the installer nor on the PC yet (installers since 2.2.1 bring it, so this happens only with builds without it) | get the engine of this version with its own Python (about 380 MB download, 870 MB unpacked) | not optional for a first start without Docker; one time per version | on, when needed | refused before anything is sent; the app says to start once online | `engine_download` |
| D6 | Engine build | `registry-1.docker.io`, `pypi.org`, `deb.debian.org` (by Docker) | only when D5 fails, or in a run from source | build the engine on this PC | no (fallback) | on, when needed | skipped | `engine_build` |
| D7 | AI model download | `registry.ollama.ai` (by the local Ollama, on the app's request) | first start for models that are missing (`qwen2.5:7b`, `nomic-embed-text`, `llava`, or ones that fit the PC) | the models StarkLLM needs | not for the first start (chat needs a model); later yes (Model Hub is a click) | on, when needed | refused; the start continues with what is installed and says which model is missing | `model_download` |
| D8 | App window requests | any host the page asks for | none by StarkLLM's own page (no CDN, no web fonts, no analytics; images of other sites are blocked in answers) | - | - | none | cancelled | `ui` |
| D9 | Links in answers and documents, and on the "what is missing" page (`www.docker.com`, `ollama.com`, `www.starkllm.com`) | the linked site | only when the user clicks | open in the user's own browser | yes | - | opens the browser (not a connection of the app) | - |
| D10 | Local calls | `127.0.0.1` (engine, Ollama, UI) | always | the app talks to its own engine | - | on | allowed (counted, not listed) | - |
| D11 | Phone link (incoming) | a paired phone on the home network connects to the app (port 47615 or the next free one, TLS with the app's own certificate; listened on the PC's home addresses only, not on networks Windows marks as Public) | only after the user turned it on in Settings > Phone and paired a phone with the QR code | the StarkLLM app for Android asks about the documents on this PC ([android-companion.md](android-companion.md)); only an allow-list of engine calls, never settings, backup, online providers, web search or cloud models | yes: off by default, "Turn off" closes the port, "Remove" revokes a phone | **off** | the port is closed and every connection refused | `phone_link` |
| D12 | Web tasks ([web-tasks.md](web-tasks.md)) | the sites of the task the user typed (search: `duckduckgo.com`), and the local Ollama for each step | only after the user switched on "Web task" in the chat and sent a task | StarkLLM does the task on websites in its own browser window (own storage; no permissions; no downloads by a task; web pages cannot reach this PC or the home network). The same window is the user's browser with tabs ([browser-features.md](browser-features.md)): the pages the user opens, and downloads the user starts and places in the save dialog, are requests of this row too. The icon of a site is asked once from the server of the page that is open, without cookies (no other host, not for local tools, not while a task works there) and kept in memory only. Favourites, history, the start page and the downloads list make no connection (no sync) and stay on the PC, encrypted per account | yes: per task, Stop, closing the window; a yes before every risky click; each page and download by the user | **off** | cannot start; a running task ends; pages and downloads are refused | `web_task` |
| D13 | Terminal of tasks ([web-tasks.md](web-tasks.md#terminal-help-with-code-in-a-project-folder)) | none by StarkLLM itself; a command the user allowed may connect (for example `npm install`, `git push`) | only with a project folder the user chose and a yes for each command (a few looking commands run without asking) | commands run as programs of the user, **not** through StarkLLM's network layer, so they are not in the network log | yes: per command; Stop | **off** | commands that use the internet are refused; the folder can still be used | (not recorded) |
| D14 | Phones away from home ([phone-away.md](phone-away.md)) | the StarkLLM relay (`relay.starkllm.com`, WebSocket) | only while "Phones away from home" is on in Settings › Phone and at least one phone is allowed away from home; while that switch is on, also once for a few seconds right after a phone is paired (or when the switch goes on), to register that pairing's relay id | the relay introduces a paired phone to this PC and passes the bytes on; the TLS stays between the phone and this PC (certificate pinned at pairing), so the relay sees encrypted bytes only, no content and no device token | yes: the switch, and per phone | **off** | the relay connection is closed | `phone_relay` (out), `phone_link` from "StarkLLM relay" (in) |
| D14b | Phones away from home, directly ([phone-away.md](phone-away.md#direct-connection-option-15)) | a paired phone itself: over IPv6 this PC connects to the phone's address and port for up to 8 seconds while the phone connects to this PC (the outgoing attempt opens the home router's firewall for exactly that phone); or the phone connects to the router port of D14c; or, over IPv4 behind NAT, this PC and the phone send each other UDP probes for up to 6 seconds to the public address and port the phone named (only literal public IPv4 addresses), then a stream over that UDP path (each side's public address from a public STUN server, D14d) | only while "Phones away from home" and "Try a direct connection first" are on, the phone is allowed away from home and the relay has not turned direct connections off (`relay-direct off`); the phone asks for it through its connection over the relay | a faster way without the relay; the relay stays the fallback. Before TLS the phone shows a key that is valid for 15 minutes and this phone only (HMAC, a nonce counts once); then the same TLS with the pinned certificate, device token and rules as at home. The log names "paired phone (direct)", not the phone's address | yes: the switch, and per phone | on with "away from home" (it opens no port on the router; after the first UDP ask this PC keeps one UDP port bound until the feature is turned off, answering only packets with a paired phone's key) | refused, keys dropped | `phone_direct` (in and out) |
| D12b | Local tools in the StarkLLM browser window ([web-tasks.md](web-tasks.md)) | only the address on this PC the user typed (for example `http://127.0.0.1:5678`): `127.x.x.x`, `[::1]` or `localhost` with its port; never the home network or the internet | only after the user typed the address in Settings > Privacy and permissions and said yes in a dialog of the app; a task works there only when its text names the address | the user's own tool on this PC is opened in a tab of its own with its own storage; that tab reaches nothing else, and pages of the internet cannot reach the tool | yes: Remove in Settings; a yes before every click that runs, activates, deletes or sends | **off** (empty list) | not opened | `web_task_local` |
| D14d | Public STUN server for direct connections over UDP ([phone-away.md](phone-away.md#direct-over-udp-ipv4-through-nat)) | `stun.cloudflare.com`, UDP port 3478 (Cloudflare's free public STUN server; StarkLLM runs none of its own): a plain STUN binding request of 20 bytes (no attribute, it names no app); the answer is this PC's public address and port | only when a phone allowed away from home asks for the UDP way (D14b): per such ask one request, repeated at most twice (3 tries, 0.7 s apart) when no answer comes. The phone sends the same request for its own address | the PC learns how the internet sees it, so that it can tell the phone (inside the encryption through the relay). Cloudflare sees the public IP address and port of this PC (and, for the phone's request, of the phone) for that request, as any server one talks to does, and nothing else: no id, no content, nothing that ties PC and phone together. Cloudflare, Inc. already processes the relay's traffic | yes: the D14b switches; and the relay's switch for everyone (`relay-direct off`) | on with "Try a direct connection first" | not asked | `phone_direct` (out, at most once per 10 minutes in the list) |
| D14c | Router port for phones (UPnP / NAT-PMP) | the router of the home network only (the address that answered the UPnP discovery, a home-network address; or x.y.z.1 for NAT-PMP). The SOAP requests name the XML namespaces `schemas.xmlsoap.org`, which are never contacted | only after the user turned on "Open a port on the router" | the router forwards one TCP port to StarkLLM (lease one hour, renewed while on); behind it only phones with a valid key get an answer, everything else is closed without a word. Removed when the setting goes off, the phone link stops, StarkLLM quits or goes fully offline | yes | **off** | not asked; an existing port is removed | `port_mapping` |
| D14 | Tool servers (MCP) the user added (Settings › Tools; `desktop/mcp.js`, docs/roadmap-2026-12.md R6) | a server on this PC only: a program StarkLLM starts, or `127.0.0.1` / `localhost` (calls to an address are in the network log as `mcp`) | only servers the user added; each tool off until turned on; each call after a yes in the chat | the program is the user's own choice and runs with the user's rights: what it connects to itself is **not** controlled by StarkLLM (the Settings page says so); it gets no secrets from StarkLLM's environment | yes: per tool and per call; Stop; Remove | **off** | servers are stopped and do not start | `mcp` |
| D15 | Installing a connection (Settings › Connections, [connections.md](connections.md); `desktop/connections.js`, `desktop/runtimes.js`) | npm packages: `registry.npmjs.org`; Python packages: `pypi.org` and `files.pythonhosted.org`; on a Mac also the Python that uv manages: `github.com` (astral-sh/python-build-standalone releases) and the release file host it redirects to; on Windows StarkLLM brings the Python | only after the user pressed Install on a catalog entry or a `.mcpb` bundle (Python bundles need Python once); the DaVinci Resolve helper downloads its Python packages from PyPI during its one-time setup | install the pinned package version into StarkLLM's own folder with the bundled uv or Node; no install scripts of npm packages run (`--ignore-scripts`) | yes, every time | **off** | refused before anything is started; the page says why | `connection_install` |
| D15b | The models of a connection, in its setup (Docling: reading the layout, tables and text of pages; Settings › Connections, [connections.md](connections.md); `desktop/runtimes.js` `setupDownloads`) | `huggingface.co` and the download servers it redirects to (`*.hf.co`; measured in CI: `us.aws.cdn.hf.co`) | only during the installation the user started and agreed to, after the question that names the download and its size; never when the connection runs (it runs with `HF_HUB_OFFLINE=1`) | the models go into the connection's own data folder and are removed with it | yes, every time (Docling is not installed) | **off** | refused before anything is started; the page says why | `connection_install` |
| D16 | Home Assistant on the home network (Settings › Connections) | the address of Home Assistant the user typed (only a home-network address: `192.168.x.x`, `10.x.x.x`, `*.local` ...; never `0.0.0.0` or the internet) | only after the user added the Home Assistant connection; each call after a yes in the chat | a connection allowed to leave this PC (the others: D16c): Home Assistant's own MCP Server (Streamable HTTP); the access token is sent to it and is kept in Windows Credential Manager | yes: per tool and per call; Stop; Remove | **off** | refused (home-network addresses count as outside while fully offline) | `mcp` (zone `lan`) |
| D16b | The user's own n8n (Settings › Local Tools › Your own n8n; [connections.md](connections.md#n8n-the-users-own-instance); `desktop/n8n.js`) | n8n's MCP server at the address the user typed (`<address>/mcp-server/http`): this PC or the home network; a host on the internet only when the user added it under "Other hosts", and then only with https; never `0.0.0.0` or StarkLLM's own ports | only after the user connected it with an access token made in n8n; the assistant's calls in the chat (list, explain, create, edit without a question; run, test run, activate and delete after a yes) | the access token is sent only to that address and kept in Windows Credential Manager; StarkLLM does not bundle, host or install n8n. What the user's n8n workflows connect to is n8n's own doing, not StarkLLM's | yes: Disconnect; run, test run, activate and delete need a yes in the chat | **off** | refused; the tools are not offered | `mcp` |
| D16c | Paperless-ngx and Nextcloud on the home network, Nextcloud also on the user's own server on the internet (Settings › Connections, [connections.md](connections.md)) | the address of Paperless-ngx or Nextcloud the user typed: Paperless-ngx only a home-network address, as in D16; Nextcloud a home-network address or a host on the internet that the user typed, then only with `https://` (the question before installing says that the address is on the internet) | only after the user installed the connection; each call after a yes in the chat | the connection's own program (`paperless-ngx-mcp`, `nextcloud-mcp-server`) runs on this PC and talks to that address itself; the Paperless token or the Nextcloud app password is kept in Windows Credential Manager and passed in the program's environment. StarkLLM checks the address before the start; what the program sends is not in StarkLLM's network log (see "Connections the user installed" below) | yes: per tool and per call; Stop; Remove | **off** | the program is stopped ("Fully offline" stops every connection) | - |

The texts the model reads for creating an n8n workflow (`desktop/n8n-simple.js`) show `example.org`, the reserved
example domain, in calls to copy; StarkLLM never contacts it.

The known news feeds of `desktop/n8n-news.js` are addresses StarkLLM writes into an n8n workflow when the user names
a source without its address ("Tagesschau", "BBC"). The user's own n8n fetches them when that workflow runs (D16b);
StarkLLM itself never contacts them: `www.tagesschau.de`, `www.spiegel.de`, `newsfeed.zeit.de`, `www.faz.net`, `www.heise.de`, `rss.dw.com`, `feeds.bbci.co.uk`, `rss.nytimes.com`, `www.theguardian.com`, `feeds.npr.org`, `www.aljazeera.com`, `www.lemonde.fr`, `www.france24.com`, `feeds.elpais.com`, `www.ansa.it`, `www.repubblica.it`, `www.ntv.com.tr`, `www3.nhk.or.jp`.

Not present: crash reports, telemetry, usage statistics, advertising or feature flags. Electron's `crashReporter` is
not started; the code has no analytics library.

### Engine (backend)

| # | What | Host | When | Why | User-controlled | Default | Offline | Feature |
|---|---|---|---|---|---|---|---|---|
| E1 | Web search | `duckduckgo.com` (`html.duckduckgo.com`); only when it does not answer, the next one: `startpage.com`, then `mojeek.com`; when none answers, Wikipedia's public search API (`<lang>.wikipedia.org`, then `en.wikipedia.org`). One engine at a time; the library default would ask several at once | per question, only with the "Web Search" button on | add search results to the answer; the question is sent | yes, per question | **off** | button disabled, request refused | `web_search` |
| E1b | Web search with the user's own key ([search-key.md](search-key.md)) | `api.search.brave.com` or `api.mojeek.com`, the service the key is for | per question with the "Web Search" button on, before E1; and on "Test the key" | add search results to the answer; the question and the key are sent, nothing else; the pages found are not kept | yes: remove the key | **off** (no key) | button disabled, request refused | `web_search_key` |
| E2 | Web page import, and reading a page in the chat | the address the user typed | only after "+ Web URL", or in the chat after a click on "Read ... and answer" ([open-website-from-chat.md](open-website-from-chat.md)) | read a page into the workspace, or for one answer | yes | off | refused | `web_import` |
| E3 | YouTube import | `www.youtube.com` | only after "+ YouTube Video" | title and transcript | yes | off | refused | `youtube_import` |
| E4 | GitHub import | `api.github.com`, `raw.githubusercontent.com` | only after "+ GitHub Repo" | read a repository | yes | off | refused | `github_import` |
| E5 | Online AI provider | the base URL the user entered (presets: `api.openai.com`, `api.deepseek.com`, `openrouter.ai`, `api.groq.com`) | every chat while such a provider is selected in Settings; the question, the retrieved passages and the API key are sent (where the key is kept: [cloud-key.md](cloud-key.md)) | use an online model | yes (choose a local model) | **off** (provider "ollama") | refused with a message that says why; the chat page shows a badge while one is used | `cloud_llm` |
| E6 | Live prices widget | `query1.finance.yahoo.com`, `api.coingecko.com` | only after the user switches the widget on (the browser used to ask CoinGecko directly: now it goes through the engine) | prices on the home page | yes | **off** | refused | `market_prices` |
| E7 | Speech models | `huggingface.co` | the first time voice input is used, or before when the user clicks "Fetch it" (Whisper base, about 150 MB); a larger model for dictation (Whisper small, about 490 MB, or large-v3-turbo) only after the user said yes to its size; and the first time a recording is uploaded (Whisper large-v3-turbo, about 1.6 GB), if the model is not on the PC | speech to text | yes (do not use voice input or recordings) | off until used | refused (recordings then use the smaller model if it is on the PC) | `speech_model_download` |
| E7b | OCR language pack | `github.com` (`raw.githubusercontent.com`, the Tesseract project's `tessdata_fast`; `OCR_PACK_URL` can point to a mirror) | only after "Download" in Settings > Reading photos and scans | one language file (a few MB) so photos and scans can be read in that language; when the server is busy or the connection breaks, the same request is sent again, at most 4 times in all | yes | off | refused (the button shows the error) | `ocr_language_pack` |
| E7c | Search reranker model | `huggingface.co` (the `onnx-community/gte-multilingual-reranker-base` files of one pinned revision), then the file host it redirects to; `RERANKER_URL` can point to a mirror | only after "Download (358 MB)" in Settings > Document search (administrator) | the optional second search step (`services/reranker.py`): a multilingual model on this PC that reorders the found passages; each file is checked against its SHA-256 before use. Nothing about the user or the documents is sent, and at question time it uses no network | yes | **off** (not downloaded; search works as before without it) | refused before anything is sent (the button says why) | `reranker_model_download` |
| E7d | Voices for reading aloud | `huggingface.co` (files of a pinned revision of `rhasspy/piper-voices`, for Turkish of `ozgurguler/piper-tr-antalia-medium`; for Persian, once it is offered, of `mehdi-hf/tiny-ava` and `mehdi-hf/persian-g2p-tiny`), then the file host it redirects to; only when a file does not arrive from there, `github.com` (a release of StarkLLM; `PLACES` in `services/voice_packages.py`). `STARKLLM_VOICES_URL` replaces both with a mirror | only after "Download (63 MB)" under an answer or in Settings > Look and language > Languages (administrator) | the voice of one language (`services/voice_packages.py`); each file is checked against its SHA-256 before use. Nothing about the user or the text is sent, and reading aloud itself uses no network | yes | **off** (not downloaded; without it the voice of the computer for that language is used, or none) | refused before anything is sent (the button says why) | `voice_download` |
| E8 | Ollama cloud models | `ollama.com` (through the local Ollama) | only when the user picks a model whose name ends in `:cloud` or `-cloud` | run a model on Ollama's servers | yes | off | refused (`models.js` never picks one automatically) | `ollama_cloud_model` |
| E9 | Library telemetry | - | `ANONYMIZED_TELEMETRY=False`, `HF_HUB_DISABLE_TELEMETRY=1`, `DO_NOT_TRACK=1`, `RAGAS_DO_NOT_TRACK=true` are set in `docker-compose.yml` and in `app/core/config.py`. Since 2.7.1 also onnxruntime: pinned to 1.28.0 (the sending part is not in the files of its Linux package), `ORT_DISABLE_TELEMETRY=1` in the Docker image, `docker-compose.yml`, `serve_native.py` and `app/core/onnx_quiet.py`, and its events are switched off when it is loaded. Earlier Docker images: [docker-notice-2.7.1.md](docker-notice-2.7.1.md) | chromadb, Hugging Face, ragas, onnxruntime | - | off | - | - (native code, the network layer does not see it) |
| E10 | Local calls | the local Ollama (`host.docker.internal:11434`), the engine itself | always | embeddings, chat, health | - | on | allowed (counted, not listed) | `ollama` |
| E11 | Code runner | none | "Run" on a code block | run a snippet on the PC | - | the child process cannot open a socket (`_NO_NETWORK`) | same | - |
| E12 | Tools (MCP), Studio, memory, search | none | - | all of them read the PC's own data and use the model of E5/E10; a tool runs only after the user's click | - | - | - | - |
| E13 | Letters from e-mail ([mail-import.md](mail-import.md)) | the IMAP server of the mail account the user added (for example `imap.gmail.com`), port 993 (IMAPS) or 143 (STARTTLS); never without TLS | every N minutes (default 15) while StarkLLM runs, and on "Check now" / "Import older messages" in Settings › Letters from e-mail | attachments (PDF, pictures, Word) of new mails become documents; read-only (EXAMINE, BODY.PEEK), nothing is moved, deleted or sent; the password comes from the Windows key store of the desktop app and is sent only inside the TLS connection | yes: add or remove the account, switch it off, filters | **off** (no account) | no check runs; "Check now" says why | `mail_import` |
| E14 | Scanner on the home network ([design/eyes.md](design/eyes.md)) | the scanner the user chose or typed: only a home-network address (`192.168.x.x`, `10.x.x.x`, `fe80::`, a name such as `scanner.local` that stands only for such addresses; never this PC or the internet). eSCL over https when the scanner offers it (its certificate is remembered at the first contact and must stay the same), else http. No redirects | only after the administrator added the scanner, and when a user opens the Scan window or presses Scan | what the scanner can do, whether it is ready, and the scanned pages; nothing about the user or the documents is sent to the scanner | yes: add, remove, each scan | **off** (no scanner) | refused (home-network addresses count as outside while fully offline) | `scanner` (zone `lan`) |
| E14b | Search for scanners | the mDNS group of the home network (`224.0.0.251`, UDP port 5353; routers do not pass it on): one question for `_uscan._tcp.local` and `_uscans._tcp.local`, answers collected for 2 seconds | only when the user presses Search in the Scan window | find scanners without typing an address; the question names no user and no document | yes, per search | **off** | not asked | `scanner_search` (zone `lan`) |

Any new online feature must use `app/core/netguard.py` (the backend test then covers it) and be added to this table.

### Programs StarkLLM starts or needs, which are not StarkLLM

| What | Connections it makes by itself | What StarkLLM does |
|---|---|---|
| **Ollama** (local AI runtime) | its own update check and model downloads (`ollama.com`, `registry.ollama.ai`) | StarkLLM does not control the Ollama program. It refuses to ask Ollama for downloads or cloud models while offline. To stop Ollama's own update check, turn it off in Ollama's settings or block it in the firewall (see verify-privacy.md). |
| **Docker Desktop** (only when the user chose it for the engine) | updates, telemetry of Docker, image pulls | Same: not controlled by StarkLLM. The "Fully offline" start uses `docker compose up --no-build` and pulls nothing. |
| **Chromium inside Electron** | system proxy auto-detection (WPAD), certificate revocation checks, spell-check dictionary download | The app window's spell-check dictionary download is off while the switch is on. Proxy detection and revocation checks go to your own network or certificate servers when a page is HTTPS; StarkLLM's own page is `http://localhost` and needs none. |
| **Connections** the user installed (Settings › Connections: Blender, ComfyUI, Zotero, GIMP, DaVinci Resolve ...) | the server programs are third-party code that runs with the user's rights; StarkLLM starts them with telemetry switched off where the program allows it (`DISABLE_TELEMETRY`, `ANONYMIZED_TELEMETRY=false`), keeps their online tools switched off (ComfyUI partner tools, Blender asset and 3D generation, Zotero's scite) and gives them none of the user's secrets | Not controlled by StarkLLM beyond that: what such a program connects to by itself is not in StarkLLM's network log. "Fully offline" stops them all. See [connections.md](connections.md). |
| **Build of the installer** (not the user's PC) | `desktop/build/fetch-runtimes.js` downloads uv (`github.com`, astral-sh/uv release) and Node.js (`nodejs.org`) once per release, each checked against a pinned SHA-256 | Happens on the build PC only; the installed app contains them and downloads no runtime. |
| **Windows** | its own services | out of scope |

### Dictation: what is kept

Dictation (the record button in the app and on the phone) never opens a connection: the speech model on this PC writes
the text (E7 is only its one-time download). What the engine keeps for it (`backend/app/services/dictation.py`):

- **In the database on this PC, per account:** the languages the user speaks (Settings > Look and language > Languages >
  "Languages I speak"): language codes the user chose, counters of how often each was used lately and of a language
  that was heard but not named, the speech model chosen, and that the question for the languages was asked (this note
  stays). Protected at rest while protection is on. Never sound,
  never dictated text. "Forget my languages" removes all of it.
- **In memory only:** the last recording of each account, for at most two minutes or until the text is sent, so that
  it can be written down again in another language. It is never written to disk.
- Until the user chose, the engine reads which languages and keyboards are set up in this computer and which languages
  the account's last chat messages are written in, and a phone sends the languages set in its system with a dictation (never its keyboards). Only to choose among them,
  on this PC; none of it is stored or sent (`backend/app/services/dictation_candidates.py`).
- A language is added to the list only by the user: one that was heard clearly several times is proposed, not added.
- Names of the open workspace and its newest documents (at most 160 characters) are given to the speech model on this
  PC as a hint. They are read for each dictation, and neither stored nor sent.
- A larger speech model (E7) is fetched for dictation only after the user's click, with its size shown.

## What "Fully offline" does

1. **Engine**: `netguard` refuses every HTTP request except to this PC (`localhost`, `host.docker.internal`, the Ollama
   address). Libraries with their own client (web search, YouTube, speech model download) run only inside
   `netguard.external()`, which refuses first. Underneath, a check in `socket` refuses `connect` and name lookups
   (DNS) for any other address, which also stops libraries that do not know about the guard. Models whose name ends in `cloud` are
   refused.
2. **App**: no update check, no update download, no Ollama installer, no engine or model download; the engine starts
   from the files that are already on the PC (`--no-build`); the window's `webRequest` hook cancels any request that is
   not to this PC; the spell-check dictionary download is off.
3. **UI**: a banner on the chat page, the switch in Settings > Privacy and permissions, the tray menu shows the state, web
   search is disabled.
4. At the first start the app asks once (stay online, the default, or go fully offline; administrators can skip the question with the environment variable `STARKLLM_ASK_OFFLINE=0`). The switch is saved (`privacy.json`) and survives restarts. The desktop app starts the engine with
   `STARKLLM_OFFLINE=1`. If the two ever differ, offline wins: the settings page makes both offline.
5. Who may switch it: any signed-in account may turn it on, and the engine keeps which account did (`set_by` in
   `privacy.json`). Turning it off lets the engine reach the internet again for every account, so in a browser only
   the administrator (the first account) and the account that turned it on may do that; anyone else gets "Only the
   administrator of this StarkLLM, or the account that turned "Fully offline" on, can turn it off." When it came from
   `STARKLLM_OFFLINE=1` or the desktop app (no account), only the administrator or the desktop app turn it off. The
   switch of the desktop app (Settings in the app, tray menu) always sets both the app and the engine
   (`PUT /api/v1/privacy/offline/desktop`, and `PUT /api/v1/privacy/level/desktop` for the privacy switch, as a request
   that only the desktop app of this installation can make, like its sign-in at the engine: `desktop/engine-trust.js`,
   `backend/app/core/app_auth.py`): the person at the app owns the PC. If the engine cannot be reached, the app says so; turning it on still takes effect in the app at once,
   and turning it off is allowed in the app so that a first start that chose "offline" can still download the engine.

Limits, honestly: the guard cannot stop a client that is written in another language and does not go through
`socket` (the search library's own client is wrapped by `netguard.external()`, so it is stopped before it starts), and
it cannot control other programs (Ollama, Docker, Windows). The proof that the engine itself makes no connection is the
run without a network in [verify-privacy.md](verify-privacy.md): for the installed engine a firewall rule for its own
`python.exe`, for the source code `docker run --network none`, which the test suite also does.

## The privacy switch: Connected, Offline, Confidential

The top bar of the app shows one switch with three levels, on every page; Settings › Privacy and permissions shows the same
switch and a table of what each level blocks. It is the "Fully offline" switch with one more step, not a second
mechanism: one state, kept in the profile of the desktop app (`privacy.json`) and in the engine (`data/privacy.json`),
enforced by the network layers (`desktop/netguard.js`, `backend/app/core/netguard.py`), not only by the page.

| | Connected | Offline | Confidential |
|---|---|---|---|
| Chat, documents, search, the AI model on this PC | yes | yes | yes |
| Web search, imports from the web | yes, when turned on | no | no |
| Web tasks (StarkLLM browser window) | yes | no | no |
| Updates and downloads (models, languages, engine) | yes | no | no |
| Online AI providers, cloud models | yes, when set up | no | no |
| Letters from e-mail, live prices | yes, when turned on | no | no |
| Phone link (home network, relay, direct) | yes, when turned on | no | no |
| Tool servers (MCP), installing connections | yes | no | no |
| Tasks in a project folder (terminal) | yes | yes (no command that uses the internet) | no |
| The app's copy buttons (clipboard) | yes | yes | no |

* **Offline** is "Fully offline" as described above: every connection that would leave this PC is refused and listed
  as blocked.
* **Confidential** is Offline, and the desktop app also starts no task in a project folder and refuses its own page
  the permission to write to the clipboard (Windows can carry the clipboard to other devices). Selecting text and
  copying it yourself still works: that is your action, not the app's.
* A more private level is set at once. A less private level asks first, in the page and in the tray menu. In a
  browser (several accounts), a less private level is for the administrator or the account that left "Connected".
* The level survives a restart. When the app and the engine disagree, the more private one wins.
* StarkLLM sends no usage data (telemetry) at any level.
