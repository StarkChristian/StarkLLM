"""Do the German and the English voice come with the setup? One switch for the Windows and the macOS package; both
builds run this on the folder of the engine they have just filled:

    python packaging/bundled_voices.py <package>/backend/app

IN_THE_SETUP = False makes the installed app about 126 MB smaller. Nobody loses a voice: since the version that brought this file the app keeps a copy
of both in the data folder (voice_packages.keep_the_voices_of_the_setup), and a new user fetches them with one click.
Before it is switched: the last version with the voices must have been out long enough for people to have started it.

The voices themselves (.onnx) are not in git since 2.11: the build fetches them here, pinned and checked by their
SHA-256 (backend/tools/setup_voices.py), so the package holds the same files as before.
"""
import importlib.util
import pathlib
import sys

IN_THE_SETUP = True
VOICES = ("en_US-mike-medium", "de_DE-thorsten-medium")
ENDINGS = (".onnx", ".onnx.json", ".MODEL_CARD")


def setup_voices():
    here = pathlib.Path(__file__).resolve().parents[1] / "backend" / "tools" / "setup_voices.py"
    spec = importlib.util.spec_from_file_location("setup_voices", here)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def apply(app, keep=IN_THE_SETUP, fill=None):
    """The files that are in the package afterwards. Stops the build when one is missing that should be there.
    fill(app): fetches and checks the voices first (the build passes setup_voices.fill)."""
    if keep and fill:
        fill(str(app))
    files = [pathlib.Path(app) / (voice + ending) for voice in VOICES for ending in ENDINGS]
    missing = [f.name for f in files if not f.is_file()]
    if missing:
        raise SystemExit("the package has no " + ", ".join(missing))
    if not keep:
        for f in files:
            f.unlink()
    return files if keep else []


if __name__ == "__main__":
    print("voices in the setup:", len(apply(sys.argv[1], fill=setup_voices().fill)) // len(ENDINGS))
