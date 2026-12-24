"""A workspace opened for the first time while a backup runs: opening it makes its collection in the search index. The
backup counts the collections to test the copy later; counted at the start, the copy taken a moment later had one more,
and the restore test threw the good backup away ("different content than when it was saved")."""
import os

from app.core import index_space
from app.services import backup_service as bk
from app.services import protection_migration as mig
from test_secure_index_migration import LIGHT, PASS, env, fill_chroma, make_world  # noqa: F401  (fixture and helpers)


def test_a_workspace_opened_during_the_backup_does_not_spoil_it(env, monkeypatch):
    fill_chroma(env)
    paths = make_world(env)
    real = index_space.snapshot

    def opened_meanwhile(*args, **kwargs):                    # the person opens a new workspace while the backup runs
        env.chroma.get_or_create_collection("user_1_workspace_2")
        return real(*args, **kwargs)
    monkeypatch.setattr(index_space, "snapshot", opened_meanwhile)

    out = str(env.tmp / "b.starkbackup")
    report = bk.create_and_test(out, PASS, paths=paths, chroma_client=env.chroma, kdf=LIGHT)
    assert report["ok"] and os.path.exists(out)
    assert report["collections"] == 3                         # the two from before and the new one, as in the copy


def test_a_workspace_opened_during_the_backup_of_the_encrypted_index(env, monkeypatch):
    fill_chroma(env)
    mig.run_vectors(env.targets, True)                        # the search index is the encrypted one
    paths = make_world(env)
    real = bk._sqlite_snapshot

    def opened_meanwhile(src, dst):
        if os.path.basename(dst) == "index.db":
            env.secure.get_or_create_collection("user_1_workspace_2")
        return real(src, dst)
    monkeypatch.setattr(bk, "_sqlite_snapshot", opened_meanwhile)

    out = str(env.tmp / "s.starkbackup")
    report = bk.create_and_test(out, PASS, paths=paths, chroma_client=env.chroma, secure_client=env.secure, kdf=LIGHT)
    assert report["ok"] and report["protected"] and os.path.exists(out)
