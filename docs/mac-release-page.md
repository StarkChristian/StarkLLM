# The Mac part of a release page

Draft for the first release with a Mac file. Text for the notes of that release, and what has to be uploaded with it.
Nothing here is published yet; the owner decides about the text and the day. Put the version in place of `X.Y.Z`.

## Text

> ### StarkLLM for Mac (first version)
>
> **You need**
> - a Mac with Apple silicon (M1 or newer); Intel Macs are not supported
> - macOS 15 or newer
> - 8 GB of memory for small models, 16 GB or more recommended
> - at least 15 GB of free space for the app and the AI models
> - [Ollama](https://ollama.com), which runs the AI models; if it is missing, StarkLLM shows where to get it
>
> **Install:** open `StarkLLM-vX.Y.Z-mac-arm64.dmg` and drag StarkLLM to Applications. The app is signed by
> Christian Stark (BNZAX6P33N) and notarized by Apple.
>
> **Macs with less than 20 GB of memory:** a new installation gets the smaller AI model.
>
> **Not on the Mac yet:** web tasks in StarkLLM's own browser window, the terminal, connections that start a program,
> recording the sound of the Mac in a meeting, and installing updates by itself. StarkLLM tells you about a new version
> and opens the download page.
>
> **Check the download** (optional): in the Terminal
> `shasum -a 256 ~/Downloads/StarkLLM-vX.Y.Z-mac-arm64.dmg`
> shows the same value as the line for this file in `SHA256SUMS`.

## Files

| File | Why |
|---|---|
| `StarkLLM-vX.Y.Z-mac-arm64.dmg` | the download. From the moment it is in the newest release, Macs are told about that version (`desktop/updates.js`) and `install.sh` installs it |
| `SHA256SUMS` | one file for the whole release: the lines for Windows and the line for the dmg. `install.sh` stops when the file has no line for the dmg |

The value for the dmg is in the summary of the run of `desktop-release-mac.yml` and in `SHA256SUMS-mac` of its artifact.
`release-sign.js` writes `SHA256SUMS` with the Windows lines only; `node desktop/build/join-sums.js <SHA256SUMS>
<SHA256SUMS-mac>` adds the dmg line before the upload (docs/signing-on-owner-pc.md).
The zip and `latest-mac.yml` are for the in-app update, which is off (`docs/mac-update-design.md`): not uploaded.

## Before it goes out

- The hand test and the hour (M5) of `macos-test-plan.md` on this very build.
- The dmg downloaded with a browser and opened; write down what macOS asks.
- `curl -fsSL https://starkllm.com/install.sh | sh` finds, checks and opens it.
- The limits in the text against `desktop/platform-features.js`.
- README ("Requirements") and the download page name the Mac.
