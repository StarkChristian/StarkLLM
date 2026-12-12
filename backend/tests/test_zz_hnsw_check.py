"""Temporary diagnosis: are the persisted HNSW files consistent whenever the engine is released (closed)?"""
import os
import struct

import numpy as np
import pytest

from app.core import chroma_store

HEADER = struct.Struct("<i6QiI3QdQ")
FOUND = []
CHECKED = []


def check(folder):
    """Problems of the persisted HNSW index in `folder` (empty: consistent)."""
    try:
        raw = open(os.path.join(folder, "header.bin"), "rb").read(HEADER.size)
    except OSError:
        return []
    if len(raw) != HEADER.size:
        return ["short header"]
    (version, off0, max_el, count, size_el, label_off, off_data, maxlevel, ep, maxM, maxM0, M, mult, efc) = HEADER.unpack(raw)
    if version != 1 or count == 0:
        return []
    CHECKED.append(count)
    out = []
    d0 = np.fromfile(os.path.join(folder, "data_level0.bin"), dtype=np.uint8)
    if d0.size < count * size_el:
        out.append(f"data_level0 short {d0.size} < {count * size_el}")
        return out
    rows = d0[: count * size_el].reshape(count, size_el)
    lists = rows[:, off0: off0 + 4 + 4 * maxM0].copy().view(np.uint32)
    cnt = lists[:, 0] & 0xFFFF
    if (cnt > maxM0).any():
        out.append(f"level0 count > maxM0 at {np.nonzero(cnt > maxM0)[0][:5].tolist()}")
    ids = lists[:, 1:]
    used = np.arange(maxM0)[None, :] < cnt[:, None]
    bad = used & (ids >= count)
    if bad.any():
        out.append(f"level0 neighbour id out of range: {int(bad.sum())} (first rows {np.nonzero(bad.any(1))[0][:5].tolist()})")
    ll = open(os.path.join(folder, "link_lists.bin"), "rb").read()
    per = maxM * 4 + 4
    levels = np.zeros(count, dtype=np.int64)
    upper = {}
    pos = 0
    for i in range(count):
        if pos + 4 > len(ll):
            out.append(f"link_lists.bin ends at element {i} of {count}")
            return out
        size = struct.unpack_from("<I", ll, pos)[0]
        pos += 4
        if size:
            if size % per or pos + size > len(ll):
                out.append(f"link list of {i}: size {size} (per level {per}, file left {len(ll) - pos})")
                return out
            levels[i] = size // per
            upper[i] = ll[pos: pos + size]
            pos += size
    for i, blob in upper.items():
        for lev in range(levels[i]):
            n = struct.unpack_from("<I", blob, lev * per)[0] & 0xFFFF
            if n > maxM:
                out.append(f"element {i} level {lev + 1}: count {n} > maxM")
                continue
            for k in range(n):
                nb = struct.unpack_from("<I", blob, lev * per + 4 + 4 * k)[0]
                if nb >= count:
                    out.append(f"element {i} level {lev + 1}: neighbour {nb} >= {count}")
                elif levels[nb] < lev + 1:
                    out.append(f"element {i} level {lev + 1}: neighbour {nb} has only level {levels[nb]}")
    if ep >= count or levels[ep] != maxlevel:
        out.append(f"entry point {ep} level {levels[ep] if ep < count else '?'} != maxlevel {maxlevel}")
    return out[:10]


def check_store(path, when):
    for entry in os.scandir(path):
        if entry.is_dir() and len(entry.name) == 36:
            problems = check(entry.path)
            if problems:
                FOUND.append((when, entry.name, problems))
                print(f"\nHNSW-CHECK {when} {entry.name}: {problems}", flush=True)


@pytest.fixture(autouse=True)
def watch_releases(monkeypatch):
    original = chroma_store.remove_orphan_folders

    def checked(chroma_dir, con):
        check_store(chroma_dir, "release")
        return original(chroma_dir, con)
    monkeypatch.setattr(chroma_store, "remove_orphan_folders", checked)
    yield


from test_index_space import (service, store, test_deleted_passages_do_not_make_the_index_file_grow,  # noqa
                                    _vectors)


def test_report():
    print(f"\nHNSW-CHECK-SUMMARY {len(FOUND)} inconsistent states; {len(CHECKED)} checks of persisted indexes, largest {max(CHECKED, default=0)}", flush=True)
