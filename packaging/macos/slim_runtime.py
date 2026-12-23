"""Takes out of the engine's Python what the engine never loads (used by build-engine.sh on a runtime it just unpacked):
the same packages as in the Windows package (native-engine-package.yml says why each), and the parts of Python that
only serve developers. The licences (*.dist-info) stay.

    python3 slim_runtime.py <package>/runtime
"""
import pathlib
import shutil
import sys

PACKAGES = ("kubernetes", "piper_tts/hebrew", "pandas/tests", "numpy/tests", "chromadb/test")  # must be there
INSTALLERS = ("pip", "pip-*.dist-info", "setuptools", "setuptools-*.dist-info", "_distutils_hack", "distutils-precedence.pth", "bin")
STDLIB = ("test", "idlelib", "tkinter", "turtledemo", "ensurepip", "lib2to3", "config-3.11-darwin", "lib-dynload/_tkinter*.so", "lib-dynload/_test*.so")
OTHER = ("include", "share", "lib/pkgconfig", "lib/tcl*", "lib/tk*", "lib/itcl*", "lib/thread*", "lib/libtcl*", "lib/libtk*")


def drop(path):
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)


def main():
    runtime = pathlib.Path(sys.argv[1]).resolve()
    lib = runtime / "lib" / "python3.11"
    packages = lib / "site-packages"
    if runtime.name != "runtime" or not packages.is_dir():
        sys.exit(f"{runtime} is not the runtime folder of an engine package")
    for name in PACKAGES:
        if not (packages / name).is_dir():
            sys.exit(f"expected {name} in the package (did a new version move it? check before removing anything else)")
        drop(packages / name)
    for folder, patterns in ((packages, INSTALLERS), (lib, STDLIB), (runtime, OTHER)):
        for pattern in patterns:
            for path in list(folder.glob(pattern)):
                drop(path)
    # only the interpreter itself: the scripts (uvicorn, pip ...) name the build folder and are not used
    for path in list((runtime / "bin").iterdir()):
        if path.name not in ("python3", "python3.11"):
            drop(path)
    for path in list(runtime.rglob("__pycache__")):
        drop(path)


if __name__ == "__main__":
    main()
