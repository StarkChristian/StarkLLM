"""onnxruntime (search reranker, read-aloud, speech to text, embeddings) can report events to its maker. StarkLLM never
allows that: the variable is set before the library starts (it is native code, which the network layer of the engine does
not see), and its own switch is turned off as well. The pinned version in requirements.txt has no uploader at all; this
is for the day it changes. Not setdefault: no outer setting may turn it on."""
import os

VARIABLE = "ORT_DISABLE_TELEMETRY"
os.environ[VARIABLE] = "1"


def quiet() -> None:
    """Import onnxruntime with its events off. Call it before a library that uses onnxruntime is imported."""
    os.environ[VARIABLE] = "1"
    try:
        import onnxruntime
        onnxruntime.disable_telemetry_events()
    except Exception:      # not installed, or the library cannot load: the caller finds out by itself
        pass


# the same for a module, or a .py file, run in a Python of its own ("-c" CODE module arguments ...)
RUN_QUIET = ("import os, runpy, sys; os.environ['ORT_DISABLE_TELEMETRY'] = '1'; import onnxruntime; "
             "onnxruntime.disable_telemetry_events(); module = sys.argv.pop(1); "
             # the text comes as UTF-8; Windows would read it in its own character set
             "sys.stdin and sys.stdin.reconfigure(encoding='utf-8'); "
             "runpy.run_path(module, run_name='__main__') if module.endswith('.py') else "
             "runpy.run_module(module, run_name='__main__', alter_sys=True)")
