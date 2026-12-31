# StarkLLM Desktop

**Version:** the [latest release](https://github.com/StarkChristian/StarkLLM/releases/latest); what changed in each version: [RELEASE_NOTES.md](RELEASE_NOTES.md)  
**License:** Apache 2.0 (Open Source)  
**Packages:** Windows `StarkLLM-v<version>-Setup.exe`, signed by "Open Source Developer Christian Stark"; Mac (Apple silicon) `StarkLLM-v<version>-mac-arm64.dmg`, signed and notarized by Apple. SHA-256 sums: the `SHA256SUMS` file of the release  
**Official Website:** [https://www.starkllm.com](https://www.starkllm.com)  
**Documentation & Manual:** [https://www.starkllm.com/manual.html](https://www.starkllm.com/manual.html)

**StarkLLM** is a free, open source assistant for your own documents and letters on Windows and on Mac. It runs in its own
desktop window, reads your PDFs, Word files, e-books, saved e-mails, presentations, photos and scans on your computer,
answers questions about them with the page it found the answer on, and lists the deadlines and amounts in your letters.
The AI models run on your computer through Ollama.

Your files, documents and chats stay on your machine. StarkLLM sends nothing unless you turn on an online feature or start it
yourself: web search (DuckDuckGo), a cloud model provider in Settings (DeepSeek, OpenRouter, Groq, ...), YouTube and
GitHub import, market prices, web tasks, the phone link away from home (through the StarkLLM relay), and the update check
(if you allow it). The first start also downloads the AI models. The chat shows when a question leaves your computer, Settings > Privacy and
permissions lists every connection, and the "Fully offline" switch refuses all of them.

---

## What it does

- 📄 **Questions about your documents** with the page and line each answer comes from; quotations that are not in your documents are flagged.
- 📚 **Whole documents and books:** summaries per chapter are built in the background, so "Summarize the book" works too. EPUB e-books by chapter, PowerPoint by slide.
- 📊 **Tables in PDFs:** a table with lines can be looked at as a table and saved as a CSV or Excel file; an answer names the cell it comes from, for example "table 1, B2".
- 📬 **Inbox:** kind of letter, sender, reference numbers, amounts and deadlines of every letter, found word for word; warnings for possible scam letters.
- 📅 **Deadlines** with reminders and calendar export (.ics). Days between dates, days until a date, working days and dates in the Persian calendar are counted by the program, not guessed by the AI model.
- 🔒 **Protection at rest (optional)** for documents, chats and the search index, and an **encrypted backup** you can keep anywhere.
- 🛡️ **Safe local tools (MCP host)** that run only after your click; text inside documents is treated as data, never as instructions.
- 🧠 **What StarkLLM knows about you:** you can see, change and delete it, and switch memory on or off for each workspace; StarkLLM asks before it keeps something from a chat.
- 🎨 **Themes**, among them some with drawn patterns, text size from 85 to 200 percent, a choice of fonts (one is easier to read with dyslexia), and **Lucy**, a helper robot you can switch off.
- 🎙️ **Voices:** dictation in your own languages and reading aloud with a voice for each language.
- 🌐 **Languages:** the app speaks fifteen languages: English, Chinese, Hindi, Spanish, Arabic, French, Portuguese, Russian, Indonesian, German, Japanese, Turkish, Persian, Italian and Ukrainian; Arabic and Persian are laid out from right to left (a new language is one translation file, see [docs/adding-a-language.md](docs/adding-a-language.md)). Answers follow the language of your question.
- ⚡ Runs on NVIDIA graphics cards and on integrated AMD Radeon / Intel Arc graphics (Windows) and on Apple silicon (Mac); no Docker needed.

What changed in each version, and what is not on the Mac yet: [RELEASE_NOTES.md](RELEASE_NOTES.md).

---

## Requirements

To run StarkLLM smoothly, you need:
- **OS**: Windows 10 or 11 (64-bit), or a Mac with Apple silicon (M1 or newer) and macOS 15 or newer. Intel Macs are not supported.
- **Software**:
  - **Ollama** for the AI models: on Windows StarkLLM offers "Install Ollama for me" and installs the official, signed version itself; on a Mac, or if you prefer, get it from [ollama.com](https://ollama.com) (StarkLLM shows where when it is missing)
  - Nothing else. Since v2.2 the engine is part of the installer; **Docker Desktop is no longer needed**. People who already run Docker Desktop can still choose it in the tray menu ("Use Docker Desktop for the engine (advanced)").
- **Hardware**:
  - **Minimum**: 8 GB RAM (for small models such as `qwen3:4b-instruct`)
  - **Recommended**: 16 GB+ System RAM, NVIDIA GPU with 8GB+ VRAM (for 7B models such as `qwen2.5:7b`); on a Mac, 16 GB or more of memory (a Mac with less than 20 GB gets the smaller AI model on a new installation)
  - **Storage**: Fast SSD with at least 15 GB free space for the app, the engine and the model weights.

---

## Recommended Models

StarkLLM picks and downloads models that fit your computer on the first start; you do not need a terminal. To choose
yourself, Settings has a model list, or pull them with Ollama:

```bash
# Recommended default model pair:
ollama pull qwen2.5:7b
ollama pull nomic-embed-text
```

*Hardware tiers & alternatives:*
- **Standard (16GB RAM / 8GB+ VRAM):** `ollama pull qwen2.5:7b` + `ollama pull nomic-embed-text`
- **Lightweight (8GB RAM laptops):** `ollama pull qwen3:4b-instruct` + `ollama pull nomic-embed-text`. In Persian, Turkish, Russian, Portuguese, Hindi and Indonesian, StarkLLM picks `gemma3:4b` instead, which writes these languages better; for web tasks, project folders and n8n it then offers `qwen3:4b-instruct` (2.5 GB) as a second model
- **Power Workstations (32GB+ RAM / 16GB+ VRAM):** `ollama pull qwen2.5:14b`
- **Multimodal / Vision:** `ollama pull qwen2.5vl:7b` (about 6 GB; reads letters and scans far better than `llava`)

---

## Installation & Launch

### Before the first start
Nothing to install beforehand. If Ollama is missing, StarkLLM offers "Install Ollama for me" and installs the official, signed version itself. You do not need to open a terminal: StarkLLM starts its engine and Ollama and downloads the AI models itself.

### Option A: Windows Installer (Recommended)
1. Download the latest `StarkLLM-v<version>-Setup.exe` from [starkllm.com/download](https://www.starkllm.com/download) or the [latest GitHub release](https://github.com/StarkChristian/StarkLLM/releases/latest). It is signed by "Open Source Developer Christian Stark".
2. Run the setup wizard and start StarkLLM from the desktop shortcut.
3. **The first start downloads the AI models** (about 3 to 10 GB, depending on your graphics card; the splash screen shows the progress). The engine itself comes with the installer. Later starts take seconds.
4. If something is missing (Ollama, a busy port, ...), the window says what and how to fix it; the log is in `%APPDATA%\StarkLLM\engine.log`.

### Option A1: Mac
1. Download the latest `StarkLLM-v<version>-mac-arm64.dmg` from [starkllm.com/download](https://www.starkllm.com/download) or the [latest GitHub release](https://github.com/StarkChristian/StarkLLM/releases/latest).
2. Open the .dmg file and drag StarkLLM to Applications.
3. If [Ollama](https://ollama.com) is missing, StarkLLM shows where to get it. The first start downloads the AI models, as on Windows.
4. A few things are not on the Mac yet, and a new version is opened from the download page instead of being installed by the app: see "StarkLLM for Mac" in [RELEASE_NOTES.md](RELEASE_NOTES.md).

### Option A2: From the terminal
In PowerShell: `irm https://starkllm.com/install.ps1 | iex` downloads the latest release, checks its SHA-256 and its
signature ("Open Source Developer Christian Stark", Certum) and installs it for the current user without administrator
rights. On a Mac: `curl -fsSL https://starkllm.com/install.sh | sh`. Options (`-Version`, `-NoRun` to only download and
verify), the safer two-step form, winget and Homebrew: [docs/install-terminal.md](docs/install-terminal.md).

### Option B: Developer / Source Launch
1. Ensure Docker Desktop and Ollama are running (the source launch builds the engine with Docker; the installer is the way without Docker). Set a `SECRET_KEY` of your own in `.env`; the first account is created with a command ([docs/docker.md](docs/docker.md)).
2. In the repository folder, build the launcher once and run it. The program is not kept in the repository; it needs
   [Go](https://go.dev/dl/) 1.24 or newer:
   ```cmd
   go build -o start.exe launcher_src/main.go
   start.exe
   ```
   *(or `start.cmd`, which needs no build)*
3. The launcher coordinates container startup and launches the native Electron application window.

---

## Verification & Checksums

To verify file integrity before running, compare the SHA-256 hash with the line for your file in the `SHA256SUMS` file of the
[GitHub release](https://github.com/StarkChristian/StarkLLM/releases/latest). On Windows, in PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 StarkLLM-v<version>-Setup.exe
```

On a Mac, in the Terminal:

```sh
shasum -a 256 ~/Downloads/StarkLLM-v<version>-mac-arm64.dmg
```

---

## Code signing policy

Releases are signed with a Certum Open Source Code Signing certificate issued to "Open Source Developer Christian Stark" (the key is in Certum's cloud, SimplySign; every signing session is confirmed on the owner's phone).

- **What is signed:** `StarkLLM.exe`, its uninstaller and the Windows installer. The app is built by GitHub Actions ([desktop-release.yml](.github/workflows/desktop-release.yml)) from a tagged commit of the `main` branch; the signatures are added on the owner's PC ([docs/signing-on-owner-pc.md](docs/signing-on-owner-pc.md)), and the app checks that every update carries the same publisher name. Files of other open source projects that the app ships unchanged (Electron and Chromium libraries, NSIS installer plugins) keep their authors' signature, or none. The Mac app is signed with an Apple Developer ID and notarized by Apple.
- **Committers and reviewers:** [Christian Stark (StarkChristian)](https://github.com/StarkChristian). Changes from other contributors are reviewed by a committer before they are merged.
- **Approvers:** [Christian Stark (StarkChristian)](https://github.com/StarkChristian). Every release is approved by hand before it is signed.
- Everyone in these roles uses multi-factor authentication for GitHub and Certum SimplySign.
- **Privacy:** This program will not transfer any information to other networked systems unless specifically requested by the user or the person installing or operating it. The optional online features and the one-time downloads on the first start are listed on the [privacy page](https://www.starkllm.com/tech-privacy). For people who run the engine with Docker: the Docker images before 2.7.1 contain a library that can report about itself to its maker; 2.7.1 corrects this, see the [notice for Docker users](docs/docker-notice-2.7.1.md).

Details: [www.starkllm.com/code-signing](https://www.starkllm.com/code-signing), [docs/signing-on-owner-pc.md](docs/signing-on-owner-pc.md) (how a release is signed) and [docs/code-signing.md](docs/code-signing.md) (the SignPath pipeline, an alternative that is not in use).

---

## License

StarkLLM is licensed under the [Apache License, Version 2.0](LICENSE).  
Copyright &copy; 2026 Christian Stark.
