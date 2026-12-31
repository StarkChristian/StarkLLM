"""The engine log names no file or folder of the user, also where a line passes on the text of an error.

The text of an OSError ("[Errno 2] No such file or directory: 'C:\\Users\\Kim\\Briefe\\Mahnung.pdf'") and of many
other errors carries the full path. install() makes every log record of the engine's own loggers (app.*) leave such
paths out of its message and of its traceback: a path becomes <path>; a file of the engine's own code in a traceback
keeps its name from app/, backend/ or site-packages/ on (where the error happened is still there)."""
import logging
import re
import traceback

PATH = "<path>"
_START = r"(?:[A-Za-z]:[\\/]|\\\\[^\\/\s'\"]+[\\/]|~[\\/]|/|\.{0,2}[\\/]?data[\\/])"
# a whole quoted path ('...' or "..."), spaces included, as repr() and str(OSError) write it
_QUOTED = re.compile(r"(['\"])(" + _START + r"(?:(?!\1).)*)\1")
# a path that is not quoted: up to the next space
_WINDOWS = re.compile(r"(?<![\w/\\])(?:[A-Za-z]:[\\/]|\\\\[^\\/\s'\"]+[\\/])[^\s'\"<>|]*")
_POSIX = re.compile(r"(?<![\w.:/\\])/(?:home|Users|root|tmp|private|var|mnt|media|Volumes|app/data|kb_data|data|run|srv)"
                    r"/[^\s'\"<>|]*")
_DATA = re.compile(r"(?<![\w/\\.])\.?[\\/]?data[\\/][^\s'\"<>|]*")
_CODE = re.compile(r"(?:.*[\\/])?((?:app|backend|site-packages|lib[\\/]python[\d.]+)[\\/].*\.py)$")


def _one(path: str) -> str:
    code = _CODE.match(path)
    return code.group(1) if code else PATH


def redact(text: str) -> str:
    """The text with every path of a file or folder left out (see the module)."""
    if not text or ("/" not in text and "\\" not in text):
        return text
    text = _QUOTED.sub(lambda m: m.group(1) + _one(m.group(2).replace("\\\\", "\\")) + m.group(1), text)
    for rx in (_WINDOWS, _POSIX, _DATA):
        text = rx.sub(lambda m: m.group(0) if m.group(0) == PATH else _one(m.group(0)), text)
    return text


def _ours(name: str) -> bool:
    return name == "app" or name.startswith("app.") or name == "__main__"


_previous = None


def _record(*args, **kwargs):
    record = _previous(*args, **kwargs)
    if not _ours(record.name):
        return record
    try:
        record.msg, record.args = redact(record.getMessage()), ()
        if record.exc_info and record.exc_info[0] is not None:
            record.exc_text = redact("".join(traceback.format_exception(*record.exc_info)).rstrip("\n"))
    except Exception:   # a log line must never fail because of this
        pass
    return record


def install() -> None:
    """Once per process; again is harmless."""
    global _previous
    if _previous is not None:
        return
    _previous = logging.getLogRecordFactory()
    logging.setLogRecordFactory(_record)
