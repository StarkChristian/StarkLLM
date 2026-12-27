# Source code of the GPL parts of StarkLLM

StarkLLM itself is under the Apache License 2.0 (`LICENSE`). Its packages also contain programs under the GNU General
Public License (GPL) or the GNU Lesser General Public License (LGPL), compiled and not changed by StarkLLM. This page says
which, in which version, where their source code is, and how to ask for a copy. The same text is the section "Source code
of the GPL and LGPL parts" of `NOTICE` (every package carries it; the Docker image has it as
`/usr/share/doc/starkllm/SOURCE-OFFER.txt`).

## What a release carries

A release has, next to the installers, the source files named in `scripts/release/gpl-sources.json`
(`source-<name>-<version>.tar.*`) and the list `SHA256SUMS-sources`; parts marked "on request" below are not among them. They are written by `.github/workflows/source-offer.yml` from `scripts/release/gpl-sources.json`
(pinned hashes and commits; a different file stops the run). The workflow `engine-images.yml` adds the package lists of
the two Docker images (`starkllm-backend-<version>-packages.txt`, `starkllm-frontend-<version>-packages.txt`).
`SHA256SUMS`, the file the install scripts check, is not touched. The workflow `source-offer.yml` is started by hand
(Actions, "Source code of the GPL parts", Run workflow, with the tag of a release that is out).

## Piper and espeak-ng (read-aloud voices)

| Part | Version | Licence | Source code |
| --- | --- | --- | --- |
| Piper (`piper-tts`) | 1.9.2 | GPL-3.0-or-later | https://github.com/OHF-voice/piper1-gpl, tag `v1.9.2`, commit `d38c23a6bfcd8f35341a01f44136883a622402bd`; source distribution `piper_tts-1.9.2.tar.gz` on https://pypi.org/project/piper-tts/1.9.2/#files |
| espeak-ng | 1.52.0.1 | GPL-3.0-or-later | https://github.com/espeak-ng/espeak-ng, commit `724808c5a83f9ef95fdd0db886ba7ba537ff224a` |

- Release files: `source-piper-tts-1.9.2.tar.gz` (the source distribution) and `source-espeak-ng-1.52.0.1.tar.gz` (the commit).
- `piper-tts` is installed from PyPI (`backend/requirements.txt`) as a ready-made package; it contains espeak-ng,
  compiled in. The build files of piper-tts 1.9.2 (`CMakeLists.txt`) fetch exactly the espeak-ng commit above and apply
  a few small changes to it before compiling. Those build files are in the source distribution.
- Source distribution `piper_tts-1.9.2.tar.gz`: SHA-256 `cc3504e9e0d2e38e24526830a665a62b50e9e428787f0bf8aecde59f3243593e`.
  Windows package `piper_tts-1.9.2-cp39-abi3-win_amd64.whl`: SHA-256
  `0c89e953a9a8dd43fbac1137774607a6d8dc41364575c8ac743e17f5b1ff526c`.
- It is installed in the Docker image, in the engine package for Windows (and so in the Windows installer) and in the
  engine of the Mac app. The phone apps do not contain it.
- The two files of StarkLLM that work together with it, `backend/app/services/speak_chinese.py` and
  `backend/app/services/speak_persian.py`, are in this repository. The engine starts the voice as its own process
  (`backend/app/services/voice_service.py`).
- The licence text is in every package: `piper_tts-1.9.2.dist-info/licenses/COPYING` in the engine's Python packages.
  The builds check it (see "For maintainers").

## The libraries inside the av package (audio decoding)

`av` 18.1.1 (PyAV, BSD-3-Clause) is installed from PyPI with its libraries, built by pyav-ffmpeg release `8.1.3-1`
(https://github.com/PyAV-Org/pyav-ffmpeg, commit `11aa2e28d0f07657da5f7256ba59e1e9214f9009`; its `scripts/pkg.py` names the
source and version of each). Read from the files of the wheels on 26 December 2026.

| Part | Version | Licence | In the release files |
| --- | --- | --- | --- |
| FFmpeg | 8.1.3 | GPL-3.0-or-later as linked with x264 and x265 (the libraries alone report LGPL-3.0-or-later) | `source-ffmpeg-8.1.3.tar.xz` |
| x264 | commit `b35605ace3ddf7c1a5d67a2eb553f034aef41d55` (API 165) | GPL-2.0-or-later | `source-x264-b35605ace3dd.tar.gz` |
| x265 | 4.3 | GPL-2.0-or-later | `source-x265-4.3.tar.gz` |
| GnuTLS (Linux, Docker image) | 3.8.13 | LGPL-2.1-or-later | `source-gnutls-3.8.13.tar.xz` |
| Nettle (Linux) | 4.0 | LGPL-3.0-or-later OR GPL-2.0-or-later | `source-nettle-4.0.tar.gz` |
| GMP (Linux) | 6.3.0 | LGPL-3.0-or-later OR GPL-2.0-or-later | `source-gmp-6.3.0.tar.xz` |
| libunistring (Linux) | 1.5 | LGPL-3.0-or-later OR GPL-2.0-or-later | `source-libunistring-1.5.tar.gz` |
| build files | 8.1.3-1 | | `source-pyav-ffmpeg-8.1.3-1.tar.gz` |
| MP3 encoder (a LAME fork, "bwlame") | 4.1.0 | LGPL | not yet: see below |

The x264 and x265 libraries are separate files inside the package (`libx264-165`, `libx265`). The FFmpeg libraries report
"LGPL version 3 or later", because pyav-ffmpeg applies a patch (`patches/ffmpeg.patch`, in the build files) that lets
FFmpeg's `configure` link x264 and x265 without `--enable-gpl`. x264 and x265 are GPL-2.0-or-later, and the package is built
with `--enable-version3`, so StarkLLM treats the package as GPL-3.0-or-later and names it so everywhere.

## Other parts

| Part | Where | What is known |
| --- | --- | --- |
| libgomp (GCC OpenMP runtime) | Linux package of ctranslate2 4.9.4 (Docker image) | GPL-3.0-or-later with the GCC Runtime Library Exception; from the build image of the wheel, GCC 14.2.1 (Red Hat 14.2.1-11) according to the library next to it. Source: https://gcc.gnu.org/git/gcc.git, `libgomp` |
| libgfortran, libquadmath | Linux package of numpy (Docker image) | same licence; GCC 10.2.1 according to the OpenBLAS library next to them (the exact version is named on request) |
| JBIG-KIT | Tesseract for Windows (UB Mannheim installer 5.4.0.20240606) | GPL-2.0-or-later; version 2.1 is the only one published since 2014 (`source-jbigkit-2.1.tar.gz`) |
| libiconv | Tesseract for Windows | LGPL-2.1-or-later; the version inside the installer; source at https://ftp.gnu.org/gnu/libiconv/, sent on request |
| FFmpeg of Chromium | the desktop app (Electron 45.8.2: `ffmpeg.dll` on Windows, `libffmpeg.dylib` on macOS) | LGPL-2.1-or-later; source: the Chromium sources of that Electron version (https://github.com/electron/electron, https://chromium.googlesource.com/chromium/third_party/ffmpeg); the texts are in `LICENSES.chromium.html` in the app's folder |
| Debian packages | Docker backend image (python:3.11-slim, apt) | the list of a release: `starkllm-backend-<version>-packages.txt`; source at https://sources.debian.org and https://snapshot.debian.org |
| Alpine packages | Docker frontend image (nginx) | `starkllm-frontend-<version>-packages.txt`; source at https://git.alpinelinux.org/aports |

The Windows package of ctranslate2 uses Intel's OpenMP runtime (`libiomp5md.dll`), not libgomp.

### Not yet pinned

- **bwlame 4.1.0**: pyav-ffmpeg 8.1.3-1 builds the MP3 encoder from https://github.com/basswood-io/bwlame/archive/refs/tags/v4.1.0.tar.gz
  (SHA-256 `f07647a8db7cf511cb6a82e69483bc3c1ad87355995a74193801029c368cb45c` in its build file). On 26 December 2026 that
  address and the repository answered "not found" (again on 27 December 2026), so the source is not among the release files.
  Before a release carries this `av` version: get the archive from its author or from the build cache of pyav-ffmpeg and keep
  a copy with the release files, or move to a pyav-ffmpeg release whose MP3 encoder source can be reached (its pull request 284,
  merged on 25 December 2026, replaces bwlame).
- **Parts "on request"**: libiconv (Tesseract installer), Chromium's FFmpeg in Electron and the exact GCC versions are not in
  `gpl-sources.json`; their source is sent on request (see the written offer).

## Written offer

For at least three years after the day a version of StarkLLM is published, and for as long as that version is offered for
download on https://github.com/StarkChristian/StarkLLM/releases, anyone can ask for the
source code of the parts above, as it was in that version.

1. Write to **info@starkllm.com**, subject "Source code" and the version of StarkLLM (Settings, About).
2. You get the files by e-mail or as a download link, free of charge. If you prefer a copy on a USB stick or disk, it is
   sent for no more than the cost of the medium and the postage.

## For maintainers

- When `piper-tts` changes in `backend/requirements.txt`, change the versions, commits and hashes here, in `NOTICE`,
  in `backend/SOURCE-OFFER.txt` (a copy of the section of `NOTICE`) and in `scripts/release/gpl-sources.json`.
  `backend/tests/test_source_offer.py` and `scripts/release/gpl_sources.py --check` fail until they match.
- Where to find the commits for a new version: the tag of piper1-gpl; its `CMakeLists.txt`, line `GIT_TAG`
  (`espeak_ng_external`); the version of espeak-ng in the `project(espeak-ng VERSION ...)` line of that commit.
- When `av` changes: PyAV's `scripts/ffmpeg-latest.json` names the pyav-ffmpeg release; its `scripts/pkg.py` names the sources.
  New hashes: `python3 scripts/release/gpl_sources.py --out sources --print` (once, then paste them into the manifest).
- The smoke test of the Windows and macOS engine packages and a step of `backend/Dockerfile` check that the GPL text of
  piper-tts is inside the package or image.
