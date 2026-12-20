"""The repair of the search index at the start ends in time and is not tried for ever (index_repair.repair_at_start)."""
import json
import os
import shutil
import subprocess
import sys
import time

import pytest

sys.path.insert(0, os.path.dirname(__file__))

from app.core import index_repair, index_space
from app.core.chroma_store import open_chroma
from test_encrypted_backup import world  # noqa: F401  (fixture)
from test_index_check_next_start import N, break_index, close, fill, note

SLOW = "from app.core import index_repair as r; import time; real = r.salvage; " \
       "r.salvage = lambda d: (real(d), open(d + '.rebuilding/half', 'w').write('x'), time.sleep(120)); main(sys.argv[2])"


def start(world, **more):  # noqa: F811
    return index_repair.repair_at_start(world.paths.chroma, say=lambda *a, **k: None, pause=0, **more)["state"]


def tries(world):  # noqa: F811
    with open(note(world), encoding="utf-8") as f:
        n = json.load(f)
    return n["tries"], n["found"]


def database(world):  # noqa: F811
    return os.path.join(world.paths.chroma, "chroma.sqlite3")


def missing_files(path):
    """The files of the saved vectors are damaged, not the database."""
    folder = os.path.dirname(path)
    with open(os.path.join(folder, index_space.index_folders(folder)[0], "header.bin"), "r+b") as f:
        f.truncate(10)


def content(world):  # noqa: F811
    with open(database(world), "rb") as f:
        return sorted(os.listdir(world.paths.chroma)), f.read()


@pytest.fixture()
def slow(monkeypatch):
    """The process of the repair stays in the middle of its work. The list of its time limits."""
    run, calls = subprocess.run, []

    def slowly(args, **k):
        calls.append(k["timeout"])
        assert args[4].endswith("main(sys.argv[2])")
        return run([*args[:4], args[4].replace("main(sys.argv[2])", SLOW), *args[5:]], **k)
    monkeypatch.setattr(index_repair.subprocess, "run", slowly)
    return calls


@pytest.mark.parametrize("damage", [break_index, missing_files])
def test_a_repair_that_takes_too_long_is_stopped_and_tried_twice(world, slow, damage):  # noqa: F811
    fill(world)
    close(world)
    damage(database(world))
    if damage is break_index:
        index_repair.ask_for_check(world.paths.chroma, "test")
    before = content(world)
    for n in (1, 2):
        t = time.monotonic()
        assert start(world, budget=15) == "unfinished"
        assert time.monotonic() - t < 40 and tries(world) == (n, True)
        assert content(world) == before, "the old store is as it was"
        assert not [e for e in os.listdir(world.root) if "rebuil" in e or "damaged-" in e]
    for _ in range(2):
        assert start(world) == "given_up" and tries(world) == (2, True)
    assert len(slow) == 2 and index_repair.beyond_repair(world.paths.chroma)
    if damage is break_index:
        world.client = open_chroma(world.paths.chroma)
        assert world.client.get_collection("live").count() == N


def test_only_the_check_was_cut_off_so_later_damage_is_still_repaired(world, monkeypatch):  # noqa: F811
    """After a restore the check of everything did not end twice. No damage was found, and the starts go on looking."""
    fill(world)
    close(world)
    with open(note(world), "w", encoding="utf-8") as f:
        json.dump({"tries": index_repair.MAX_TRIES, "found": False}, f)
    before = content(world)
    assert start(world) == "given_up" and tries(world) == (2, False) and content(world) == before

    class NoFullCheck:
        """The check of everything would not end this time either."""
        def __init__(self, con):
            self.con = con

        def execute(self, sql, *a):
            assert "integrity_check" not in sql
            return self.con.execute(sql, *a)

        def close(self):
            self.con.close()
    missing_files(database(world))
    real = index_repair._open
    monkeypatch.setattr(index_repair, "_open", lambda d: NoFullCheck(real(d)))
    run, asked = subprocess.run, []

    def without_full_check(args, **k):
        with open(note(world), encoding="utf-8") as f:
            asked.append(json.load(f))
        code = "from app.core import index_repair as r; real = r.problems; " \
               "r.problems = lambda d, quick=False: real(d, quick) if quick or '.rebuil' in d else 1 / 0; main(sys.argv[2])"
        return run([*args[:4], args[4].replace("main(sys.argv[2])", code), *args[5:]], **k)
    monkeypatch.setattr(index_repair.subprocess, "run", without_full_check)
    assert start(world) == "repaired" and not os.path.exists(note(world))
    assert asked[0]["tries"] == 1 and asked[0]["found"] and asked[0]["quick"]
    monkeypatch.undo()
    world.client = open_chroma(world.paths.chroma)
    assert world.client.get_collection("live").count() == N


def test_damage_found_after_a_check_that_was_cut_off_is_given_up_after_two_tries_too(world, monkeypatch):  # noqa: F811
    fill(world)
    close(world)
    with open(note(world), "w", encoding="utf-8") as f:
        json.dump({"tries": index_repair.MAX_TRIES, "found": False}, f)
    missing_files(database(world))

    def late(_dir, seconds):
        raise subprocess.TimeoutExpired("x", seconds)
    seen = answer(monkeypatch, late)
    assert [start(world) for _ in range(4)] == ["unfinished", "unfinished", "given_up", "given_up"]
    assert len(seen) == 2 and tries(world) == (2, True) and index_repair.beyond_repair(world.paths.chroma)


def answer(monkeypatch, do):
    seen = []

    def run(args, **k):
        seen.append(k["timeout"])
        return do(args[-1], k["timeout"])
    monkeypatch.setattr(index_repair.subprocess, "run", run)
    return seen


def test_the_time_counts_from_the_start_of_the_engine(world, monkeypatch):  # noqa: F811
    fill(world)
    close(world)

    def late(_dir, seconds):
        raise subprocess.TimeoutExpired("x", seconds)
    seen = answer(monkeypatch, late)
    index_repair.ask_for_check(world.paths.chroma, "test")
    assert start(world, started=time.monotonic() - 400) == "unfinished" and 70 < seen[0] <= 80
    assert start(world, started=time.monotonic() - 900) == "unfinished" and seen[1] == 1
    assert tries(world)[0] == 2


def test_the_budget_is_below_the_patience_of_the_desktop_app():
    import re
    here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    with open(os.path.join(here, "backend", "app", "main.py"), encoding="utf-8") as f:
        assert "started=_STARTED)" in f.read()
    engine = os.path.join(here, "desktop", "engine.js")
    if os.path.exists(engine):
        with open(engine, encoding="utf-8") as f:
            waits = int(re.search(r"NATIVE_ANSWER_MS = .*\|\| (\d+);", f.read())[1]) / 1000
        assert index_repair.BUDGET <= waits - 120


def test_a_start_that_is_ended_from_outside_counts_too(world, monkeypatch):  # noqa: F811
    fill(world)
    close(world)
    missing_files(database(world))

    def killed(*_a):
        raise SystemExit("ended")
    answer(monkeypatch, killed)
    for n in (1, 2):
        with pytest.raises(SystemExit):
            start(world)
        assert tries(world) == (n, True)
    assert start(world) == "given_up"


def test_a_complete_new_index_is_used_also_when_the_time_is_over(world, monkeypatch):  # noqa: F811
    fill(world)
    close(world)
    index_repair.ask_for_check(world.paths.chroma, "test")
    new = world.paths.chroma + ".rebuilt"

    def between_the_renames(_dir, seconds):
        shutil.copytree(world.paths.chroma, new)
        open(os.path.join(new, index_repair.READY), "w").close()
        os.rename(world.paths.chroma, world.paths.chroma + ".damaged-x")
        raise subprocess.TimeoutExpired("x", seconds, output=b"FOUND\n")
    answer(monkeypatch, between_the_renames)
    assert start(world) == "repaired" and os.path.exists(database(world)) and not os.path.exists(new)
    assert not os.path.exists(note(world))


def test_failures_that_cost_no_time_do_not_count(world, monkeypatch):  # noqa: F811
    from types import SimpleNamespace
    fill(world)
    close(world)
    break_index(database(world))
    index_repair.ask_for_check(world.paths.chroma, "test")
    run = subprocess.run
    answer(monkeypatch, lambda *a: SimpleNamespace(stdout="FOUND\n", stderr="no space", returncode=9))
    for _ in range(4):
        assert start(world) == "failed" and tries(world) == (0, True)
    monkeypatch.setattr(index_repair, "QUICK", 0)
    assert start(world) == "failed" and tries(world) == (1, True)
    monkeypatch.setattr(index_repair.subprocess, "run", run)
    assert start(world) == "repaired" and not os.path.exists(note(world))
