#!/usr/bin/env python3
"""Are two folders the same: names (byte for byte, so a changed Unicode form counts), kinds, modes, sizes and links?
Used for the signed app and the one that comes out of the zip.

    python3 packaging/macos/compare_trees.py <one> <other>
"""
import os
import stat
import sys


def listing(root):
    out = {}
    for base, dirs, files in os.walk(root):
        for name in dirs + files:
            path = os.path.join(base, name)
            st = os.lstat(path)
            kind = "link" if stat.S_ISLNK(st.st_mode) else "dir" if stat.S_ISDIR(st.st_mode) else "file"
            out[os.fsencode(os.path.relpath(path, root))] = (
                kind, oct(stat.S_IMODE(st.st_mode)) if kind != "link" else "",
                st.st_size if kind == "file" else "", os.readlink(path) if kind == "link" else "")
    return out


def main():
    one, other = (listing(p) for p in sys.argv[1:3])
    if not one or not other:
        sys.exit("one of the folders is empty or missing")
    different = 0
    for name in sorted(set(one) | set(other)):
        if one.get(name) != other.get(name):
            different += 1
            if different <= 60:
                print(f"{ascii(name.decode('utf-8', 'replace'))}: {one.get(name, 'missing')} -> {other.get(name, 'missing')}")
    print(f"{len(one)} entries, {len(other)} entries, {different} different")
    sys.exit(1 if different else 0)


if __name__ == "__main__":
    main()
