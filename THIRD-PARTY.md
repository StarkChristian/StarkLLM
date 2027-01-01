# Third-party components

Every third-party component that StarkLLM's engine, desktop app and web UI ship, with its licence and where it
comes from. Written by `scripts/third-party.py` from the components' own metadata and `scripts/third-party.json`;
do not edit it by hand. StarkLLM itself is licensed under the Apache License 2.0 (`LICENSE`).

Versions of packages that another package brings in are the ones at the time of writing; a release's exact list
is its SBOM (`sbom-*.cdx.json`). Licence texts: the `*.dist-info` folders of the engine, the `LICENSE*` files of
the other parts, and `third-party-licenses.txt` for the web UI. Source code of the GPL and LGPL parts, with a written
offer: `NOTICE` and `docs/source-offer.md`.

## Engine: Python packages

| Component | Version | Licence | Link | Direct |
| --- | --- | --- | --- | --- |
| aiohappyeyeballs | 2.7.1 | PSF-2.0 | https://github.com/aio-libs/aiohappyeyeballs |  |
| aiohttp | 3.14.5 | Apache-2.0 AND MIT | https://github.com/aio-libs/aiohttp |  |
| aiohttp-retry | 2.9.1 | MIT | https://github.com/inyutin/aiohttp_retry |  |
| aiosignal | 1.4.0 | Apache 2.0 | https://github.com/aio-libs/aiosignal |  |
| alembic | 1.20.1 | MIT | https://github.com/sqlalchemy/alembic/ | yes |
| annotated-doc | 0.0.7 | MIT | https://github.com/fastapi/annotated-doc |  |
| annotated-types | 0.8.0 | MIT | https://github.com/annotated-types/annotated-types |  |
| anyio | 4.16.0 | MIT | https://github.com/agronholm/anyio |  |
| argon2-cffi | 25.1.0 | MIT | https://github.com/hynek/argon2-cffi | yes |
| argon2-cffi-bindings | 26.2.0 | MIT | https://github.com/hynek/argon2-cffi-bindings |  |
| attrs | 26.1.0 | MIT | https://github.com/python-attrs/attrs |  |
| av | 18.1.1 | BSD-3-Clause | https://github.com/PyAV-Org/PyAV |  |
| bcrypt | 5.1.0 | Apache-2.0 | https://github.com/pyca/bcrypt/ |  |
| build | 1.6.1 | MIT | https://github.com/pypa/build |  |
| certifi | 2026.11.20 | MPL-2.0 | https://github.com/certifi/python-certifi |  |
| cffi | 2.1.1 | MIT-0 | https://github.com/python-cffi/cffi |  |
| charset-normalizer | 3.5.3 | MIT | https://github.com/jawah/charset_normalizer |  |
| chromadb | 1.5.9 | Apache Software License | https://github.com/chroma-core/chroma | yes |
| click | 8.5.1 | BSD-3-Clause | https://github.com/pallets/click/ |  |
| colorama | 0.4.6 | BSD License | https://github.com/tartley/colorama |  |
| cryptography | 51.0.1 | Apache-2.0 OR BSD-3-Clause | https://github.com/pyca/cryptography/ | yes |
| ctranslate2 | 4.9.4 | MIT | https://github.com/OpenNMT/CTranslate2 |  |
| ddgs | 9.16.1 | MIT | https://github.com/deedy5/ddgs | yes |
| defusedxml | 0.7.1 | PSF-2.0 | https://github.com/tiran/defusedxml |  |
| durationpy | 0.12 | MIT | https://github.com/icholy/durationpy |  |
| et_xmlfile | 2.0.0 | MIT | https://foss.heptapod.net/openpyxl/et_xmlfile |  |
| fastapi | 0.168.3 | MIT | https://github.com/fastapi/fastapi | yes |
| faster-whisper | 1.2.1 | MIT | https://github.com/SYSTRAN/faster-whisper | yes |
| filelock | 4.7.0 | MIT | https://github.com/tox-dev/filelock |  |
| FlashRank | 0.2.10 | Apache 2.0 | https://github.com/PrithivirajDamodaran/FlashRank | yes |
| flatbuffers | 26.12.11 | Apache 2.0 | https://github.com/google/flatbuffers |  |
| frozenlist | 1.8.0 | Apache-2.0 | https://github.com/aio-libs/frozenlist |  |
| fsspec | 2026.9.0 | BSD-3-Clause | https://github.com/fsspec/filesystem_spec |  |
| googleapis-common-protos | 1.76.0 | Apache-2.0 | https://github.com/googleapis/google-cloud-python/tree/main/packages/googleapis-common-protos |  |
| grpcio | 1.86.1 | Apache-2.0 | https://github.com/grpc/grpc |  |
| h11 | 0.16.0 | MIT | https://github.com/python-hyper/h11 |  |
| hf-xet | 1.8.2 | Apache-2.0 | https://github.com/huggingface/xet-core.git |  |
| hijridate | 2.6.0 | MIT | https://github.com/dralshehri/hijridate | yes |
| httpcore | 1.0.9 | BSD-3-Clause | https://github.com/encode/httpcore |  |
| httpcore2 | 2.18.1 | BSD-3-Clause | https://github.com/pydantic/httpx2/blob/main/src/httpcore2 |  |
| httptools | 0.9.0 | MIT | https://github.com/MagicStack/httptools |  |
| httpx | 0.29.0 | BSD-3-Clause | https://github.com/encode/httpx | yes |
| httpx2 | 2.18.1 | BSD-3-Clause | https://github.com/pydantic/httpx2 |  |
| huggingface_hub | 2.8.0 | Apache-2.0 | https://github.com/huggingface/huggingface_hub |  |
| idna | 3.22 | BSD-3-Clause | https://github.com/kjd/idna |  |
| importlib_resources | 7.1.0 | Apache-2.0 | https://github.com/python/importlib_resources |  |
| jsonschema | 4.26.0 | MIT | https://github.com/python-jsonschema/jsonschema |  |
| jsonschema-specifications | 2025.9.1 | MIT | https://github.com/python-jsonschema/jsonschema-specifications |  |
| kubernetes | 37.0.3 | Apache-2.0 | https://github.com/kubernetes-client/python |  |
| lxml | 6.2.1 | BSD-3-Clause | https://github.com/lxml/lxml |  |
| Mako | 1.4.3 | MIT | https://www.makotemplates.org/ |  |
| markdown-it-py | 4.4.0 | MIT License | https://github.com/executablebooks/markdown-it-py |  |
| MarkupSafe | 3.0.4 | BSD-3-Clause | https://github.com/pallets/markupsafe/ |  |
| mdurl | 0.1.2 | MIT License | https://github.com/executablebooks/mdurl |  |
| mmh3 | 5.3.2 | MIT License | https://github.com/hajimes/mmh3 |  |
| multidict | 7.3.0 | Apache-2.0 | https://github.com/aio-libs/multidict |  |
| numpy | 2.4.6 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 | https://github.com/numpy/numpy |  |
| oauthlib | 4.0.1 | BSD-3-Clause | https://github.com/oauthlib/oauthlib |  |
| onnxruntime | 1.28.0 | MIT License | https://onnxruntime.ai | yes |
| openpyxl | 3.1.5 | MIT | https://foss.heptapod.net/openpyxl/openpyxl | yes |
| opentelemetry-api | 1.46.2 | Apache-2.0 | https://github.com/open-telemetry/opentelemetry-python |  |
| opentelemetry-exporter-otlp-common | 0.67b2 | Apache-2.0 | https://github.com/open-telemetry/opentelemetry-python |  |
| opentelemetry-exporter-otlp-proto-common | 1.46.2 | Apache-2.0 | https://github.com/open-telemetry/opentelemetry-python |  |
| opentelemetry-exporter-otlp-proto-grpc | 1.46.2 | Apache-2.0 | https://github.com/open-telemetry/opentelemetry-python |  |
| opentelemetry-proto | 1.46.2 | Apache-2.0 | https://github.com/open-telemetry/opentelemetry-python |  |
| opentelemetry-sdk | 1.46.2 | Apache-2.0 | https://github.com/open-telemetry/opentelemetry-python |  |
| opentelemetry-semantic-conventions | 0.67b2 | Apache-2.0 | https://github.com/open-telemetry/opentelemetry-python |  |
| orjson | 3.13.0 | MPL-2.0 AND (Apache-2.0 OR MIT) | https://github.com/ijl/orjson |  |
| overrides | 7.7.0 | Apache License, Version 2.0 | https://github.com/mkorpela/overrides |  |
| packaging | 26.4 | Apache-2.0 OR BSD-2-Clause | https://github.com/pypa/packaging |  |
| pandas | 3.1.2 | BSD-3-Clause | https://github.com/pandas-dev/pandas | yes |
| passlib | 1.7.4 | BSD-3-Clause | https://passlib.readthedocs.io | yes |
| pathvalidate | 3.3.1 | MIT License | https://github.com/thombashi/pathvalidate |  |
| pillow | 13.0.0 | MIT-CMU | https://github.com/python-pillow/Pillow | yes |
| piper-tts | 1.9.2 | GPL-3.0-or-later | http://github.com/OHF-voice/piper1-gpl | yes |
| primp | 2.0.2 | MIT License | https://github.com/deedy5/primp |  |
| propcache | 0.5.4 | Apache-2.0 | https://github.com/aio-libs/propcache |  |
| protobuf | 7.37.1 | BSD-3-Clause | https://developers.google.com/protocol-buffers/ |  |
| pyasn1 | 0.6.5 | BSD-2-Clause | https://github.com/pyasn1/pyasn1 |  |
| pybase64 | 1.5.4 | BSD-2-Clause | https://github.com/mayeut/pybase64 |  |
| pycparser | 3.12 | BSD-3-Clause | https://github.com/eliben/pycparser |  |
| pydantic | 2.14.4 | MIT | https://github.com/pydantic/pydantic | yes |
| pydantic_core | 2.50.5 | MIT | https://github.com/pydantic/pydantic/tree/main/pydantic-core |  |
| pydantic-settings | 2.16.4 | MIT | https://github.com/pydantic/pydantic-settings | yes |
| Pygments | 2.21.1 | BSD-2-Clause | https://github.com/pygments/pygments |  |
| PyJWT | 2.15.1 | MIT | https://github.com/jpadilla/pyjwt | yes |
| pypdfium2 | 5.15.2 | BSD-3-Clause, Apache-2.0 (PDFium: see licenses/ of the package) | https://github.com/pypdfium2-team/pypdfium2 | yes |
| PyPika | 0.51.1 | Apache License Version 2.0 | https://github.com/kayak/pypika |  |
| pypinyin | 0.55.0 | MIT | https://github.com/mozillazg/python-pinyin | yes |
| pyproject_hooks | 1.3.3 | MIT | https://github.com/pypa/pyproject-hooks |  |
| pytesseract | 0.3.13 | Apache License 2.0 | https://github.com/madmaze/pytesseract | yes |
| python-dateutil | 4.0.0 | BSD-3-Clause | https://github.com/dateutil/dateutil |  |
| python-docx | 1.2.0 | MIT | https://github.com/python-openxml/python-docx | yes |
| python-dotenv | 1.2.4 | BSD-3-Clause | https://github.com/theskumar/python-dotenv |  |
| python-multipart | 0.0.37 | Apache-2.0 | https://github.com/Kludex/python-multipart | yes |
| PyYAML | 6.0.5 | MIT | https://github.com/yaml/pyyaml |  |
| referencing | 0.37.0 | MIT | https://github.com/python-jsonschema/referencing |  |
| requests | 2.34.2 | Apache-2.0 | https://github.com/psf/requests | yes |
| requests-oauthlib | 2.0.0 | ISC | https://github.com/requests/requests-oauthlib |  |
| rich | 15.0.0 | MIT | https://github.com/Textualize/rich |  |
| rpds-py | 2026.9.1 | MIT | https://github.com/crate-py/rpds |  |
| rsa | 4.9.1 | Apache-2.0 | https://github.com/sybrenstuvel/python-rsa |  |
| shellingham | 1.5.4 | ISC License | https://github.com/sarugaku/shellingham |  |
| six | 1.17.0 | MIT | https://github.com/benjaminp/six |  |
| SQLAlchemy | 2.1.10 | MIT | https://github.com/sqlalchemy/sqlalchemy | yes |
| starlette | 1.11.2 | BSD-3-Clause | https://github.com/Kludex/starlette |  |
| tenacity | 9.2.1 | Apache-2.0 | https://github.com/jd/tenacity |  |
| tokenizers | 0.23.3 | Apache Software License | https://github.com/huggingface/tokenizers |  |
| tqdm | 4.70.2 | MPL-2.0 AND MIT | https://github.com/tqdm/tqdm |  |
| truststore | 0.10.5 | MIT | https://github.com/sethmlarson/truststore |  |
| typer | 0.29.5 | MIT | https://github.com/fastapi/typer |  |
| typing_extensions | 4.16.0 | PSF-2.0 | https://github.com/python/typing_extensions |  |
| typing-inspection | 0.4.5 | MIT | https://github.com/pydantic/typing-inspection |  |
| tzdata | 2026.6 | Apache-2.0 | https://github.com/python/tzdata | yes |
| unicode-rbnf | 2.5.2 | MIT | https://github.com/rhasspy/unicode-rbnf | yes |
| urllib3 | 2.8.1 | MIT | https://github.com/urllib3/urllib3 |  |
| uvicorn | 0.58.0 | BSD-3-Clause | https://github.com/Kludex/uvicorn | yes |
| uvloop | 0.24.0 | MIT License | https://github.com/MagicStack/uvloop |  |
| watchfiles | 1.3.0 | MIT | https://github.com/samuelcolvin/watchfiles |  |
| websocket-client | 1.9.2 | Apache-2.0 | https://github.com/websocket-client/websocket-client/ |  |
| websockets | 17.4 | BSD-3-Clause | https://github.com/python-websockets/websockets | yes |
| yarl | 1.25.1 | Apache-2.0 | https://github.com/aio-libs/yarl |  |
| youtube-transcript-api | 1.2.6 | MIT | https://github.com/jdepoix/youtube-transcript-api | yes |

## Desktop app: npm packages

| Component | Version | Licence | Link | Direct |
| --- | --- | --- | --- | --- |
| debug | 4.4.3 | MIT | https://www.npmjs.com/package/debug |  |
| electron | 45.8.2 | MIT | https://www.npmjs.com/package/electron | yes |
| electron-updater | 6.8.11 | MIT | https://www.npmjs.com/package/electron-updater | yes |
| argparse | 2.0.1 | Python-2.0 | https://www.npmjs.com/package/argparse |  |
| builder-util-runtime | 9.7.0 | MIT | https://www.npmjs.com/package/builder-util-runtime |  |
| fs-extra | 10.1.0 | MIT | https://www.npmjs.com/package/fs-extra |  |
| js-yaml | 4.3.3 | MIT | https://www.npmjs.com/package/js-yaml |  |
| jsonfile | 6.2.1 | MIT | https://www.npmjs.com/package/jsonfile |  |
| semver | 7.7.4 | ISC | https://www.npmjs.com/package/semver |  |
| universalify | 2.0.1 | MIT | https://www.npmjs.com/package/universalify |  |
| graceful-fs | 4.2.11 | ISC | https://www.npmjs.com/package/graceful-fs |  |
| lazy-val | 1.0.5 | MIT | https://www.npmjs.com/package/lazy-val |  |
| lodash.escaperegexp | 4.1.2 | MIT | https://www.npmjs.com/package/lodash.escaperegexp |  |
| lodash.isequal | 4.5.0 | MIT | https://www.npmjs.com/package/lodash.isequal |  |
| ms | 2.1.3 | MIT | https://www.npmjs.com/package/ms |  |
| qrcode-generator | 2.0.4 | MIT | https://www.npmjs.com/package/qrcode-generator | yes |
| sax | 1.6.1 | BlueOak-1.0.0 | https://www.npmjs.com/package/sax |  |
| tiny-typed-emitter | 2.1.0 | MIT | https://www.npmjs.com/package/tiny-typed-emitter |  |

## Web UI: npm packages

| Component | Version | Licence | Link | Direct |
| --- | --- | --- | --- | --- |
| argparse | 2.0.1 | Python-2.0 | https://www.npmjs.com/package/argparse |  |
| entities | 4.5.0 | BSD-2-Clause | https://www.npmjs.com/package/entities |  |
| highlight.js | 11.13.0 | BSD-3-Clause | https://www.npmjs.com/package/highlight.js | yes |
| linkify-it | 5.0.2 | MIT | https://www.npmjs.com/package/linkify-it |  |
| lucide-react | 1.94.0 | ISC | https://www.npmjs.com/package/lucide-react | yes |
| markdown-it | 14.3.3 | MIT | https://www.npmjs.com/package/markdown-it | yes |
| mdurl | 2.0.0 | MIT | https://www.npmjs.com/package/mdurl |  |
| punycode.js | 2.3.1 | MIT | https://www.npmjs.com/package/punycode.js |  |
| react | 19.3.1 | MIT | https://www.npmjs.com/package/react | yes |
| react-dom | 19.3.1 | MIT | https://www.npmjs.com/package/react-dom | yes |
| scheduler | 0.28.0 | MIT | https://www.npmjs.com/package/scheduler |  |
| uc.micro | 2.1.0 | MIT | https://www.npmjs.com/package/uc.micro |  |
| zustand | 5.1.0 | MIT | https://www.npmjs.com/package/zustand | yes |

## Inside Python packages

| Component | Version | Licence | Link | Where |
| --- | --- | --- | --- | --- |
| espeak-ng | 1.52.0.1 (commit 724808c) | GPL-3.0-or-later | https://github.com/espeak-ng/espeak-ng/tree/724808c5a83f9ef95fdd0db886ba7ba537ff224a | piper-tts (espeakbridge, espeak-ng-data); compiled by the build of piper-tts 1.9.2; source offer in NOTICE |
| piper-tts (source) | 1.9.2 (tag v1.9.2) | GPL-3.0-or-later | https://github.com/OHF-voice/piper1-gpl/tree/d38c23a6bfcd8f35341a01f44136883a622402bd | source of the piper-tts package above; source offer in NOTICE |
| libtashkeel (model) |  | MIT | https://github.com/mush42/libtashkeel | piper-tts (piper_tts/tashkeel) |
| Nakdimon (model) |  | MIT | https://github.com/elazarg/nakdimon | piper-tts (piper_tts/hebrew; not in the Windows and macOS packages) |
| g2pW |  | Apache-2.0 | https://github.com/GitYCC/g2pW | piper-tts |
| FFmpeg libraries | 8.1.3 | GPL-3.0-or-later as linked with x264 and x265 (the libraries alone report LGPL-3.0-or-later) | https://ffmpeg.org/ | av (av.libs); built by pyav-ffmpeg 8.1.3-1; source in the release files |
| x264 | commit b35605a (API 165) | GPL-2.0-or-later | https://www.videolan.org/developers/x264.html | av (av.libs); source in the release files |
| x265 | 4.3 | GPL-2.0-or-later | https://www.videolan.org/developers/x265.html | av (av.libs); source in the release files |
| LAME | bwlame 4.1.0 | LGPL-2.0-or-later | https://lame.sourceforge.io/ | av (av.libs); source not among the release files, see NOTICE |
| GnuTLS, Nettle, GMP, libunistring | 3.8.13, 4.0, 6.3.0, 1.5 | LGPL-2.1-or-later / LGPL-3.0-or-later OR GPL-2.0-or-later | https://www.gnutls.org/ | av (av.libs, Linux); source in the release files |
| dav1d, libvpx, libwebp, Opus, SVT-AV1, opencore-amr, libvpl |  | BSD-2-Clause / BSD-3-Clause / BSD-3-Clause-Clear / Apache-2.0 / MIT | https://github.com/PyAV-Org/pyav-ffmpeg | av (av.libs) |
| Silero VAD (model) | 6 | MIT | https://github.com/snakers4/silero-vad | faster-whisper (assets) |
| PDFium, with FreeType, HarfBuzz, ICU, Little CMS, libjpeg-turbo, OpenJPEG, libpng, libtiff, AGG, Abseil |  | BSD-3-Clause / Apache-2.0 and the permissive licences in the package's BUILD_LICENSES | https://pdfium.googlesource.com/pdfium/ | pypdfium2 |
| OpenBLAS, libgfortran, libquadmath |  | BSD-3-Clause / GPL-3.0-or-later WITH GCC-exception-3.1 / LGPL-2.1-or-later | https://github.com/numpy/numpy/blob/main/LICENSE.txt | numpy (numpy.libs) |
| libjpeg-turbo, libtiff, libpng, FreeType, HarfBuzz, Little CMS, OpenJPEG, libwebp, libavif, zstd, xz, brotli, XCB |  | see Pillow's LICENSE file | https://github.com/python-pillow/Pillow/blob/main/LICENSE | pillow (pillow.libs) |
| Libraries in ONNX Runtime |  | see ThirdPartyNotices.txt | https://github.com/microsoft/onnxruntime/blob/main/ThirdPartyNotices.txt | onnxruntime |
| libgomp | GCC 14.2.1 | GPL-3.0-or-later WITH GCC-exception-3.1 | https://gcc.gnu.org/ | ctranslate2 (ctranslate2.libs, Linux) |
| Rust crates |  | see the packages' sboms folders | https://crates.io/ | chromadb, cryptography, hf-xet, orjson, primp, pydantic-core, rpds-py, tokenizers, watchfiles |

## Runtimes and tools

| Component | Version | Licence | Link | Where |
| --- | --- | --- | --- | --- |
| Python | 3.11 | PSF-2.0 | https://www.python.org/ | engine (Windows, Docker image); 3.12 and 3.14: desktop app for Windows (Connections) |
| python-build-standalone (Python) | 3.11 | PSF-2.0; build scripts MPL-2.0 | https://github.com/astral-sh/python-build-standalone | engine (macOS) |
| Microsoft Visual C++ runtime (engine for Windows; vcruntime140 comes with Python) | 14 | Microsoft Visual C++ Redistributable licence (Redistributable Code) | https://learn.microsoft.com/cpp/windows/redistributing-visual-cpp-files | msvcp140.dll, msvcp140_1.dll |
| uv |  | Apache-2.0 OR MIT | https://github.com/astral-sh/uv | desktop app (Connections) |
| node |  | MIT and the licences of its libraries (LICENSE) | https://nodejs.org/ | desktop app (Connections) |
| npm |  | Artistic-2.0 | https://github.com/npm/cli | desktop app (Connections, with node) |
| Chromium in Electron |  | see LICENSES.chromium.html in the app's folder | https://github.com/electron/electron | desktop app |
| FFmpeg of Chromium in Electron | Electron 45.8.2 | LGPL-2.1-or-later | https://chromium.googlesource.com/chromium/third_party/ffmpeg | desktop app (ffmpeg.dll, libffmpeg.dylib); source: the Chromium sources of that Electron version |
| Tesseract OCR |  | Apache-2.0 | https://github.com/tesseract-ocr/tesseract | engine |
| Leptonica |  | BSD-2-Clause | http://www.leptonica.org/ | engine (OCR) |
| libpng (macOS) | 1.6 | libpng-2.0 | http://www.libpng.org/pub/png/libpng.html | engine (OCR, macOS) |
| tessdata_fast (osd, eng, deu, fra, spa, ita, por, rus, hin, ind, tur, ara, fas, chi_sim, jpn) |  | Apache-2.0 | https://github.com/tesseract-ocr/tessdata_fast | engine (OCR) |
| tinyasr (library) | commit c2e03f2 | Apache-2.0 | https://github.com/dkaraush/tinyasr/tree/c2e03f26442ab2e4b9e14c3919a85eede2f86d84 | engine from 2.11 (dictation with speech packs), built from its source; docs/tinyasr.md |

## Tesseract OCR for Windows (libraries of the UB Mannheim build)

| Component | Version | Licence | Link | Where |
| --- | --- | --- | --- | --- |
| libarchive |  | BSD-2-Clause | https://libarchive.org/ | libarchive-13.dll |
| libtiff |  | libtiff (MIT-like) | https://libtiff.gitlab.io/libtiff/ | libtiff-6.dll |
| GCC runtime |  | GPL-3.0-or-later WITH GCC-exception-3.1 | https://gcc.gnu.org/ | libgcc_s_seh-1.dll, libstdc++-6.dll |
| winpthreads |  | MIT AND BSD-3-Clause | https://www.mingw-w64.org/ | libwinpthread-1.dll |
| libb2 |  | CC0-1.0 | https://github.com/BLAKE2/libb2 | libb2-1.dll |
| bzip2 |  | bzip2-1.0.6 | https://sourceware.org/bzip2/ | libbz2-1.dll |
| OpenSSL |  | Apache-2.0 | https://www.openssl.org/ | libcrypto-3-x64.dll |
| Expat |  | MIT | https://libexpat.github.io/ | libexpat-1.dll |
| libiconv | as in the installer | LGPL-2.1-or-later | https://www.gnu.org/software/libiconv/ | libiconv-2.dll, source on request |
| LZ4 |  | BSD-2-Clause | https://lz4.org/ | liblz4.dll |
| XZ Utils (liblzma) |  | 0BSD | https://tukaani.org/xz/ | liblzma-5.dll |
| zlib |  | Zlib | https://www.zlib.net/ | zlib1.dll |
| Zstandard |  | BSD-3-Clause OR GPL-2.0-only | https://github.com/facebook/zstd | libzstd.dll |
| GIFLIB |  | MIT | https://giflib.sourceforge.net/ | libgif-7.dll |
| libjpeg-turbo |  | IJG AND BSD-3-Clause AND Zlib | https://libjpeg-turbo.org/ | libjpeg-8.dll |
| OpenJPEG |  | BSD-2-Clause | https://www.openjpeg.org/ | libopenjp2-7.dll |
| libpng |  | libpng-2.0 | http://www.libpng.org/pub/png/libpng.html | libpng16-16.dll |
| libwebp |  | BSD-3-Clause | https://developers.google.com/speed/webp | libwebp-7.dll, libwebpmux-3.dll, libsharpyuv-0.dll |
| libdeflate |  | MIT | https://github.com/ebiggers/libdeflate | libdeflate.dll |
| JBIG-KIT | 2.1 | GPL-2.0-or-later | https://www.cl.cam.ac.uk/~mgk25/jbigkit/ | libjbig-0.dll, source in the release files |
| LERC |  | Apache-2.0 | https://github.com/Esri/lerc | libLerc.dll |

## Models, voices and fonts

| Component | Version | Licence | Link | Where |
| --- | --- | --- | --- | --- |
| de_DE-thorsten-medium |  | voice data and base voice CC0-1.0 (see MODEL_CARD); voice collection MIT | https://huggingface.co/rhasspy/piper-voices/blob/4564f994a916fb1ff316c1024ecabd80283247ab/de/de_DE/thorsten/medium/MODEL_CARD | engine (read aloud) |
| en_US-mike-medium |  | voice data and base voice CC0-1.0 (see MODEL_CARD); voice collection MIT | https://huggingface.co/rhasspy/piper-voices/blob/4564f994a916fb1ff316c1024ecabd80283247ab/en/en_US/mike/medium/MODEL_CARD | engine (read aloud) |
| ar_JO-clartts-medium |  | voice data CC BY 4.0 (ClArTTS), base voice CC0-1.0 (see MODEL_CARD); voice collection MIT | https://huggingface.co/rhasspy/piper-voices/blob/c6f97394e50f7b497d4c739188a49a0f1b532767/ar/ar_JO/clartts/medium/MODEL_CARD | not in the setup: fetched when the user asks for it (read aloud) |
| es_ES-davefx-medium |  | voice data and base voice CC0-1.0 (see MODEL_CARD); voice collection MIT | https://huggingface.co/rhasspy/piper-voices/blob/c6f97394e50f7b497d4c739188a49a0f1b532767/es/es_ES/davefx/medium/MODEL_CARD | not in the setup: fetched when the user asks for it (read aloud) |
| fa_IR-mana-tinyava (tiny-ava v2) |  | CC BY 4.0 (Mehdi Allahyari / OncillaAI), recordings Mana-TTS CC0-1.0 | https://huggingface.co/mehdi-hf/tiny-ava/blob/3640815e1b1b428421b48f4a4b760e678f27dd39/README.md | not in the setup: fetched when the user asks for it (read aloud); Persian is not offered yet |
| persian-g2p-tiny |  | MIT (Mehdi Allahyari), data HomoRich-G2P-Persian CC0-1.0 | https://huggingface.co/mehdi-hf/persian-g2p-tiny/blob/3f6994c82e52628fe948102a7009d281fc9aa99d/README.md | not in the setup: fetched when the user asks for it (read aloud); Persian is not offered yet |
| fr_FR-siwis-medium |  | voice data CC BY 4.0 (SIWIS), base voice Hi-Fi TTS CC BY 4.0 (see MODEL_CARD); voice collection MIT | https://huggingface.co/rhasspy/piper-voices/blob/c6f97394e50f7b497d4c739188a49a0f1b532767/fr/fr_FR/siwis/medium/MODEL_CARD | not in the setup: fetched when the user asks for it (read aloud) |
| it_IT-paola-medium |  | voice data CC0-1.0, base voice Hi-Fi TTS CC BY 4.0 (see MODEL_CARD); voice collection MIT | https://huggingface.co/rhasspy/piper-voices/blob/c6f97394e50f7b497d4c739188a49a0f1b532767/it/it_IT/paola/medium/MODEL_CARD | not in the setup: fetched when the user asks for it (read aloud) |
| tr_TR-antalia-medium |  | voice and voice data CC BY 4.0 (Antalia, Patientdesk.ai), base voice LJ Speech, public domain (see MODEL_CARD) | https://huggingface.co/ozgurguler/piper-tr-antalia-medium/blob/22b2a016887632416c2a5fb2de515c3957077e47/MODEL_CARD.md | not in the setup: fetched when the user asks for it (read aloud) |
| zh_CN-chaowen-medium |  | voice data CC0-1.0, base voice Hi-Fi TTS CC BY 4.0 (see MODEL_CARD); voice collection MIT | https://huggingface.co/rhasspy/piper-voices/blob/c6f97394e50f7b497d4c739188a49a0f1b532767/zh/zh_CN/chaowen/medium/MODEL_CARD | not in the setup: fetched when the user asks for it (read aloud) |
| TinyASR speech packs (*.tzf), tinylid | revision 0b8ad96 | Apache-2.0; trained primarily on YODAS v3 (CC BY 3.0, next row); speech finder Silero VAD (MIT) | https://huggingface.co/TelegramMessenger/TinyASR/blob/0b8ad96c026b90e3d47e20fa2b3d7b0c87a68239/README.md | not in the setup: fetched when the user asks for it (dictation, from 2.11) |
| YODAS v3 (training data of the TinyASR speech packs) |  | recordings CC BY 3.0 (https://creativecommons.org/licenses/by/3.0/), per-source attribution on the dataset card; ESPnet: William Chen, Shinnosuke Takamichi, Sayaka Shiota, Satoru Fukayama, Samuele Cornell, Shinji Watanabe, Interspeech 2026, doi:10.21437/Interspeech.2026-386 | https://huggingface.co/datasets/espnet/yodas3 | not shipped: the speech packs were trained on it; credit in NOTICE |
| ms-marco-TinyBERT-L-2-v2 |  | model Apache-2.0; ONNX export CC-BY-SA-4.0 (FlashRank, Prithiviraj Damodaran, https://huggingface.co/prithivida/flashrank) | https://huggingface.co/cross-encoder/ms-marco-TinyBERT-L2-v2 | engine (search) |
| Geist and Geist Mono |  | OFL-1.1 | https://github.com/vercel/geist-font | desktop app |
| Inter | 5.3.2 (Fontsource) | OFL-1.1 | https://github.com/rsms/inter | app (standard font); iOS app (Settings, Text, Font) |
| Atkinson Hyperlegible Next | 5.3.1 (Fontsource) | OFL-1.1 | https://github.com/googlefonts/atkinson-hyperlegible-next | app (Settings, Look, Font); iOS app (Settings, Text, Font) |
| Literata | 5.3.1 (Fontsource) | OFL-1.1 | https://github.com/googlefonts/literata | app (Settings, Look, Font); iOS app (Settings, Text, Font) |
| OpenDyslexic | 5.3.1 (Fontsource) | OFL-1.1 | https://github.com/antijingoist/opendyslexic | app (Settings, Look, Font); iOS app (Settings, Text, Font) |

## Docker images

| Component | Version | Licence | Link | Where |
| --- | --- | --- | --- | --- |
| Debian packages |  | see /usr/share/doc/*/copyright in the image | https://www.debian.org/ | engine image (among them ffmpeg, poppler-utils, tesseract-ocr) |
| pip, setuptools, wheel |  | MIT | https://github.com/pypa | engine image |
| nginx |  | BSD-2-Clause | https://nginx.org/ | web UI image |
| Alpine packages |  | see https://pkgs.alpinelinux.org/ | https://alpinelinux.org/ | web UI image |
