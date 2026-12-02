"""No text of a request makes the engine look at another computer (a Windows network path signs in there)."""
import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi import HTTPException

from app.api import knowledge_base as kb
from app.core.local_paths import may_look_at, names_other_place

BACKEND = Path(__file__).resolve().parents[1]
OTHER = [r"\\invented.invalid\s\x", "//invented.invalid/s/x", r"\/invented.invalid\s", r"/\invented.invalid/s", r"\\?\UNC\invented.invalid\s", r"\\.\pipe\x", r"\??\UNC\invented.invalid\s", "  \\\\invented.invalid\\s", "a\x00b"]
HERE = ["/kb_data/letters", r"C:\Users\anna\Letters", "letters/2026", r"\letters", "", "a//b", r"a\\b"]


def test_a_network_path_is_known_by_its_text():
    assert [p for p in OTHER if not names_other_place(p)] == []
    assert [p for p in HERE if names_other_place(p)] == []


def test_a_folder_on_a_file_server_that_the_pc_is_set_up_with_stays_possible():
    roots = [r"\\server\home\anna\Documents\KB", ""]
    assert may_look_at(r"\\server\home\anna\Documents\KB", roots) and may_look_at("//SERVER/home/anna/documents/kb/letters", roots)
    for p in (r"\\server\home\anna\Documents\KB2", r"\\server\home\anna\Documents\KB\..\..\x", r"\\other\home\anna\Documents\KB", r"\\server", "\\\\server\\home\\anna\\Documents\\KB\x00"):
        assert not may_look_at(p, roots), p


@pytest.mark.parametrize("path", OTHER)
def test_the_knowledge_base_does_not_look_at_it(path, monkeypatch):
    seen = []
    monkeypatch.setattr(kb.os.path, "realpath", lambda p, *a, **k: seen.append(p) or str(p))
    monkeypatch.setattr(kb.Path, "resolve", lambda self, *a, **k: seen.append(str(self)) or self)
    with pytest.raises(HTTPException) as e:
        kb._assert_safe_path(path)
    assert e.value.status_code == 403 and seen == []
    with pytest.raises(HTTPException) as e:
        kb.register_folder(kb.FolderCreate(folder_path=path, folder_name="x"), db=None, current_user=None)
    assert e.value.status_code in (403, 422) and seen == []


SCRIPT = r"""
import os, sys
root = sys.argv[1]
os.environ["STARKLLM_STATIC_DIR"] = root
from fastapi.testclient import TestClient
from app.main import app
seen = []
for mod, name in ((os, "stat"), (os, "lstat"), (os, "open"), (os, "readlink"), (os.path, "realpath"), (os.path, "isfile"), (os.path, "exists")):
    real = getattr(mod, name)
    def spy(p, *a, _real=real, **k):
        seen.append(os.fspath(p) if not isinstance(p, int) else "")
        return _real(p, *a, **k)
    setattr(mod, name, spy)
import builtins
real_open = builtins.open
builtins.open = lambda p, *a, **k: (seen.append(str(p)), real_open(p, *a, **k))[1]
c = TestClient(app, base_url="http://127.0.0.1")
assert c.get("/assets/app.js").text == "js" and "immutable" in c.get("/assets/app.js").headers["cache-control"]
assert c.get("/logo.svg").text == "logo" and c.get("/").text == "index" and c.get("/settings/account").text == "index"
seen.clear()
for p in ("/%5C%5Cinvented.invalid%5Cs%5Cx.js", "///invented.invalid/s/x.js", "//invented.invalid/s", "/C%3A/x", "/C:/Windows/win.ini", "/%2e%2e/secret.txt", "/..%2fsecret.txt", "/assets/..%5C..%5Csecret.txt", "/assets/%2e%2e/%2e%2e/secret.txt", "/link.txt", "/%00", "/%5C%5C%3F%5CUNC%5Cinvented.invalid%5Cs"):
    r = c.get("http://127.0.0.1" + p)
    assert r.status_code in (200, 400, 404) and (r.status_code != 200 or r.text == "index"), (p, r.status_code, r.text[:50])
# on Windows the folder of the web UI itself is on a drive: its own files are no other place
own = os.path.normcase(os.path.abspath(root))
bad = [x for x in seen if "invented" in x or "secret" in x or "win.ini" in x or (x.lower().startswith("c:") and not os.path.normcase(os.path.abspath(x)).startswith(own))]
assert not bad, bad
print("ok")
"""


def test_the_web_ui_gives_its_own_files_and_looks_at_nothing_else(tmp_path):
    root = tmp_path / "ui"
    (root / "assets").mkdir(parents=True)
    (root / "index.html").write_text("index")
    (root / "logo.svg").write_text("logo")
    (root / "assets" / "app.js").write_text("js")
    (tmp_path / "secret.txt").write_text("secret")
    os.symlink(tmp_path / "secret.txt", root / "link.txt")
    env = {**os.environ, "PYTHONPATH": str(BACKEND) + os.pathsep + os.environ.get("PYTHONPATH", ""), "SECRET_KEY": "a" * 64}
    (tmp_path / "data").mkdir()
    r = subprocess.run([sys.executable, "-c", SCRIPT, str(root)], env=env, cwd=tmp_path, capture_output=True, text=True, timeout=180)
    assert r.stdout.strip().endswith("ok"), r.stdout[-500:] + r.stderr[-2500:]
