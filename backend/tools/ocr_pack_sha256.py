"""Measure the SHA-256 of the OCR language packs that are only downloaded, for app/services/ocr_pack_pins.SHA256.

Each pack is downloaded from the pinned commit (ocr_pack_pins.URL) and used only when its size and git object id match
the pin; then its SHA-256 is printed as a line for the SHA256 table. About 93 MB for all packs together.

    python tools/ocr_pack_sha256.py            # every pinned pack without a SHA-256
    python tools/ocr_pack_sha256.py por rus    # only these
"""
import hashlib
import os
import sys

import requests

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from app.services import ocr_pack_pins as pins  # noqa: E402


def main(codes):
    codes = codes or [c for c in pins.PINS if c not in pins.SHA256]
    bad = 0
    for code in codes:
        size, oid = pins.PINS[code]
        data = requests.get(pins.URL.format(code=code), timeout=120).content
        if len(data) != size or pins.git_object_id(data) != oid:
            print(f"# {code}: NOT the pinned file (size {len(data)}), nothing printed", file=sys.stderr)
            bad += 1
            continue
        print(f'    "{code}": "{hashlib.sha256(data).hexdigest()}",')
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
