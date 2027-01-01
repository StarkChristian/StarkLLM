# Settings of the engine and the desktop app (environment variables)

Most people never set any of these: the desktop app sets what its engine needs. They are for running the engine in
Docker or from the source code, for administrators and for tests. `backend/tests/test_secret_key_576.py` checks that
every `STARKLLM_*` name the code reads is on this page.

## Key and accounts

| Variable | Default | What it does |
|---|---|---|
| `SECRET_KEY` | example key of `docker-compose.yml` | Signs the sessions; the desktop app and its engine know each other by it. The desktop app gives its engine a random key of the installation. A published example key is never used outside development: the engine makes a key of its own on its first start and keeps it in `data/engine-secret.key` (see "The example key" below). |
| `STARKLLM_ENV` | (none) | `development`: a published example key is used as it is (a developer's test run). Nothing else changes. |
| `STARKLLM_DEV` | (none) | `1`: pages of the usual development servers on this PC (ports 5173, 5174, 3000, 8080 and 80) may use the engine, e.g. the app window from `npm run dev`. Without it only the engine's own page and the ports in `STARKLLM_PUBLISHED_PORTS` may (core/origins.py). |
| `STARKLLM_DATA_KEY` | (none) | The key of protection at rest (base64), for an engine without the desktop app (docs/encryption-design.md). Never written to disk. |
| `STARKLLM_NATIVE_ENGINE` | (none) | `1`: the engine runs without Docker, started by the desktop app (serve_native.py sets it). Accounts and the code runner follow the rules of the installed app. |
| `STARKLLM_PUBLISHED_PORTS` | (none) | `API,UI`: the ports of this PC that Docker publishes; part of the proof the desktop app asks for (core/app_auth.py). Set by docker-compose.yml. |
| `STARKLLM_ALLOWED_HOSTS` | (none) | More host names the engine answers to, comma-separated. Without them it answers only under the names of this PC (localhost, 127.0.0.1, ::1). |
| `STARKLLM_SCANNER_ON_THIS_PC` | (none) | `1`: a scanner on this PC (127.0.0.1) may be added, for trying the Scan window with the pretend scanner of `backend/tools/escl_mock_server.py`. Without it only scanners of the home network are used. |

### The example key

Up to 2.8.1 a run of `docker-compose.yml` without `SECRET_KEY` in `.env` used the example key written in that file,
which everyone can read. Since #576 such an engine does not use it: on the first start it makes a random key, stores it
in `data/engine-secret.key` (only the owner may read it) and uses it on every start after, also for commands in the same
container (`python -m app.create_account`). Nothing stops on the update. Everyone signs in once more and paired phones
are paired again, as after any new key; documents, chats and passwords stay as they are (nothing stored is encrypted
with this key). A `SECRET_KEY` set in `.env` is used as it is and the stored file is left alone. When the data folder
cannot be written, the engine does not start and says so.

## Folders, ports and addresses

| Variable | Default | What it does |
|---|---|---|
| `STARKLLM_DATA_DIR` | `./data` | docker-compose.yml: the folder of this PC mounted as the engine's data folder. |
| `STARKLLM_KB_DIR` | `./knowledge_base_data` | docker-compose.yml: the Knowledge Base folder of this PC. |
| `STARKLLM_KB_SYNC` | (none) | The name of the cloud service that syncs the Knowledge Base folder (OneDrive, ...); the app warns about it. Set by the desktop app. |
| `STARKLLM_API_PORT` | `8000` | Port of the engine's API (Docker). |
| `STARKLLM_UI_PORT` | `5173` | Port of the web UI (Docker). |
| `STARKLLM_PROFILE` | (none) | Desktop app, for testing: a separate test copy (also `--starkllm-profile=<folder>`). Everything the app writes (lock, engine log, data, keys, settings) goes to that folder; the Knowledge Base to `STARKLLM_KB_DIR` or `<folder>/Knowledge Base`. Give it its own `STARKLLM_UI_PORT` and `STARKLLM_API_PORT`. |
| `STARKLLM_KB_DIR` | (none) | Only with `STARKLLM_PROFILE`: the Knowledge Base folder of the test copy. |
| `STARKLLM_URL` | `http://localhost:<UI port>` | Desktop app: the address of the web UI it opens. |
| `STARKLLM_STATIC_DIR` | (none) | The built web UI (frontend/dist), served by the engine itself on the API port (without Docker). |
| `STARKLLM_PYCACHE` | (none) | Folder for Python's bytecode cache of the engine without Docker (set by the desktop app). |
| `STARKLLM_STOP_FILE` | (none) | A file the desktop app writes to end the engine without Docker between two writes to the search index. |
| `STARKLLM_TZ` | the PC's time zone | Time zone of "today" and "overdue" (set by the desktop app). |
| `STARKLLM_COMPUTER` | (none) | `Mac`: the engine's own texts say "Mac" instead of "PC" (set by the desktop app on a Mac). |
| `STARKLLM_OFF_HERE` | (none) | Features that are off on this computer, comma-separated (desktop/platform-features.js); the app names them as not there yet when asked about itself. Set by the desktop app on a Mac. |
| `STARKLLM_OLLAMA_URL` | `http://127.0.0.1:11434` | Desktop app: where Ollama answers (only addresses of this PC). |
| `STARKLLM_OLLAMA_START` | `on` | `off`: the engine never starts Ollama again when a chat answer cannot reach it (it does so only for the local Ollama it runs itself). |
| `STARKLLM_ACTION_CARDS` | (none) | `on`: action cards for official letters in the inbox (what to do, by when, legal source, draft). Off until a lawyer has reviewed the cards (backend/app/services/action_cards). |
| `STARKLLM_TESSERACT` | (found on the PC) | Path of the Tesseract program for photos and scans. |
| `STARKLLM_VOICES_DIR` | (none) | Folder with more voices for reading aloud (docs/adding-a-language.md). |
| `STARKLLM_TINYASR_LIB` | (none) | The file of TinyASR's library (tinyasr.dll, libtinyasr.dylib or libtinyasr.so) for the speech packs. Without it the engine looks in `backend/native`, then next to its Python. Without the library, dictation and Talk use the speech model. |
| `STARKLLM_RERANKER_DIR` | `data/models/...` | Folder of the small reranker model that came with the installer or the Docker image. The engine never downloads it; without it, search works without re-ranking. When you run the engine from the source, put it into `backend/data/models` once: `cd backend && python -c "from flashrank import Ranker; Ranker(model_name='ms-marco-TinyBERT-L-2-v2', cache_dir='data/models')"`. |
| `STARKLLM_MULTILINGUAL_RERANKER_DIR` | `data/models/...` | Folder of the multilingual reranker model. |

## Features

| Variable | Default | What it does |
|---|---|---|
| `STARKLLM_OFFLINE` | (none) | `1`: the "fully offline" switch is on; nothing leaves this PC (docs/privacy-network.md). |
| `STARKLLM_TRANSLATE` | `on` | `off`: no "translate the whole document side by side" (the engine answers that it is off). |
| `STARKLLM_TEMPORARY_CHAT` | `on` | `off`: no new temporary chats (a chat that is removed when it is closed); the switch on the start page is hidden. |
| `STARKLLM_PDF_FORMS` | `on` | `off`: the boxes of a PDF form, "What do I put here?" and "Fill in" are not offered in the document viewer (docs/design/pdf-forms.md). |
| `STARKLLM_CODE_RUNNER` | `off` | `on`: the chat's "Run" button for Python works in the Docker engine. The code runs in the engine's container: not a sandbox. |
| `STARKLLM_CONTEXT_MAX` | `32768` | Largest context window a model gets, in tokens. |
| `STARKLLM_CHAT_TRACE` | (none) | `1`: a local trace of every chat answer for every account (sizes, names and times, never text; data/traces). Also per account in Settings > Chat. |
| `STARKLLM_CHAT_TRACE_LINES` | `200` | How many answers one trace file holds before it rolls over (at least 10); the newest 200 to 400 answers are kept. A long test session sets it higher. |
| `STARKLLM_EVAL_BUILD` | (none) | `1`: the eval build, only for the measurement workflows (backend/app/core/eval_build.py): every model call with temperature 0 and a fixed seed, and the chat answer names its passages (ids, places and scores, never text). The desktop app always starts its engine without it. |
| `STARKLLM_CHAT_REWIND` | `1` | `0`: no "Rewind to here" and no "New chat from here" in chats. |
| `STARKLLM_RAG_PIECES` | (none) | `1`: the list of passages of each answer is logged at INFO (tests). |
| `STARKLLM_SECRET_GUARD` | `on` | `off`: the engine no longer keeps passwords, PINs, codes, card and account numbers out of memory and of "Look into earlier chats". |
| `STARKLLM_ANSWER_REPAIR` | (none) | `on`: one second try when a check after the answer finds a concrete mistake (an amount or account number no letter holds, a wrong date or weekday); without it only the note under the answer, as before (eval switch, off until measured). |
| `STARKLLM_REPAIR_SECONDS` | `45` | How long that one second try may take (at least 5); after that the first answer stays. |
| `STARKLLM_ANSWER_TEMPLATES` | (none) | `on`: questions about letters (deadline, amount, summary, what to do, scam check) get a short guide to the points of the answer (eval switch, off until measured). |
| `STARKLLM_SUMMARIES` | `on` | `off`: no layered summaries of large documents in the background. |
| `STARKLLM_SUMMARY_PACE` | `gentle` | `full`: summaries are made without the pauses for battery and heat (tests, servers). |
| `STARKLLM_SMALL_CPU` | (none) | `1`: answers about documents always get the shorter document text of a small PC without a graphics card; `0`: never. Without it the PC itself decides (no graphics card of its own and at most 12 GB of memory). |
| `STARKLLM_RERANK_BUDGET_S` | `1.5` | Most seconds a question waits for the reranker. |
| `STARKLLM_PHOTO_COACH` | `on` | `off`: no quick look at a photo of a letter before it is read (too dark, blurred, too small ...). |
| `STARKLLM_RECORDING_MODEL` | `large-v3-turbo` | Model that writes recordings down; `base` keeps the small one. |
| `STARKLLM_MAIL_IMPORT` | `on` | `off`: no mail import (docs/mail-import.md). |
| `STARKLLM_WATCH_FOLDERS` | `on` | `off`: watched folders are not looked at. |
| `STARKLLM_WATCH_INTERVAL_SECONDS` | `5` | How often watched folders are looked at. |
| `STARKLLM_WATCH_STABLE_SECONDS` | `4` | How long a new file must keep its size before it is imported. |
| `STARKLLM_SUPPORT_URL` | `https://www.starkllm.com/api/support` | Where Help > Support sends a message the user wrote. |
| `STARKLLM_API_DOCS` | (none) | `1`: the engine's API pages (/docs, /redoc) are on (developers). |
| `STARKLLM_PROMPT_VARIANT_FILE` | (none) | Answer tests only: the path of a small JSON file (`name`, `replace` pairs, `append`) applied to the finished system prompt of a test copy, to compare a variant with the built-in prompt on the same questions (services/prompt_variant.py). The desktop app never sets it; a missing or broken file changes nothing. |
| `STARKLLM_ENGINE_BUILD` | (none) | Fingerprint of the engine files, set by the desktop app and shown by /health; another one makes the app rebuild the engine. |

## Desktop app: updates, engine, phone

| Variable | Default | What it does |
|---|---|---|
| `STARKLLM_ENGINE` | installed: without Docker | `native` or `docker`: which engine the desktop app starts, over the choice of the tray menu. |
| `STARKLLM_UPDATE_CHECK` | on | `0`: no automatic check for updates (administrators, tests). |
| `STARKLLM_ASK_OFFLINE` | asks | `0`: the first start does not ask about the offline switch (administrators, tests). |
| `STARKLLM_RELEASES_URL` | the official releases | Where the engine without Docker is downloaded from (tests). |
| `STARKLLM_VOICES_URL` | the maker of the voice, then our releases | Where the voices for reading aloud are downloaded from; one address replaces both, for a mirror (docs/privacy-network.md, E7d). |
| `STARKLLM_ENGINE_PACKAGE` | (none) | A local zip of the engine instead of the download (tests). |
| `STARKLLM_ENGINE_ANSWER_MS` | 180000 / 600000 | How long the app waits for its engine to answer (Docker / without Docker). |
| `STARKLLM_PREBUILT` | `1` when installed | `0`: the Docker images are always built; `1`: pulled also from source (tests). |
| `STARKLLM_REGISTRY` | `ghcr.io/starkchristian` | Registry of the Docker images, when running from source (tests). |
| `STARKLLM_BACKEND_IMAGE`, `STARKLLM_FRONTEND_IMAGE` | built locally | The Docker images docker-compose.yml starts (set by the desktop app). |
| `STARKLLM_RELAY_URL` | `wss://relay.starkllm.com` | The introduction server for phones away from home (docs/phone-away.md). |
| `STARKLLM_STUN` | the relay's own (when it names one), then Cloudflare's | STUN servers for the direct phone link, `host:port,host:port`; replaces the list (docs/phone-away.md). |
| `STARKLLM_PHONE_RELAY_ONLY` | (none) | `1`: phones connect only through the relay (tests). |
| `STARKLLM_PHONE_SILENT_MS` | 360000 | After this long without the engine the phone link says so. |
| `STARKLLM_NO_SHIELD` | (none) | Web tasks without the see-through shield over the window (docs/web-tasks.md). |
| `STARKLLM_WEBTASK_TEST_HOSTS` | (none) | Hosts a web task may open from a source run (tests). |
| `STARKLLM_FAST_STEPS` | (none): visible steps | Any value: a web task works without the visible steps (the AI pointer jumps instead of gliding, text appears at once instead of being typed). Only for test runners and headless runs; not a setting for users. |

## Installer scripts (scripts/install)

| Variable | What it does |
|---|---|
| `STARKLLM_VERSION` | The version to install (docs/install-terminal.md). |
| `STARKLLM_NORUN` | `1`: install, do not start. |
| `STARKLLM_QUIET` | `1`: no questions. |
| `STARKLLM_INSTALL_ASSUME_MACOS` | `1`: install.sh acts as on macOS (tests). |

## Building and signing the desktop app (desktop/build)

Only for whoever builds a release (docs/signing-on-owner-pc.md, docs/code-signing.md). No value of these belongs in a file
of the repository.

| Variable | What it does |
|---|---|
| `STARKLLM_SIGN` | How the build signs: `certum` (the certificate in the Windows store), `test` (a test certificate), `azure`, or not at all. |
| `STARKLLM_CERT_SHA1`, `STARKLLM_CERT_SUBJECT` | Which certificate of the Windows store: its thumbprint (preferred) or its name. |
| `STARKLLM_CERT_STORE_MACHINE` | `1`: the certificate is in the machine's store, not the user's. |
| `STARKLLM_TIMESTAMP_URL` | The RFC 3161 time-stamp server (default time.certum.pl). |
| `STARKLLM_SIGN_PFX`, `STARKLLM_SIGN_PFX_PASSWORD` | The test certificate file and its password (CI, build/make-test-cert.js). |
| `STARKLLM_AZURE_DLIB`, `STARKLLM_AZURE_METADATA` | Azure Artifact Signing: its library and its metadata file. |
| `STARKLLM_SIGN_THIRD_PARTY` | `1`: files of other makers are signed too (off by default). |
| `STARKLLM_SIGN_CACHE` | `off`: signed copies of unchanged files are not reused by the next build. |
| `STARKLLM_SIGN_COUNT_FILE` | Where release-sign.js counts the signatures made (set by it). |
| `STARKLLM_SIGN_BACKEND` | Which signing backend the signing steps use (build/signature.js; tests). |
| `STARKLLM_TEST_CA` | The test certificate that a dry run trusts (tests). |
| `STARKLLM_PACK_CMD` | Replaces the electron-builder command in release-sign.js (the Linux dry run). |

## Passed between the app's own processes (not settings)

`STARKLLM_APP`, `STARKLLM_SETUP_PID`, `STARKLLM_UPDATE_TITLE`, `STARKLLM_UPDATE_TEXT`, `STARKLLM_RTL` (the window shown
while an update installs), `STARKLLM_SIGNED_FILE` (the signature check of the Ollama installer), `STARKLLM_PIN_FILE` (the file whose signing
key the update check compares), `STARKLLM_HELLO_MSG` (the text of the Windows Hello question) and `STARKLLM_PORT`
(which program listens on the engine's port) are set by the desktop app for a script it runs. `STARKLLM_AUTH` is a
placeholder in the setup text for other apps (Settings > Other apps). `STARKLLM_BUSY`, `STARKLLM_ENGINE_MISSING` and
`STARKLLM_USER` are error codes inside the desktop app.

## Other variables of the engine

`OLLAMA_BASE_URL`, `DEFAULT_TEXT_MODEL`, `DEFAULT_VISION_MODEL`, `DEFAULT_EMBEDDING_MODEL`, `OCR_LANGUAGES`,
`OLLAMA_THINK`, `MODEL_LOADING_NOTICE_SECONDS`, `FIRST_TOKEN_TIMEOUT_SECONDS`, `KB_AUTO_SYNC_INTERVAL_SECONDS` and
`KB_SYNC_DEBOUNCE_SECONDS` are read in `backend/app/core/config.py`, where each is explained.
