"""The DLLs the Windows engine package needs, and whether it carries them (#620).

2.8.1 on a clean Windows (Windows Sandbox): "ImportError: DLL load failed while importing chromadb_rust_bindings". The
.pyd imports MSVCP140.dll, the C++ library of the Microsoft Visual C++ runtime. The embeddable Python brings only
vcruntime140.dll and vcruntime140_1.dll; a PC that never installed the Visual C++ Redistributable has no MSVCP140.dll,
while every build PC (and GitHub's runners) has it in System32, so no test there saw it.

This script reads the import tables of every .exe, .dll and .pyd of the package (no Windows tool needed) and

  --copy-from DIR   copies each Visual C++ runtime DLL that a file of the package imports and that the package does not
                    carry into runtime\\ (the folder of python.exe, which Windows searches for every extension module),
                    from DIR (the build PC's System32: the files of the installed redistributable). Microsoft allows
                    these files to be shipped with an application (Visual C++ Redistributable, "Redistributable Code").
  (always)          fails when a file imports a DLL that is neither in the package nor part of Windows itself, or a
                    Visual C++ runtime DLL that is not where Windows looks for it (runtime\\ or the file's own folder).

python .github/scripts/engine-dlls.py <package folder> [--copy-from C:\\Windows\\System32]
"""
import os
import shutil
import struct
import sys

# The Visual C++ runtime: never part of Windows itself, even where a PC has it in System32
VC_RUNTIME = ("msvcp140", "vcruntime140", "concrt140", "vcomp140", "vccorlib140", "mfc140", "vcamp140", "vcruntime140_threads")
# Windows itself (always there): checked against the build PC's System32, except the Visual C++ runtime above
API_SETS = ("api-ms-win-", "ext-ms-")
BINARIES = (".exe", ".dll", ".pyd")


def is_vc(name: str) -> bool:
    return name.lower().split(".")[0].startswith(VC_RUNTIME)


def imports(path: str) -> list:
    """The DLL names in the import and delay-import tables of a PE file ([] for anything else)."""
    with open(path, "rb") as f:
        data = f.read()
    if data[:2] != b"MZ":
        return []
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe:pe + 4] != b"PE\0\0":
        return []
    nsec = struct.unpack_from("<H", data, pe + 6)[0]
    optsz = struct.unpack_from("<H", data, pe + 20)[0]
    opt = pe + 24
    dd = opt + (112 if struct.unpack_from("<H", data, opt)[0] == 0x20B else 96)
    secs = [struct.unpack_from("<8sIIII", data, opt + optsz + i * 40) for i in range(nsec)]

    def off(rva):
        for _name, vsize, va, rsize, raw in secs:
            if va <= rva < va + max(vsize, rsize):
                return rva - va + raw
        return None

    out = []
    for index, size, name_at in ((1, 20, 12), (13, 32, 4)):
        rva = struct.unpack_from("<I", data, dd + index * 8)[0]
        o = off(rva) if rva else None
        while o is not None and o + size <= len(data):
            name_rva = struct.unpack_from("<I", data, o + name_at)[0]
            if not name_rva:
                break
            n = off(name_rva)
            if n is None:
                break
            out.append(data[n:data.index(b"\0", n)].decode("ascii", "replace"))
            o += size
    return out


def scan(root: str):
    """{lower-case file name: [folders that have it]} and [(file, [imports])] for the package."""
    have, files = {}, []
    for base, _dirs, names in os.walk(root):
        for name in names:
            have.setdefault(name.lower(), []).append(base)
            if name.lower().endswith(BINARIES):
                files.append(os.path.join(base, name))
    return have, [(f, imports(f)) for f in files]


def problems(root: str, system: str) -> tuple:
    runtime = os.path.join(root, "runtime")
    have, files = scan(root)
    windows = {n.lower() for n in os.listdir(system)} if os.path.isdir(system) else set()
    missing, misplaced = {}, {}
    for path, names in files:
        here = os.path.dirname(path)
        for name in names:
            low = name.lower()
            if low.startswith(API_SETS):
                continue
            if is_vc(low):
                where = have.get(low, [])
                # delvewheel (numpy, ...) ships its own copies with a hash in the name in <name>.libs and adds that
                # folder to the DLL search path when the package is imported
                if not any(os.path.samefile(d, runtime) or os.path.samefile(d, here) or d.lower().endswith(".libs")
                           for d in where):
                    (misplaced if where else missing).setdefault(low, []).append(os.path.relpath(path, root))
            elif low not in have and low not in windows:
                missing.setdefault(low, []).append(os.path.relpath(path, root))
    return missing, misplaced


def main(argv) -> int:
    if not argv or argv[0].startswith("-"):
        print(__doc__)
        return 2
    root = os.path.abspath(argv[0])
    system = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32")
    if "--copy-from" in argv:
        source = argv[argv.index("--copy-from") + 1]
        missing, _ = problems(root, system)
        for name in sorted(n for n in missing if is_vc(n)):
            src = os.path.join(source, name)
            if not os.path.isfile(src):
                print(f"{name} is needed but not in {source}")
                return 1
            shutil.copy2(src, os.path.join(root, "runtime", name))
            print(f"copied {name} into runtime\\ (needed by {', '.join(missing[name][:3])})")
    missing, misplaced = problems(root, system)
    for name, users in sorted(missing.items()):
        print(f"MISSING {name}: imported by {', '.join(users[:5])}")
    for name, users in sorted(misplaced.items()):
        print(f"NOT FOUND BY WINDOWS {name} (not in runtime\\ or next to): {', '.join(users[:5])}")
    if missing or misplaced:
        return 1
    print("every DLL the package's program files import is in the package or part of Windows")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
