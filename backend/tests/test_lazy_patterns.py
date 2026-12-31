"""The large patterns of the scam checks are compiled on first use, not when the engine imports them (app/core/lazy_re.py):
compiling them at import took about 3.5 s of every engine start."""
import os
import re
import subprocess
import sys
import textwrap

from app.core import lazy_re

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _fresh(code: str) -> str:
    """Runs code in a new Python (nothing imported yet) and returns what it printed."""
    out = subprocess.run([sys.executable, "-c", textwrap.dedent(code)], cwd=BACKEND, capture_output=True, text=True,
                         timeout=300, env={**os.environ, "PYTHONPATH": BACKEND + os.pathsep + os.environ.get("PYTHONPATH", "")})
    assert out.returncode == 0, out.stderr[-2000:]
    return out.stdout.strip()


def test_importing_the_scam_checks_compiles_no_large_pattern():
    largest = _fresh("""
        import re
        sizes = [0]
        real = re.compile
        def counted(p, flags=0):
            sizes.append(len(p) if isinstance(p, (str, bytes)) else 0)
            return real(p, flags)
        re.compile = counted
        import app.services.document_checks, app.services.scam_kinds
        print(max(sizes))
    """)
    assert int(largest) < 20000, f"a pattern of {largest} characters is compiled at import"


def test_a_lazy_pattern_finds_what_the_compiled_pattern_finds():
    from app.services import document_checks, scam_kinds
    lazy = [v for v in vars(document_checks).values() if isinstance(v, lazy_re.LazyPattern)]
    lazy += list(scam_kinds.RX.values()) + [scam_kinds.SECRET_REQUEST, scam_kinds.CARD_SECRET]
    assert len(lazy) > 40
    text = ("Bitte zahlen Sie sofort mit Amazon-Gutscheinen, sonst droht die Verhaftung. Send the iTunes card code "
            "and your PIN today. https://ptt-kargo.top/odeme Ihr Paket wird zurückgehalten.")
    for p in lazy:
        real = re.compile(p.pattern, p.compiled().flags)
        assert [m.span() for m in p.finditer(text)] == [m.span() for m in real.finditer(text)]
        assert bool(p.search(text)) == bool(real.search(text))


def test_warm_compiles_every_waiting_pattern_and_the_engine_starts_it():
    p = lazy_re.compile(r"\bnot compiled yet\b", re.IGNORECASE)
    assert not p.is_compiled and lazy_re.waiting() >= 1
    lazy_re.warm_in_background(delay=0).join(timeout=120)
    assert p.is_compiled and lazy_re.waiting() == 0
    assert p.search("It was NOT COMPILED YET.").group(0) == "NOT COMPILED YET"
    with open(os.path.join(BACKEND, "app", "main.py"), encoding="utf-8") as f:
        assert "lazy_re.warm_in_background()" in f.read()


def test_pattern_text_is_there_without_compiling():
    p = lazy_re.compile("a|b")
    joined = re.compile(p.pattern + "|c")
    assert not p.is_compiled and joined.findall("abc") == ["a", "b", "c"]
