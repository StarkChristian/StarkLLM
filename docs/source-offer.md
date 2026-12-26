# Source code of the GPL parts of StarkLLM

StarkLLM itself is under the Apache License 2.0 (`LICENSE`). Its engine also contains a few programs under the GNU
General Public License (GPL) or the GNU Lesser General Public License (LGPL), compiled and not changed by StarkLLM. This
page says which, in which version, where their source code is, and how to ask for a copy. The short form is in `NOTICE`,
which every package carries.

## Piper and espeak-ng (read-aloud voices)

| Part | Version | Licence | Source code |
| --- | --- | --- | --- |
| Piper (`piper-tts`) | 1.9.2 | GPL-3.0-or-later | https://github.com/OHF-voice/piper1-gpl, tag `v1.9.2`, commit `d38c23a6bfcd8f35341a01f44136883a622402bd`; source distribution `piper_tts-1.9.2.tar.gz` on https://pypi.org/project/piper-tts/1.9.2/#files |
| espeak-ng | 1.52.0.1 | GPL-3.0-or-later | https://github.com/espeak-ng/espeak-ng, commit `724808c5a83f9ef95fdd0db886ba7ba537ff224a` |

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
  The builds check it (see below).

## Other GPL and LGPL parts

`THIRD-PARTY.md` lists every part with its licence and link; `NOTICE` names those that are not under a permissive
licence (the libraries inside the PyAV package such as FFmpeg, x264 and x265; JBIG-KIT and libiconv in the Tesseract
build for Windows; the Debian and Alpine packages of the Docker image, whose source is at the distributions). For these
the same offer applies, for the versions in the release that you have; the exact list of a release is its SBOM
(`sbom-*.cdx.json`, attached to the release).

## Written offer

For at least three years after the day a version of StarkLLM is published, and for as long as that version is offered for
download on https://github.com/StarkChristian/StarkLLM/releases, anyone who has received that version can ask for the
source code of the parts above, as it was in that version.

1. Write to **info@starkllm.com**, subject "Source code" and the version of StarkLLM (Settings, About).
2. You get the files by e-mail or as a download link, free of charge. If you prefer a copy on a USB stick or disk, it is
   sent for no more than the cost of the medium and the postage.

## For maintainers

- When `piper-tts` changes in `backend/requirements.txt`, change the versions, commits and hashes here and in `NOTICE`,
  and the `piper-tts` rows in `scripts/third-party.json`. `backend/tests/test_source_offer.py` fails until all of them
  match.
- Where to find the commits for a new version: the tag of piper1-gpl; its `CMakeLists.txt`, line `GIT_TAG`
  (`espeak_ng_external`); the version of espeak-ng in the `project(espeak-ng VERSION ...)` line of that commit.
- The smoke test of the Windows and macOS engine packages and a step of `backend/Dockerfile` check that the GPL text of
  piper-tts is inside the package or image.
