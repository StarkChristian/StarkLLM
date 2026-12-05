"""A backup from somebody else cannot name files outside the folder of documents."""
import os
import sqlite3

import pytest

from app.core.config import settings
from app.services import backup_service as bk

UP = settings.UPLOAD_DIR
ABS = os.path.abspath(UP)


@pytest.mark.parametrize("stored, want", [
    (os.path.join(UP, "ab12_letter.pdf"), None), (os.path.join(ABS, "meetings", "ab.webm"), None), (os.path.join(ABS, "ab12_x.txt"), None),
    ("/etc/passwd", os.path.join(UP, "passwd")), (UP + "/../secret.db", os.path.join(UP, "secret.db")), (UP + "/a/../../x", os.path.join(UP, "x")), ("../x", os.path.join(UP, "x")),
    ("C:\\Users\\anna\\secret.txt", os.path.join(UP, "secret.txt")), ("\\\\invented.invalid\\s\\x", os.path.join(UP, "x")), (UP + "/x:stream", os.path.join(UP, "x_stream")), (UP + "2/x", os.path.join(UP, "x")),
    (UP + "//etc/passwd", os.path.join(UP, "passwd")), ("", os.path.join(UP, "missing")), ("C:\\old\\data\\uploads\\meetings\\r.webm", os.path.join(ABS, "meetings", "r.webm")),
])
def test_a_stored_path_stays_in_the_folder_of_documents(stored, want):
    got = bk._inside_uploads(stored)
    assert got == (stored if want is None else want)
    assert os.path.abspath(got).startswith(ABS + os.sep)


def test_the_database_of_a_backup_is_made_safe_before_it_is_used(tmp_path):
    p = str(tmp_path / "x.db")
    con = sqlite3.connect(p)
    con.execute("CREATE TABLE documents (id INTEGER PRIMARY KEY, filepath TEXT)")
    con.execute("CREATE TABLE meeting_recordings (id INTEGER PRIMARY KEY, audio_path TEXT)")
    secret = tmp_path / "secret.txt"
    secret.write_text("secret")
    con.executemany("INSERT INTO documents (filepath) VALUES (?)", [(str(secret),), (os.path.join(UP, "a.txt"),), (None,)])
    con.execute("INSERT INTO meeting_recordings (audio_path) VALUES (?)", (str(secret),))
    con.commit()
    con.close()
    assert bk.keep_files_inside(p) == 2 and bk.keep_files_inside(p) == 0
    con = sqlite3.connect(p)
    assert [r[0] for r in con.execute("SELECT filepath FROM documents ORDER BY id")] == [os.path.join(UP, "secret.txt"), os.path.join(UP, "a.txt"), None]
    con.close()


def test_both_ways_of_restoring_do_it():
    import inspect
    from app.api import system
    assert "keep_files_inside" in inspect.getsource(bk.stage_restore) and "keep_files_inside" in inspect.getsource(system.restore_system)
