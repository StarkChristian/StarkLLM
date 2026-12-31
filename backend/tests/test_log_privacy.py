"""The text of an error names no file or folder of the user in the engine log (app/core/log_privacy.py); the AST test of
test_logs_name_no_files.py cannot see what an exception carries."""
import io
import logging
import os

from app.core import log_privacy
from app.core.log_privacy import redact

WIN = r"C:\Users\Kim Meyer\Documents\Briefe 2026\Mahnung Finanzamt.pdf"


def _logged(logger_name: str, make):
    log_privacy.install()
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
    logger = logging.getLogger(logger_name)
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    try:
        make(logger)
    finally:
        logger.removeHandler(handler)
    return stream.getvalue()


def test_an_os_error_with_a_windows_path_is_logged_without_it():
    def make(log):
        try:
            open(WIN.replace("C:\\", os.path.abspath(os.sep) if os.name != "nt" else "C:\\"), "rb")
        except OSError as e:
            log.warning(f"Could not read document 42: {e}")
            log.error("Saving failed: %s", e, exc_info=True)
    out = _logged("app.services.test_privacy", make)
    assert "Mahnung" not in out and "Kim" not in out and "Briefe" not in out
    assert "Could not read document 42: [Errno 2]" in out and "<path>" in out
    assert "Traceback" in out and "test_log_privacy.py" in out, "the place in the code is still there"


def test_paths_in_every_form_are_left_out():
    cases = {
        f"[Errno 13] Permission denied: '{WIN}'": "[Errno 13] Permission denied: '<path>'",
        "[WinError 32] used by another process: 'C:\\\\Users\\\\kim\\\\AppData\\\\Roaming\\\\StarkLLM\\\\data\\\\x.db'":
            "[WinError 32] used by another process: '<path>'",
        "No such file: /home/kim/Briefe/Mahnung.pdf (gone)": "No such file: <path> (gone)",
        "kb folder /Users/kim/Documents/StarkLLM Knowledge Base missing": "kb folder <path> Knowledge Base missing",
        r"share \\nas\briefe\steuer.pdf failed": "share <path> failed",
        "copy data/uploads/9f3a.pdf failed": "copy <path> failed",
        '"/kb_data/Steuer/2026.pdf" not found': '"<path>" not found',
    }
    for given, expected in cases.items():
        assert redact(given) == expected, given


def test_what_is_not_a_users_path_stays():
    for text in ("GET http://127.0.0.1:8000/api/v1/documents/42 200", "document 42, page 3/7, 12,50 EUR",
                 "model qwen2.5:7b answered in 1.2 s", "ratio 3/4 and/or later", "a .pdf file"):
        assert redact(text) == text
    tb = r'File "C:\Program Files\StarkLLM\resources\engine\backend\app\services\kb_service.py", line 178'
    assert redact(tb) == r'File "app\services\kb_service.py", line 178'
    assert redact('File "/app/app/api/documents.py", line 403') == 'File "app/api/documents.py", line 403'


def test_other_loggers_are_left_as_they_are():
    out = _logged("uvicorn.test_privacy", lambda log: log.info("%s %s", "GET", "/home/kim/x.pdf"))
    assert "/home/kim/x.pdf" in out, "uvicorn's records keep their args (main.py _PathOnly reads them)"


def test_the_engine_installs_it_in_both_starts():
    backend = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for name in ("app/main.py", "serve_native.py"):
        with open(os.path.join(backend, name), encoding="utf-8") as f:
            assert "log_privacy.install()" in f.read(), name
