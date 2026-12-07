#!/bin/bash
# Tesseract OCR for the macOS engine package: built from pinned sources into one arm64 program that needs nothing but
# macOS itself. Leptonica and libpng are linked statically, so there are no dylibs to relocate and to sign. Only PNG is
# built in: the engine turns every image into a grey bitmap with Pillow before it calls Tesseract
# (backend/app/services/ocr_service.py), and pytesseract hands that over as PNG.
#   packaging/macos/build-tesseract.sh <new output folder>
set -euo pipefail

OUT=${1:?output folder}
[ ! -e "$OUT" ] || { echo "$OUT exists already: name a new folder" >&2; exit 1; }
MIN_MACOS=15.0

LIBPNG_URL=https://github.com/pnggroup/libpng/archive/refs/tags/v1.6.59.tar.gz
LIBPNG_SHA256=2540302a1844ad2b2b501977abecfa850f265f97b78f065a712ab4074a89f5b5
LEPTONICA_URL=https://github.com/DanBloomberg/leptonica/releases/download/1.87.0/leptonica-1.87.0.tar.gz
LEPTONICA_SHA256=c73363397f96eb1295602bf44d708a994ad42046c791bf03ea0505d829bdb6a7
TESSERACT_URL=https://github.com/tesseract-ocr/tesseract/archive/refs/tags/5.5.5.tar.gz
TESSERACT_SHA256=b02cf6f37cfc95be5bf7e4b2d39e51997b1ac41f7beb4e2bd16777bb67561c79
# tessdata_fast, the same commit as the German model of the Windows package (native-engine-package.yml)
TESSDATA=https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/87416418657359cb625c412a48b6e1d6d41c29bd
DEU_SHA256=19d219bbb6672c869d20a9636c6816a81eb9a71796cb93ebe0cb1530e2cdb22d
ENG_SHA256=7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2
OSD_SHA256=9cf5d576fcc47564f11265841e5ca839001e7e6f38ff7f7aacf46d15a96b00ff

# the build folder stays in the temporary folder of the system, which cleans it up
WORK=$(mktemp -d)

get() { # url sha256 file
  curl -fsSL --retry 3 -o "$3" "$1"
  echo "$2  $3" | shasum -a 256 -c -
}

unpack() { # name url sha256
  get "$2" "$3" "$WORK/$1.tar.gz"
  mkdir "$WORK/$1"
  tar -xzf "$WORK/$1.tar.gz" -C "$WORK/$1" --strip-components 1
}

unpack libpng "$LIBPNG_URL" "$LIBPNG_SHA256"
unpack leptonica "$LEPTONICA_URL" "$LEPTONICA_SHA256"
unpack tesseract "$TESSERACT_URL" "$TESSERACT_SHA256"

PREFIX=$WORK/prefix
# nothing of Homebrew or MacPorts may get in: only our own prefix and the macOS SDK are searched
SDK=$(xcrun --sdk macosx --show-sdk-path)
export PKG_CONFIG_LIBDIR=$PREFIX/lib/pkgconfig PKG_CONFIG_PATH=
COMMON=(-DCMAKE_BUILD_TYPE=Release -DCMAKE_OSX_ARCHITECTURES=arm64 "-DCMAKE_OSX_DEPLOYMENT_TARGET=$MIN_MACOS"
  "-DCMAKE_INSTALL_PREFIX=$PREFIX" "-DCMAKE_PREFIX_PATH=$PREFIX" "-DCMAKE_IGNORE_PREFIX_PATH=/opt/homebrew;/usr/local;/opt/local"
  -DBUILD_SHARED_LIBS=OFF -DCMAKE_FIND_FRAMEWORK=NEVER "-DZLIB_ROOT=$SDK/usr")
JOBS=$(sysctl -n hw.ncpu)
build() { # name cmake-options...
  local name=$1
  shift
  cmake -S "$WORK/$name" -B "$WORK/$name-build" "${COMMON[@]}" "$@" >"$WORK/$name.log" 2>&1 || { tail -60 "$WORK/$name.log"; exit 1; }
  cmake --build "$WORK/$name-build" -j "$JOBS" >>"$WORK/$name.log" 2>&1 || { tail -60 "$WORK/$name.log"; exit 1; }
  cmake --install "$WORK/$name-build" >>"$WORK/$name.log" 2>&1 || { tail -60 "$WORK/$name.log"; exit 1; }
  echo "$name built"
}

build libpng -DPNG_SHARED=OFF -DPNG_FRAMEWORK=OFF -DPNG_TESTS=OFF -DPNG_TOOLS=OFF
build leptonica -DENABLE_ZLIB=ON -DENABLE_PNG=ON -DENABLE_GIF=OFF -DENABLE_JPEG=OFF -DENABLE_TIFF=OFF -DENABLE_WEBP=OFF \
  -DENABLE_OPENJPEG=OFF -DBUILD_PROG=OFF -DSW_BUILD=OFF
build tesseract -DSW_BUILD=OFF -DBUILD_TRAINING_TOOLS=OFF -DBUILD_TESTS=OFF -DDISABLE_CURL=ON -DDISABLE_ARCHIVE=ON \
  -DDISABLE_TIFF=ON -DGRAPHICS_DISABLED=ON -DOPENMP_BUILD=OFF -DENABLE_NATIVE=OFF -DINSTALL_CONFIGS=ON

mkdir -p "$OUT/tessdata" "$OUT/doc"
cp "$PREFIX/bin/tesseract" "$OUT/tesseract"
strip -x "$OUT/tesseract"
cp -R "$WORK/tesseract/tessdata/configs" "$OUT/tessdata/"
cp "$WORK/tesseract/tessdata/pdf.ttf" "$OUT/tessdata/"
get "$TESSDATA/deu.traineddata" "$DEU_SHA256" "$OUT/tessdata/deu.traineddata"
get "$TESSDATA/eng.traineddata" "$ENG_SHA256" "$OUT/tessdata/eng.traineddata"
get "$TESSDATA/osd.traineddata" "$OSD_SHA256" "$OUT/tessdata/osd.traineddata"
cp "$WORK/tesseract/LICENSE" "$WORK/tesseract/AUTHORS" "$OUT/doc/"
cp "$WORK/leptonica/leptonica-license.txt" "$OUT/doc/leptonica-license.txt"
cp "$WORK/libpng/LICENSE" "$OUT/doc/libpng-license.txt"

# a program from the linker is ad-hoc signed already; strip changed it, so it is signed again
codesign --force --sign - "$OUT/tesseract"
others=$(otool -L "$OUT/tesseract" | tail -n +2 | awk '{print $1}' | grep -vE '^(/usr/lib/|/System/Library/)' || true)
if [ -n "$others" ]; then
  echo "tesseract needs more than macOS: $others" >&2
  exit 1
fi
"$OUT/tesseract" --version
