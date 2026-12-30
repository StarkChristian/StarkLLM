# StarkLLM Packaging Guide

This document describes how to create a clean, distributable zip package of StarkLLM for the Windows Research Beta release. 

## Building the launcher (start.exe)

The Inno Setup installer was retired: it was out of date (v1.0.0-beta) and did not match the released
installers. Releases are built as follows:

1. Recompile the Go launcher (Windows only, from `launcher_src/`):
   `go build -ldflags="-s -w" -o ..\start.exe main.go`
2. Build the desktop shell installer and portable app (from `desktop/`): `npm ci` then `npm run dist`.
   This produces `StarkLLM-v<version>-Setup.exe` and the portable executable in `desktop/dist/`.
3. Build the zip package with `package-release.ps1` (below). It contains the backend and the frontend, and `start.exe` when you built it in step 1 (the program is not kept in the repository; the script skips a missing file with a warning).

### Files every desktop release must contain (in-app updates)

Since 2.0.6 the installed app updates itself from GitHub Releases (`electron-updater`, see `desktop/updates.js`).
`npx electron-builder --win --x64 --publish never` writes these into `desktop/dist/`; upload **all four** to the release:

| File | Why |
|---|---|
| `StarkLLM-v<version>-Setup.exe` | installer, and the file the app downloads |
| `StarkLLM-v<version>-Setup.exe.blockmap` | lets the app download only the changed parts |
| `latest.yml` | version, file name, size and SHA-512 the app checks before installing |
| `StarkLLM-v<version>-Portable.exe` | portable build (cannot update itself; it opens the download page) |

Without `latest.yml` the app falls back to the download page. The release must be published (not a draft or
pre-release) to be offered. The installer is not code-signed yet, so the app does not check a publisher name.

### Pre-built engine images (GHCR)

Publishing a release starts `.github/workflows/engine-images.yml`, which pushes
`ghcr.io/starkchristian/starkllm-backend:<version>` and `ghcr.io/starkchristian/starkllm-frontend:<version>`.
The installed app pulls these instead of building the engine (10-20 minutes) and builds locally only if the pull
fails. **Once, after the first run:** on GitHub, open each package (Profile → Packages → starkllm-backend /
starkllm-frontend → Package settings) and set the visibility to **Public**; private packages cannot be pulled
without a login, and the app then always builds. For an existing tag the workflow can be started by hand
(Actions → Engine images → Run workflow, version without "v").

---

## Automated Packaging (Portable Zip)

To build the portable zip archive (`StarkLLM-v1.0.0-beta.zip`), run the helper script:

1. Run **`.\package-release.ps1`** in PowerShell.
2. Enter the version number when prompted (e.g., `1.0.0-beta`).
3. The script will automatically create the clean zip file in the project root, safely excluding sensitive local data, caches, and `node_modules`.

---

## Manual Packaging (Reference)

If you prefer to zip the package manually, adhere strictly to the following Inclusion and Exclusion lists to avoid leaking private data.

### 1. Inclusion List
The release zip **must include** these files and directories:
- `backend/` (source code)
- `frontend/` (source code)
- `docker-compose.yml`
- `start.bat`
- `start.cmd`
- `unblock.bat`
- `README.md`
- `RELEASE_CHECKLIST.md`
- `PACKAGING.md`
- `.env.example`

### 2. Exclusion List
The release zip **must NOT include**:
- `data/` directory (contains SQLite database, Vector DB chunks, and uploaded documents)
- `knowledge_base_data/` directory (user's personal mapped KB files)
- `.env` file (contains your local environment configuration or secrets)
- `node_modules/` or `dist/` inside frontend
- `venv/`, `.venv/`, `.pytest_cache/`, or `__pycache__/` inside backend
- `.git/` or `.gitignore`
- Any temporary IDE files (`.vscode`, `.gemini`, `scratch`, screenshots, test scripts)

---

## Sanity Notes for Distribution

When distributing the package or writing release notes on GitHub/starkllm.com, always add these explicit notes:

- **Requirements**: Users must install **Docker Desktop** and **Ollama** independently before running `start.bat`.
- **Status**: This is a **Research Beta**.
- **License/Cost**: StarkLLM is **completely free** and **open source**.
- **Liability**: The software is provided "as is", with no warranty and no liability for data loss.
