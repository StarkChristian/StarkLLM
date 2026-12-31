# StarkLLM for macOS: port plan

Status (30 Nov 2026): **P0 and P1 are built and ran on a GitHub runner; nothing has run on a real Mac; P2 waits for the
owner's Apple Developer account.** What is proven, with the runs, is in [macos-test-plan.md](macos-test-plan.md). The
inventory in section 1 describes `origin/main` at 8d16e04 (version 2.7.0), before the port; its line numbers were checked
against ec34ab5 (one had moved: `KnowledgeBase.jsx`, now from line 229).

### What was built (PRs 256, 259, 260, 261, 263)

- Engine package for Apple Silicon: `packaging/macos/` and `engine-package-mac.yml`. python-build-standalone 3.11.18 and
  the wheels for macOS 15 or older (until 1 Dec 2026: 14). All packages have one; on a newer build machine pip could take
  a wheel that needs more, so the build names the target itself.
- Tesseract 5.5.5, Leptonica and libpng are one static program from pinned sources instead of relocated dylibs. It reads
  PNG only: the engine hands it nothing else.
- Python runs with `-s -P` and without the user's `PYTHON*` variables, not with `-I`: the helper process of
  multiprocessing takes `-I` over, ignores the cache folder and wrote bytecode into the app.
- Desktop: engine without Docker (no fallback), Ollama found and started, hardware with one memory pool, menu bar, Dock,
  `open-file`, secrets sealed with `safeStorage` (key in the Keychain), Windows-only entries hidden, no updates until
  there is a signed release (the app says so), Intel Macs are told that Apple silicon is needed.
- `desktop-mac.yml`: test app, signed ad-hoc inside-out with the hardened runtime (`desktop/build/mac/adhoc-sign.js`;
  electron-builder signs nothing in pull requests), first start with a scanned letter and one question. A CI artifact
  for tests, never for users.

### Corrections to this plan found while building

- Electron's `activate` handler existed already. The open-files limit: Electron raises it itself (1048575 in the app);
  the engine raises it on its own as well (256 to 10240 in the package test).
- The reranker's zip brings `__MACOSX/._*` files. ditto drops such names on unpacking, which broke the app's signature;
  the build refuses them now.
- The hardened runtime refuses libraries without our Team ID. An ad-hoc signature has none, so the test app has
  `disable-library-validation`; a release must not. How library validation behaves with a Developer ID, also for native
  Node add-ons of connections, is open until P2. The entitlements of a release so far: `allow-jit` and `audio-input` for
  the app and its helpers, `allow-jit` for node, none for python, tesseract and uv; they were enough in the test.
- CTranslate2 now has an experimental Metal (MPS) backend and recommends it on Apple Silicon (seen in the engine log);
  section 2.5 says it has none. Not tried.
- Ollama's command line program for macOS is signed by Team ID 3MU9H2V9Y9 (seen in the test).
- The minimum is macOS 15 (the owner's decision of 1 Dec 2026): GitHub has no macOS 14 image any more, so 14 could not be
  tested.
- The shares of the memory (2/3, above 36 GB 3/4) and the model tiers for Macs are not measured on any Mac.
- On macOS terminal, web tasks and connections that start a program are to be off until they are proven there (PR 266).

### What needs the owner

1. Tests on the owner's Mac: Metal speed, microphone, Keychain prompts, menu bar, sleep and wake, calibration of the
   model tiers.
2. The Apple Developer account and the decisions in section 6 (P2 depends on them), minimum macOS: decided, 15 (1 Dec 2026).
3. A native speaker's look at the new texts (AI drafts in nine languages).

Owner decision (29 Nov 2026): a **full** macOS version of StarkLLM that runs entirely on the Mac with local models,
in addition to Windows. Same app, same engine, same data rules (local only, offline switch, encryption at rest).

Short version:

- The app is already mostly portable: Electron, React and the Python backend run on macOS. What is Windows-only is
  the **packaging** (NSIS, Authenticode/Certum/SignPath, the engine zip with the Windows embeddable Python and
  Tesseract), a set of **OS integrations** (PowerShell, reg.exe, taskkill, nvidia-smi, PasswordVault, Ollama's
  Windows installer and paths) and **CI** (every desktop job runs on `windows-latest`).
- On non-Windows systems the app today silently falls back to the **Docker engine**
  (`desktop/native-engine.js:31-35`). The Mac port is mainly "make the native engine work on darwin-arm64".
- The hard blocker for distribution is **Apple signing + notarization**: it needs the owner's own paid Apple
  Developer Program membership (99 USD/year). The Certum certificate cannot be used on macOS. Until then only a
  local build on the owner's own Mac is possible (P1). We do not tell users to bypass Gatekeeper, ever.

---

## 1. Inventory of Windows-only dependencies and assumptions

File references are `path:line` on `origin/main`. "Mac action" says what the port needs.

### 1.1 Packaging / installer

| Where | What is Windows-only | Mac action |
|---|---|---|
| `desktop/package.json` `scripts.dist` | `electron-builder --win --x64` | add `dist:mac` (`--mac --arm64`) |
| `desktop/package.json` `build.win`, `build.nsis` | NSIS installer, `icon.ico`, installer languages, bitmaps, `signtoolOptions`, `signExts` | add `build.mac` + `build.dmg` (section 3); `.icns` icon (only `assets/icon.ico` exists) |
| `desktop/package.json` `extraResources` | ships `../docker-compose.yml`, backend/frontend Dockerfiles (Docker engine) and `build/engine-native`, `build/runtime` | same layout; engine-native becomes the mac package |
| `desktop/build/installer.nsh` | NSIS macro, `taskkill.exe` before update, `%APPDATA%` | not needed (Squirrel.Mac replaces the bundle) |
| `desktop/build/copy-nsis-plugins.js`, `installerHeader.bmp`, `installerSidebar.bmp`, `uninstallerSidebar.bmp` | NSIS plugin DLLs / bitmaps | not needed; optional dmg background image |
| `desktop/build/fake-pack.js:11,17` | test stand-in for `*-Setup.exe` / uninstaller | mac stand-in if tests need it |
| `desktop/build/refresh-update-info.js` | rewrites `latest.yml` for the Windows installer | extend for `latest-mac.yml` (zip + sha512) |
| `packaging/winget/**`, `.github/workflows/winget.yml` | winget manifest | Homebrew cask (P3) |
| Repo root: `start.exe`, `start.bat`, `start.cmd`, `unblock.bat`, `unblock.ps1`, `package-release.ps1`, `launcher_src/main.go`, `WINDOWS_VERIFY*.md` | legacy Windows launcher for the Docker setup | not ported |
| `desktop/native-engine.js:20-22` | package name `StarkLLM-engine-v<ver>-win-x64.zip` | `...-mac-arm64.tar.gz` (per platform/arch) |
| `desktop/native-engine.js:60-62,120` | engine is "there" when `runtime/python.exe` exists | `runtime/bin/python3` on darwin |
| `desktop/native-engine.js:95-101` | unpacks with `tar.exe` | `/usr/bin/tar` (bsdtar) on macOS |

### 1.2 Signing

| Where | What | Mac action |
|---|---|---|
| `desktop/build/sign.js` (all) | Authenticode via `signtool`, Certum/SignPath, signs every PE file; reasons: Smart App Control | replaced by electron-builder's `codesign` with Developer ID + hardened runtime + notarization |
| `desktop/build/signature.js:21,27-42,63` | `signtool` / `osslsigncode`, Windows PowerShell for `Get-AuthenticodeSignature` | mac checker uses `codesign --verify --deep --strict`, `spctl --assess`, `xcrun stapler validate` |
| `desktop/build/release-sign.js:39,63,80,122,150-159` | Certum SimplySign on Windows only, `StarkLLM.exe`, `*-Setup.exe`, silent install check in `%LOCALAPPDATA%\Programs` | not used on mac |
| `desktop/build/check-signed.js`, `check-publisher.js`, `unsigned-allowlist.json`, `make-test-cert.js:28-35` | "every .exe/.dll/.node signed", publisher name check | new `check-signed-mac.js`: every Mach-O in the `.app` signed by our Team ID, hardened runtime flag set, secure timestamp, ticket stapled |
| `docs/code-signing.md`, `docs/signing-on-owner-pc.md`, `docs/signing/*.xml` | Windows signing docs and App Control policies | add a mac section after P2 |
| `.github/workflows/signing-dry-run.yml`, `desktop-release.yml` (SignPath steps 130-239) | Windows signing pipeline | new mac release job (section 4) |

Certum note: the Certum Open Source code signing certificate is an Authenticode certificate. macOS Gatekeeper only
trusts Apple-issued "Developer ID Application" certificates, so Certum cannot sign the Mac app.

### 1.3 Runtimes

| Area | Where | What is Windows-only | Mac action |
|---|---|---|---|
| Python engine bundling | `.github/workflows/native-engine-package.yml:22,54-58,64-67` | python.org **embeddable** Python 3.11.9 amd64 (`python-3.11.9-embed-amd64.zip`), `python311._pth` isolation, `pip install --target runtime\Lib\site-packages` | there is no embeddable Python for macOS: use **python-build-standalone** (`cpython-3.11.x+<date>-aarch64-apple-darwin-install_only.tar.gz`, the build uv itself uses; relocatable), pinned by SHA-256; install packages into its `lib/python3.11/site-packages`; isolation via `-I` / env instead of `._pth` |
| Engine start | `desktop/native-engine.js:254-258` | `runtime\python.exe backend\serve_native.py` | `runtime/bin/python3 -I ...` |
| Engine stop | `desktop/native-engine.js:269-281` | `taskkill /t /f` | already falls back to `child.kill()`; better: spawn `detached` and kill the process group (`process.kill(-pid)`) like `webtask.js:909` |
| App Control detection | `desktop/native-engine.js:283-300` (`blockedFile`, regex for "Application Control policy") | Windows message text | mac equivalent: dyld "code signature invalid" / "library load disallowed by system policy" in the engine log |
| Engine paths | `desktop/engine.js:28-33,344,615,635`; `backend/serve_native.py:1-10,19-48` | `%LOCALAPPDATA%\StarkLLM\engine` (packages, pycache), `%APPDATA%\StarkLLM` | `app.getPath('userData')` = `~/Library/Application Support/StarkLLM`; caches/pycache in `~/Library/Caches/StarkLLM/engine`; logs `~/Library/Logs/StarkLLM`. **Never write into the `.app`** (it breaks the signature): pycache must go to the cache folder (already done through `STARKLLM_PYCACHE`, `serve_native.py:39-48`) or the `.pyc` files are compiled before signing |
| Open files limit | `backend/app/core/chroma_store.py:41-60` | raises the CRT stdio limit on Windows only | macOS GUI apps start with a soft `RLIMIT_NOFILE` of 256; Chroma's HNSW index pool needs more. Raise `RLIMIT_NOFILE` at engine start on darwin (`resource.setrlimit`) |
| uv / Node for connections | `desktop/build/fetch-runtimes.js:4,18-39,109` | `uv-x86_64-pc-windows-msvc.zip`, `node-v24.22.3-win-x64.zip`, keep lists with `.exe` | add `uv-aarch64-apple-darwin.tar.gz` and `node-v24.22.3-darwin-arm64.tar.gz` with their SHA-256; `runtimes.js:16-25` already has non-Windows paths (`node/bin/node`, `lib/node_modules/npm`). Both binaries must be **re-signed with our Developer ID + hardened runtime** for notarization |
| Tesseract OCR | `native-engine-package.yml:24-27,137-189` (UB Mannheim Windows build, objdump-selected DLLs); `serve_native.py:19-28` (`tesseract\tesseract.exe`) | Windows binary | see 2.4: build Tesseract + Leptonica for arm64 in CI with relocatable dylibs (`@loader_path`), bundle `tessdata` (deu, eng, osd; others downloaded by `ocr_languages.py` as today) |
| whisper / ffmpeg | `backend/app/services/recordings.py:38-52`, `voice_service.py:72-86` | none: `faster-whisper` (CTranslate2) + PyAV wheels exist for macOS arm64 and PyAV brings its own FFmpeg libraries | works on CPU (int8). CTranslate2 has no Metal backend; Metal needs a different engine (2.5) |
| Read-aloud | `piper-tts==1.9.1` (`backend/requirements.txt`) | none known | verify the macOS arm64 wheel of piper-tts and its onnxruntime in the package build |
| Other wheels | `chromadb`, `pypdfium2`, `cryptography`, `argon2-cffi`, `flashrank`, `pandas` | none | all publish macOS arm64 wheels; the package build must fail on any sdist build (`--only-binary=:all:`) |
| NPU wheels | not on main; PR #195 / branch `feat30/npu` (Windows ML, `windowsml` wheel, `docs/npu.md`) | Windows ML / Qualcomm/Intel/AMD NPUs | not ported. Apple's Neural Engine is reachable only through Core ML; out of scope for P0-P4 (see open questions). The model picker must not offer the NPU panel on mac |

### 1.4 OS APIs

| Area | Where | What | Mac action |
|---|---|---|---|
| Credential storage (DPAPI) | `desktop/data-key.js:6-8,31-44`, `mail-secrets.js:2`, `browser-core.js:6`, `phonelink.js:167`, `webtask.js:67-69`, `connections.js:281-285`, `main.js:386-387,415,512,634-636` | Electron `safeStorage` = DPAPI on Windows | `safeStorage` uses the **macOS Keychain** ("StarkLLM Safe Storage" item); code works unchanged. Note: Keychain access is tied to the code signature; an unsigned or ad-hoc build that changes on each build makes macOS ask for Keychain access again (P1 only) |
| Connection secrets | `desktop/secret-store.js:1-4,12-33,35-58,96-97` | Windows PasswordVault through Windows PowerShell | on darwin the existing safeStorage-sealed file path is used (`secret-store.js:79-100`). Option: a native Keychain item per secret through `/usr/bin/security` (secret must not appear on the command line: `security add-generic-password -w` reads it from a prompt, so use the sealed file) |
| User-facing wording | `frontend/src/components/AutomaticBackupSettings.jsx:28,135`, `MailImportSettings.jsx:11,32,216`, `ProtectionSettings.jsx:32-33,102`, `ConnectionsPanel.jsx:12`, `MeetingRecorder.jsx:8,76,242`, `PhoneSettings.jsx:181`, `KnowledgeBase.jsx:237-309`, locales | "Windows key store", "Windows settings (Privacy > Microphone)", "Windows path" | platform-aware strings ("the key store of this computer" / "Keychain") in all 10 languages: translation round per owner rule (test → translate → launch) |
| Tray | `desktop/main.js:757-778,846-905`, `assets/tray.png`, `tray@2x.png` | coloured 16/32 px tray icon, `double-click` handler | macOS menu bar needs a **template image** (`trayTemplate.png` / `@2x`, black + alpha); `double-click` is unusual on mac (menu opens on click). The tray items "Engine: Docker" (`main.js:875-881`) and "integrated graphics" (`main.js:884`) are already Windows-only |
| Application menu | `desktop/main.js` (no `Menu.setApplicationMenu`) | on Windows not needed | on macOS **Cmd+C/V/X/A/Z/Q only work with an application menu** with the `editMenu`/`appMenu` roles. Must add a mac menu (About, Settings, Hide, Quit; Edit; Window) |
| Window lifecycle | `desktop/main.js:916` | already: `window-all-closed` keeps the app on darwin | add `app.on('activate')` to reopen the window from the Dock |
| File association `.mcpb` | `package.json` `fileAssociations`; `main.js:50-57` reads the file from `argv` | Windows passes the file in argv | macOS sends `app.on('open-file')` (also before `ready`): add a handler |
| Notifications | `main.js:581` (`new Notification`) | works on mac; needs the signed app for reliable delivery and a bundle id | none beyond signing; first notification triggers the macOS permission prompt |
| File dialogs | `main.js:124,603` (`showOpenDialog`, `openDirectory`) | none | works; Documents/Desktop/Downloads access triggers TCC prompts (Info.plist usage strings, section 3) |
| Paths / case sensitivity | `webtask.js:876-890` (`unsuitableFolder` with `WINDIR`, `ProgramFiles`, lowercased compare), `terminal-core.js:93-141` (win32 vs posix paths), `knowledge_base.py:218-256` (Windows drive paths for Docker) | Windows env vars, case-insensitive compare | APFS is case-insensitive by default but can be case-sensitive: keep `realpath` comparisons, do not lowercase on darwin; add `/System`, `/Library`, `/Applications`, `~/Library` (partly there) |
| Process spawning | `engine.js:83,180,372-373`, `mcp-client.js:58-67,127-129` (`shell: true` for non-.exe, `taskkill /T`), `connections.js:45`, `diagnostics.js:32` | `windowsHide`, `taskkill`, `cmd` quoting | `windowsHide` is ignored on mac; replace `taskkill` with process-group kill; `mcp-client.js` already spawns directly off Windows |
| Terminal mode (PowerShell → zsh) | `webtask.js:913-925` (PowerShell on Windows, **bash** elsewhere), `terminal-core.js:72-81` (rules), `:408` (`shell` label), `tools/terminal-try.js:52-54` | PowerShell | macOS default shell is **zsh**; `/bin/bash` on macOS is 3.2 (2007). Use `/bin/zsh -f -c` (no user rc files, as `-NoProfile` on Windows), set the label to "zsh", extend the danger rules for mac commands (`osascript`, `launchctl load/bootstrap`, `defaults write`, `csrutil`, `spctl`, `xattr -d com.apple.quarantine`, `sudo`, `diskutil erase*`, `tccutil`) and test the classifier with zsh syntax (`=cmd` expansion, globbing qualifiers) |
| Ollama install | `desktop/ollama-install.js:12,49-94` | downloads `OllamaSetup.exe`, checks Authenticode with PowerShell, `/VERYSILENT` | mac: `Ollama.dmg` (or the zip) from ollama.com; verify with `codesign --verify --deep --strict` **and** pin Ollama's Team ID, `spctl --assess`; copy `Ollama.app` to `/Applications` (or `~/Applications` without admin). Files Node downloads get no quarantine flag, so Gatekeeper would not check them: our own verification is mandatory. Alternative: ask the user to install Ollama from ollama.com (open question) |
| Ollama detection / start | `engine.js:22,33,342-344,370-376,513-525`, `diagnostics.js:60-61` | `%LOCALAPPDATA%\Programs\Ollama\ollama app.exe`, `%LOCALAPPDATA%\Ollama\server.log`, `taskkill` | mac: `/Applications/Ollama.app` or `~/Applications/Ollama.app`, CLI `/usr/local/bin/ollama`, Homebrew `/opt/homebrew/bin/ollama`; start with `open -a Ollama` (or `ollama serve` for a Homebrew install); log `~/.ollama/logs/server.log`; models `~/.ollama/models` (already the default in `hardware.js:87-89`). `diagnostics.js:61` treats every non-Windows system as "installed": fix |
| Integrated GPU | `desktop/igpu.js` (all; `HKCU\Environment` via `reg.exe`, `OLLAMA_IGPU_ENABLE`) | Windows registry | not needed: Ollama uses Metal on Apple Silicon automatically. Skip on darwin |
| Hardware detection | `desktop/hardware.js:7-19,32,46,107-131`, `forModelChoice` `:134-138` | `nvidia-smi`, `reg query` of the display class | darwin branch: `sysctl -n hw.memsize`, `machdep.cpu.brand_string` ("Apple M3 Pro"), `hw.perflevel0.physicalcpu`, `sysctl.proc_translated` (Rosetta check), GPU = one `kind: 'unified'` entry (section 2.3) |
| Model fit | `backend/app/services/model_fit.py:34-118`, `desktop/model-tiers.js:23-36`, `backend/app/core/model_tiers.json` | assumes separate VRAM (gpu) or CPU-only RAM | unified memory branch (section 2.3) |
| Meeting recording with system sound | `main.js:162-190` (`desktopCapturer`, `audio: 'loopback'`), `preload.js:74` (`systemAudio: win32`), `window-security.js:40-41` | loopback audio is Windows-only in Electron's classic path | on macOS system audio needs ScreenCaptureKit / Core Audio taps (macOS 14.2+) and the "Screen & System Audio Recording" permission. Electron support is newer and behind feature flags: verify on Electron 45 before promising it; P1-P3 ship microphone-only recording on mac |
| Engine mode default | `native-engine.js:27-35` | `platform !== 'win32'` → Docker | `darwin` → native (Docker stays an advanced choice, like Windows) |
| Updates text | `desktop/updates.js:33-34,76-106,275` | Smart App Control hold-back logic and texts | mac: no such hold-back; Squirrel.Mac checks the update's signature. Keep the logic Windows-only |
| Code runner | `backend/app/api/system.py:229-238,290` | POSIX `RLIMIT_AS` | on macOS `RLIMIT_AS` is not enforced (the `try/except` hides it). The runner is off without Docker anyway (`system.py:241`); keep it off on mac |
| `CREATE_NO_WINDOW` | `model_fit.py:216`, `summaries.py:133` | via `getattr(..., 0)` | already portable |

### 1.5 Security features (App Control / Smart App Control)

| Where | What | Mac equivalent |
|---|---|---|
| `.github/workflows/windows-trust.yml` | App Control policy in audit mode, reads CodeIntegrity event 3076 | Gatekeeper + notarization: `spctl --assess --type execute -vv StarkLLM.app`, `spctl -a -t open --context context:primary-signature -vv StarkLLM.dmg`, `xcrun stapler validate`; a test that downloads the dmg (so it gets the quarantine flag) and opens it on a clean runner |
| `desktop/native-engine.js:283-300`, `engine.js:656` | "Windows blocked a program file of the StarkLLM engine" | dyld / library validation errors (a `.so` not signed by our Team ID fails to load under hardened runtime) |
| `desktop/updates.js` | Smart App Control delays for new unsigned installers | not applicable |
| `desktop/build/sign.js:1-24` | sign every PE file, re-sign Tesseract (expired signature) | on mac **every Mach-O** (`python3`, `*.so`, `*.dylib`, `tesseract`, `uv`, `node`, PyAV's FFmpeg dylibs, onnxruntime) must be signed with our Developer ID, hardened runtime and timestamp, or notarization fails |

### 1.6 Connections catalog (`desktop/connections/catalog.json`)

| Entry | Line | Status on mac |
|---|---|---|
| `windows` (CursorTouch Windows-MCP) | 532-577 | **Windows-only**: hide on mac. A mac "computer use" connection would be a separate decision (open question) |
| `excel` (`mcp-office[com]`, `excelmcp`) | 448-469 | **Windows-only** (COM automation of Microsoft Office) |
| `word` (`mcp-office[com]`, `wordmcp`) | 491-512 | **Windows-only** (COM) |
| `davinci-resolve` | 324-345 | cross-platform in principle; its Python/scripting paths differ on mac: test |
| `blender`, `gimp` (setup installs an add-on/plugin) | 198-219, 365-386 | cross-platform; add-on folders differ (`~/Library/Application Support/Blender/...`, `~/Library/Application Support/GIMP/...`): test the setup step |
| `files`, `obsidian`, `zotero`, `home-assistant`, `comfyui`, `git`, `obs` | 17-, 61-, 107-, 151-, 240-, 282-, 405- | expected to work (npm/uv/builtin runtimes); test each once |

The catalog needs a `platforms` field (e.g. `["win32"]`) that `connections-core.js` uses to hide entries. The
`'powershell'` word in the risky-tool list (`connections-core.js:251`) should get `zsh`, `osascript` added.

### 1.7 CI workflows

All desktop and engine-package workflows run on `windows-latest` with PowerShell steps:
`native-engine.yml` ("Engine without Docker (Windows)"), `native-engine-package.yml`, `native-desktop-e2e.yml`
("StarkLLM without Docker (Windows, end to end)"), `desktop-release.yml`, `desktop-windows.yml`, `windows-trust.yml`,
`signing-dry-run.yml` (windows job), `clean-pc-first-answer.yml`, `ollama-install.yml`, `winget.yml`.
Linux-only and portable: `checks.yml`, `backend-tests.yml`, `engine-images.yml`, `sbom.yml`, `android.yml`.
None builds or tests anything on macOS today.

---

## 2. The macOS target

### 2.1 Platforms

- **Apple Silicon (arm64) first.** All Macs sold since 2020; Metal acceleration in Ollama; unified memory makes
  7B-14B models practical on 16-32 GB Macs.
- **Intel x64: optional, later or never.** Ollama runs CPU-only on Intel Macs, so the experience is poor; it doubles
  the engine package, signing and test work. Recommendation: no Intel build unless users ask.
- No universal binary: the Python engine cannot be merged with `lipo` cleanly; separate arm64 artefacts.

### 2.2 Minimum macOS version

- Electron 45 supports macOS 12 Monterey and newer.
- Ollama's current macOS app requires **macOS 14 Sonoma** or newer (check the exact requirement on ollama.com at
  implementation time).
- System audio capture for meetings needs macOS 14.2+.
- **Minimum: macOS 15 (Sequoia)**, `LSMinimumSystemVersion = 15.0` (decided on 1 Dec 2026; the proposal was 14). Test on
  15 and 26.

### 2.3 Ollama on Mac (Metal) and the model picker for unified memory

Detection order (darwin): `STARKLLM_OLLAMA_URL` reachable → `/Applications/Ollama.app` → `~/Applications/Ollama.app`
→ `ollama` on `PATH`, `/usr/local/bin/ollama`, `/opt/homebrew/bin/ollama`. Start with `open -a Ollama` (the menu bar
app starts the server) or `ollama serve` for a CLI-only install. Logs: `~/.ollama/logs/server.log`.

Unified memory: there is no separate VRAM. Metal limits a single process's GPU working set
(`recommendedMaxWorkingSetSize`), about **2/3 of RAM on Macs up to 36 GB and about 3/4 above**. Ollama schedules
layers within that limit; what does not fit runs on the CPU from the same memory.

Changes:

- `hardware.js` (darwin): one GPU entry `{ name: 'Apple M3 Pro', vendor: 'Apple', kind: 'unified', vram_total:
  round(ram * (ram <= 36 GiB ? 0.66 : 0.75)), vram_free: null }`. On an Intel Mac or under Rosetta
  (`sysctl.proc_translated = 1`): no GPU entry, plus a warning that the arm64 app should be used.
- `model_fit.py` / `model-tiers.js` / `model_tiers.json`: a `unified` branch. A model fits "good" when
  `need <= unified_budget` **and** `need <= ram - reserve` (the same memory feeds macOS, the app, the engine, Chroma
  and whisper). Reserve on mac: max(4 GiB, 25 % of RAM) as today, but count the GPU budget and RAM budget as **one**
  pool, never add them (the Windows rule `vram * 0.9 + ram_budget` at `model_fit.py:93` would double count).
- Tiers: add `kind: "unified"` tiers keyed by RAM (e.g. 8 GB → 3-4B, 16 GB → 7-8B, 24-32 GB → 12-14B, 48 GB+ → 27-32B),
  to be calibrated on the owner's Mac with the existing eval (`eval/`).
- Context length: unified memory is shared with the KV cache; keep the existing context budget logic, measure.

### 2.4 OCR

| Option | Pros | Cons |
|---|---|---|
| **Tesseract, bundled** (recommended for P1-P3) | same results as Windows/Docker; same language packs and code (`ocr_service.py`, `ocr_languages.py`); supports Persian, Arabic, Turkish, Chinese, Japanese (all 10 app languages) | no official relocatable mac binary; Homebrew bottles link to `/opt/homebrew`. Build Tesseract + Leptonica (+ libpng/jpeg/tiff/webp, no training tools) in CI, rewrite install names to `@loader_path` (`install_name_tool` / `dylibbundler`), sign every dylib |
| Apple Vision (`VNRecognizeTextRequest`) via a small signed Swift helper | no extra binaries; fast on the Neural Engine; good handwriting | different results than on Windows (tests and quote checks would differ); the supported language list depends on the macOS version and does **not** cover all app languages (Persian at least is missing; check `supportedRecognitionLanguages()` on macOS 14/15); needs a Swift build step |

Recommendation: Tesseract bundled first; Vision as an optional engine later for languages it supports (open question).

### 2.5 whisper

- Today `faster-whisper` (CTranslate2, CPU int8). CTranslate2 has **no Metal backend**; on Apple Silicon it runs on
  the CPU (Accelerate), which is fast enough for the `base` model and acceptable for recordings.
- Metal options for later (P4): `whisper.cpp` (Metal, Core ML encoder) through a bundled signed binary or
  `pywhispercpp`; or `mlx-whisper` (Apple MLX). Each changes the model files (ggml/MLX instead of CTranslate2), so it
  is a separate decision with its own download/offline handling in netguard.
- PyAV wheels carry their own FFmpeg libraries: no system ffmpeg is needed.

### 2.6 Keychain

Electron `safeStorage` on macOS stores its key in the login Keychain ("StarkLLM Safe Storage"). `data-key.js`,
`mail-secrets.js`, phone link, web task logins and backups work unchanged. With a stable Developer ID signature the
Keychain item is bound to the app and macOS does not ask again after updates. With ad-hoc builds (P1) the user may be
asked to allow Keychain access after each rebuild: expected during testing, not for users.

On a Mac the app uses only the calls of `safeStorage` that return a promise (`isAsyncEncryptionAvailable`,
`encryptStringAsync`, `decryptStringAsync`, through `desktop/keychain-gate.js`). They read the Keychain on a worker
thread, once per run, so a question of macOS never holds the main thread (the window and Quit keep working while it
waits). The plain calls (`encryptString`, `decryptString`, `isEncryptionAvailable`) read it on the main thread and are
not used there. Both write the same sealed format, so what earlier versions sealed still opens
(`desktop/test/keychain-mac-format.test.js`).

---

## 3. Packaging

### 3.1 electron-builder mac target

Sketch for `desktop/package.json` (`build`):

```json
"mac": {
  "target": [{ "target": "dmg", "arch": ["arm64"] }, { "target": "zip", "arch": ["arm64"] }],
  "category": "public.app-category.productivity",
  "icon": "assets/icon.icns",
  "minimumSystemVersion": "15.0",
  "hardenedRuntime": true,
  "gatekeeperAssess": false,
  "entitlements": "build/entitlements.mac.plist",
  "entitlementsInherit": "build/entitlements.mac.inherit.plist",
  "notarize": true,
  "extendInfo": {
    "NSMicrophoneUsageDescription": "StarkLLM uses the microphone for voice input and meeting recordings. The sound stays on this Mac.",
    "NSLocalNetworkUsageDescription": "StarkLLM can talk to your phone and to devices on your home network when you turn this on.",
    "NSDocumentsFolderUsageDescription": "StarkLLM reads the documents you add or the folders you choose.",
    "NSDesktopFolderUsageDescription": "StarkLLM reads the documents you add or the folders you choose.",
    "NSDownloadsFolderUsageDescription": "StarkLLM reads the documents you add or the folders you choose."
  }
},
"dmg": { "artifactName": "StarkLLM-v${version}-mac-${arch}.${ext}" }
```

- **dmg** for first installs, **zip** for auto-update (Squirrel.Mac only updates from zip); electron-builder writes
  `latest-mac.yml` next to them. Both and the `.blockmap` go to the GitHub release.
- The usage strings must be translated (InfoPlist.strings per language).

### 3.2 Hardened runtime and entitlements

StarkLLM is distributed outside the Mac App Store, so it is **not sandboxed**. Consequences:

- Network client/server entitlements (`com.apple.security.network.client/server`) are **sandbox-only** and not
  needed: the local engine on 127.0.0.1, Ollama on 11434 and downloads work under the hardened runtime without them.
  macOS 15+ shows a **Local Network** prompt the first time the app talks to other devices on the LAN (phone link,
  Home Assistant); loopback is not affected.
- File access: no entitlement; macOS asks (TCC) for Documents/Desktop/Downloads/removable volumes on first access.
- Hardened runtime entitlements needed:
  - `com.apple.security.device.audio-input` (microphone: voice input, meetings) + `NSMicrophoneUsageDescription`.
  - `com.apple.security.cs.allow-jit` (Electron/V8).
  - For the Python engine, only if tests show it is needed: `com.apple.security.cs.allow-unsigned-executable-memory`
    (ctypes/cffi callbacks) and `com.apple.security.cs.disable-library-validation` only if a library signed by a
    third party must load (avoid: we sign everything ourselves).
- **Camera: not needed** (StarkLLM never uses the camera; `window-security.js:30`). Do not request it.
- Screen recording (system audio for meetings): no entitlement, but a TCC prompt; only when that feature ships.
- Every executable that is spawned (`python3`, `tesseract`, `uv`, `node`) is signed separately with its own (minimal)
  entitlements file.

### 3.3 Code signing and notarization

- Certificate: **Developer ID Application: Christian Stark (TEAMID)**, issued by Apple to a member of the Apple
  Developer Program. (A "Developer ID Installer" certificate is only for `.pkg`; not needed for dmg/zip.)
- Signing: electron-builder signs the app bundle inside-out; the Python engine, Tesseract, uv and Node binaries
  under `Contents/Resources` must be signed **before** (or by) electron-builder with `--options runtime --timestamp`.
- Notarization: electron-builder (`@electron/notarize`, `notarytool`) uploads the app to Apple, waits for the
  verdict (usually minutes), then **staples** the ticket so Gatekeeper accepts the app offline.
- Without signing + notarization, a downloaded StarkLLM is blocked by Gatekeeper ("cannot be opened because Apple
  cannot check it for malicious software"). **We will not publish unsigned Mac builds and will never tell users to
  bypass Gatekeeper** (no "right-click → Open", no `xattr -d com.apple.quarantine`, no `spctl --master-disable`).

In place (2.9 prep): `package.json` `build.mac` signs a release with `build/mac/sign.js` (electron-builder's
`mac.sign`; the Developer ID comes from `CSC_LINK`), hardened runtime, the release entitlements, a dmg and a zip, the
icon `assets/icon.icns`; `notarize` is `false` until the secrets below exist. `build/check-signed-mac.js` checks every
program file and bundle (one signer, Team ID, hardened runtime, secure timestamp, no test entitlements; with
`--notarized` the stapled ticket and Gatekeeper). `signing-dry-run-mac.yml` proves signer, check and dmg with a
self-signed certificate on the runner. Still to do once the account exists: turn on notarization, sign and notarize the
dmg itself, a release workflow, `latest-mac.yml` and updates on the Mac.

### 3.4 What the owner must do (only he can)

The step-by-step version, with the workflow that uses them: `docs/mac-release-secrets.md`.

1. Use (or create) an Apple Account with two-factor authentication.
2. Enrol in the **Apple Developer Program** as an individual (developer.apple.com/programs/enroll, 99 USD/year),
   including Apple's identity verification. Only the account holder can do this; it cannot be delegated to us.
3. Create the **Developer ID Application** certificate (Certificates, Identifiers & Profiles → "+" → Developer ID
   Application). It needs a certificate signing request made on a Mac (Keychain Access → Certificate Assistant); the
   "StarkLLM IOS" Mac session can prepare the steps, the owner clicks. Only the account holder can create Developer
   ID certificates.
4. Export the certificate with its private key as a `.p12` file with a strong password (Keychain Access → Export).
5. Create an **App Store Connect API key** for notarization (App Store Connect → Users and Access → Integrations →
   Team Keys, role "Developer"); download the `.p8` (only possible once), note the Key ID and Issuer ID.
6. Put the secrets into GitHub (repository → Settings → Secrets and variables → Actions) himself. We need them by
   **name only**:

| Secret name | Content |
|---|---|
| `MAC_CSC_LINK` | the `.p12` file, base64-encoded |
| `MAC_CSC_KEY_PASSWORD` | the `.p12` password |
| `APPLE_API_KEY` | the content of the `.p8` file (the workflow writes it to a temporary file) |
| `APPLE_API_KEY_ID` | the Key ID |
| `APPLE_API_ISSUER` | the Issuer ID |
| `APPLE_TEAM_ID` | the 10-character Team ID |

   Alternative to the API key: `APPLE_ID` + `APPLE_APP_SPECIFIC_PASSWORD` + `APPLE_TEAM_ID` (an app-specific
   password of the Apple Account). The API key is preferred (no personal password, can be revoked alone).
7. Renew the membership every year. If it lapses, already notarized releases keep working, but no new release can be
   signed.

Optionally the owner can sign locally on his own Mac instead of in CI (like the Certum signing on the GEEKOM PC):
then the certificate never leaves his Keychain and only the notarization key is needed; release builds then wait for
him.

---

## 4. CI

New workflows (names as proposals):

- `engine-package-mac.yml` ("Engine package for macOS"), `runs-on: macos-15` (arm64):
  python-build-standalone 3.11 (pinned SHA-256) → `pip install --only-binary=:all: --target ...` →
  Tesseract build (cached by version) → reranker model → strip `__pycache__`, tests, headers → smoke test (start
  `serve_native.py`, `/api/health`, OCR of a test page in German, a short whisper transcription, Chroma add/query) →
  `StarkLLM-engine-v<ver>-mac-arm64.tar.gz` + SHA-256.
- `desktop-mac.yml` ("Desktop app (macOS)"), `runs-on: macos-15`: frontend build, fetch mac runtimes, unpack the
  engine package into `build/engine-native`, `electron-builder --mac --arm64 --publish never`. Without secrets:
  ad-hoc/unsigned, artefact for testing only (never attached to a release). With secrets (release): signed,
  notarized, stapled; then `codesign --verify --deep --strict`, `spctl --assess`, `stapler validate`, and a
  first-start check: install Ollama, pull `qwen2.5:0.5b` + `nomic-embed-text`, start the app headless with CDP
  (`.github/scripts/cdp.mjs` like the Windows e2e) and ask one question about a test document.
- Release: `desktop-release.yml` gets a mac job that uploads `*.dmg`, `*-mac-arm64.zip`, `*.blockmap`,
  `latest-mac.yml` next to the Windows files.

Runners: `macos-14` and `macos-15` are Apple Silicon (M1, 3 vCPU, 7 GB RAM). **No GPU/Metal inside the runner VM**:
Ollama runs on the CPU there, so CI only proves "it works", not speed; speed is measured on the owner's Mac.
`macos-13` is the last Intel image and is being retired; Intel builds would need a larger/paid Intel runner.

Cost: the repository is **public**, so standard GitHub-hosted runners (macOS included) are free and do not use the
account's minutes. (For a private repository macOS minutes count 10x Linux minutes.) Practical limits: fewer
concurrent macOS jobs, slower queues. Keep mac jobs on `workflow_dispatch`, release tags and PRs touching
`desktop/**`, `backend/requirements.txt` or the packaging, not on every push. Cache pip wheels, the Tesseract build
and `node_modules`.

---

## 5. Phased plan

Effort: S = up to 1 day, M = 2-5 days, L = 1-3 weeks (agent work plus owner tests).

### P0: run from source on a Mac (dev mode), effort M

State: the code is merged; a run from source on a Mac was not made, the packed app was used instead (P1).

- On the owner's Mac (via the "StarkLLM IOS" session): Homebrew `python@3.11`, `node`, `tesseract`, Ollama app;
  backend from source (`serve_native.py` with a venv), `npm start` in `desktop/` with `STARKLLM_ENGINE=native` and a
  dev engine folder.
- Code: darwin engine mode = native; engine paths for mac (`python3`, no `.exe`, `tar`); Ollama detection/start on
  mac; hardware detection + unified-memory model fit; application menu (copy/paste); `open-file`; `RLIMIT_NOFILE`;
  hide Windows-only tray items, catalog entries and the NPU panel.
- Done when: first start picks a model that fits the Mac, a German letter is indexed with OCR, a question gets a cited
  answer, voice input works, offline switch blocks downloads.
- Risks: wheels without arm64 builds (low, check early); Chroma file limit; tests that assume Windows paths.

### P1: unsigned local build for testing on the owner's Mac, effort M

State: built and started on a runner (macOS 15.8.2, virtual M1 without Metal); not yet on the owner's Mac.

- `engine-package-mac` build (python-build-standalone + wheels + Tesseract), `electron-builder --mac --arm64 --dir`
  and dmg **built on the owner's Mac itself** (or on the CI runner for compile checks only).
- Testing without changing system security settings:
  - A build made **locally on the same Mac** has no `com.apple.quarantine` attribute (only files downloaded by
    browsers, Mail, AirDrop etc. get it). Gatekeeper's first-launch check is triggered by that attribute, so the
    locally built app starts without any security setting being changed. This is the normal developer workflow.
  - On Apple Silicon every executable must carry at least an **ad-hoc signature** (`codesign -s -`); Electron's and
    the linker's ad-hoc signatures cover this, and the build can re-sign ad-hoc after copying resources.
  - Transfer over `scp`/`rsync` from the CI artefact or the server also sets no quarantine flag. That is acceptable
    for the owner's own test machine only; it is **not** a distribution method and is not offered to users.
  - Not done: disabling Gatekeeper/SIP, `xattr -d` on downloaded builds, "Open anyway" instructions.
  - Expected side effects: Keychain prompts after rebuilds, microphone permission asked again per build (TCC binds
    to the signature), no auto-update.
- Done when: full scenario test (`backend/scenarios`) and the 10-language UI screenshots pass on the Mac; MSI-style
  soak run of a few hours stays stable; memory/temperature acceptable on the owner's Mac.
- Risks: dylib install names in the bundled Tesseract; Python packages writing into the bundle; first-start time
  (pyc compile) - precompile into the cache folder at first start or ship `.pyc`.

### P2: signed + notarized dmg, effort M (blocked on the owner's Apple Developer account)

- Entitlements files, signing of every Mach-O, notarization in CI (or on the owner's Mac), `check-signed-mac.js`,
  clean-Mac test: download the dmg with a browser (quarantine set), open, first answer.
- Done when: a downloaded dmg opens on a Mac with default security settings without any warning except the normal
  "downloaded from the internet" confirmation, and `spctl` says "Notarized Developer ID".
- Risks: notarization rejects (unsigned `.so` deep in site-packages, missing timestamp, disallowed entitlements);
  Apple's service queue times; certificate handling in CI.

### P3: auto-update + Homebrew cask + install.sh, effort M

- electron-updater with the zip and `latest-mac.yml` (works only with signed apps; the update must be signed by the
  same Team ID). Extend `refresh-update-info.js` and `updates.test.js`.
- Homebrew: own tap first (`StarkChristian/homebrew-starkllm`, `brew install --cask starkchristian/starkllm/starkllm`),
  later the official `homebrew/cask` once it qualifies. The cask installs the notarized dmg; `depends_on macos: ">= :sonoma"`,
  `depends_on arch: :arm64`; `zap` stanza for `~/Library/Application Support/StarkLLM` only on explicit `--zap`.
- `install.sh` (website): downloads the notarized dmg over HTTPS, checks its SHA-256 against the release, verifies
  `codesign`/`spctl`/`stapler` **before** copying to `/Applications`, and aborts on any failure. It must never strip
  the quarantine flag or skip Gatekeeper; it is a convenience, not a bypass. Only after P2.
- Website: Mac download button, system requirements (macOS 15+, Apple Silicon, 16 GB recommended), Play-link-style
  wording rules apply.
- Risks: update from an ad-hoc test build to a signed one is not possible (fresh install once).

### P4: parity items, effort L

- Terminal mode on zsh (`webtask.js`, `terminal-core.js` rules and tests for macOS commands, `tools/terminal-try.js`).
- Connections: `platforms` field, hide `windows`/`excel`/`word`; test blender/gimp/davinci/obs/comfyui setup paths on
  mac; decide on a mac "computer use" connection.
- Meeting recording with system sound (ScreenCaptureKit / Core Audio taps, macOS 14.2+), if Electron 45 supports it
  reliably.
- whisper on Metal (whisper.cpp or MLX), optional Apple Vision OCR, optional Core ML / Neural Engine for embeddings
  (counterpart of the Windows NPU work in PR #195).
- Phone link (direct + relay) and backup schedule on mac (launch at login via `app.setLoginItemSettings`).
- Platform-neutral texts in all languages; per-language screenshots on macOS for the final release (release policy).
- Optional Intel x64 build.

### Overall risks

| Risk | Impact | Mitigation |
|---|---|---|
| No Apple Developer account | no public Mac release at all | owner enrols early; P0/P1 do not depend on it |
| Notarization of a large Python bundle (thousands of files) | rejected uploads, slow builds | sign in a script with a file list, check with `codesign --verify` before upload, keep the package slim (as on Windows) |
| Unified-memory model choice too optimistic | swapping, slow Mac, bad first impression | conservative tiers, calibration on the owner's Mac, existing fit warnings |
| CI has no Metal | speed regressions not seen in CI | performance checks on the owner's Mac per release |
| Two platforms double the release work | slower releases | same version, same release; mac job runs in the same release workflow; per-language screenshot rule applies per OS |
| Tesseract build maintenance | breakage on new macOS/Xcode | pin versions, cache, smoke test OCR in CI |
| Electron/OS behaviour differences (menus, shortcuts, focus, RTL text input) | UI bugs on mac only | UI test round on the Mac in all 10 languages (fa/ar RTL, zh/ja IME) |

---

## 6. Open questions for the owner

1. Will you enrol in the Apple Developer Program now (99 USD/year, in your name), so P2 is not blocked later?
2. Signing in CI (certificate as a GitHub secret) or only on your own Mac (certificate stays in your Keychain, releases
   wait for you)?
3. Minimum macOS 15 (decided on 1 Dec 2026) and Apple Silicon only. Is an Intel build wanted at all?
4. Which Mac(s) do we test on (model, chip, RAM, macOS version)? Calibration of the model tiers depends on it.
5. Ollama: should StarkLLM download and install Ollama itself on mac (with our signature/Team ID check), or ask the
   user to install it from ollama.com?
6. OCR: Tesseract (same as Windows, all languages) first and Apple Vision later as an option: agreed?
7. Speech: keep faster-whisper on the CPU for the first release, Metal (whisper.cpp/MLX) later: agreed?
8. Meeting recording with system sound on mac: needed for the first Mac release, or microphone-only first?
9. Windows-only connections (Windows-MCP, Excel, Word): hide on mac; do you want a mac equivalent (screen control,
   Office for Mac / Numbers / Pages)?
10. Distribution: GitHub releases + website + own Homebrew tap; later the official Homebrew cask and/or the Mac App
    Store (the App Store needs the sandbox and is a much bigger change)?
11. Release rhythm: Mac and Windows always the same version number and the same day, or the Mac version may follow?
12. Docker engine on mac: keep it as an advanced choice (as on Windows) or drop it there?
