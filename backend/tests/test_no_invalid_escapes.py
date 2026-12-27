"""Every Python file of the engine compiles without a SyntaxWarning. An invalid escape sequence in a normal string
("\\s", "\\;") is only a warning today; a later Python version makes it an error, and the engine would not start."""
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_no_python_file_has_an_invalid_escape_sequence():
    bad = []
    for path in sorted([*ROOT.glob("app/**/*.py"), *ROOT.glob("tests/**/*.py"), *ROOT.glob("scenarios/**/*.py")]):
        with warnings.catch_warnings():
            warnings.simplefilter("error", SyntaxWarning)
            try:
                compile(path.read_text(encoding="utf-8"), str(path), "exec")
            except SyntaxError as e:     # a SyntaxWarning raised as an error arrives as SyntaxError
                bad.append(f"{path.relative_to(ROOT)}:{e.lineno}: {e.msg}")
    assert not bad, "\n".join(bad)
