"""An Obsidian vault as a knowledge source: notes read where they are, [[links]] and #tags as metadata; an answer saved
as a new note or added to today's daily note, and nothing outside the chosen folder ever touched."""
import json
import os
from datetime import date, datetime

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.api import note_vaults as api
from app.core.config import settings
from app.db import models
from app.db.session import Base
from app.services import kb_service as kbs
from app.services import note_vaults as nv
from app.services.note_vaults import ObsidianVault, VaultPathError, moment_format, safe_title

NOW = datetime(2026, 12, 6, 9, 30)


@pytest.fixture
def vault(tmp_path):
    root = tmp_path / "Vault"
    (root / ".obsidian").mkdir(parents=True)
    (root / "Projects").mkdir()
    (root / "Projects" / "Plan.md").write_text("# Plan\nSee [[Taxes]].", encoding="utf-8")
    return root


def files_of(folder):
    return sorted(str(p.relative_to(folder)) for p in folder.rglob("*") if p.is_file())


# ----- reading -----

def test_links_and_tags_of_a_note():
    text = ("---\ntags: [project, home/kitchen]\naliases:\n  - The plan\n---\n# Heading\n"
            "See [[Tax 2025|taxes]], ![[scan.png]] and [[Notes#Part]] again [[tax 2025]]. #urgent #2024 #\u0633\u0641\u0631\n"
            "`#inline [[NotALink]]`\n```\n#fenced [[NoLink]]\n```\nhttp://x.example/#frag (#paren)\n")
    note = ObsidianVault.parse(text, "Plan.md")
    assert note.title == "Plan"
    assert note.links == ["Tax 2025", "scan.png", "Notes"]
    assert note.tags == ["project", "home/kitchen", "urgent", "\u0633\u0641\u0631", "paren"]
    assert note.aliases == ["The plan"]
    meta = note.metadata()
    assert meta["note_tags"] == "#project #home/kitchen #urgent #\u0633\u0641\u0631 #paren"
    assert meta["note_links"] == "Tax 2025, scan.png, Notes"
    assert all(isinstance(v, str) for v in meta.values())


def test_tags_as_a_dash_list_in_front_matter():
    note = ObsidianVault.parse("---\ntags:\n  - a\n  - '#b'\n---\ntext", "x.md")
    assert note.tags == ["a", "b"]


def test_knowledge_base_takes_only_the_notes_of_a_vault_and_keeps_links_and_tags(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path}/t.db")
    Base.metadata.create_all(bind=engine)
    db = sessionmaker(bind=engine)()
    user = models.User(username="a", hashed_password="x")
    db.add(user)
    db.commit()
    plain = models.KnowledgeBaseFolder(user_id=user.id, folder_path=str(tmp_path), folder_name="p", is_active=1)
    vaultf = models.KnowledgeBaseFolder(user_id=user.id, folder_path=str(tmp_path), folder_name="v", is_active=1)
    db.add_all([plain, vaultf])
    db.commit()
    db.add(models.NoteVault(user_id=user.id, kb_folder_id=vaultf.id, kind="obsidian"))
    db.commit()
    assert kbs.folder_extensions(db, vaultf.id) == {".md"}
    assert ".pdf" in kbs.folder_extensions(db, plain.id)
    meta = kbs.note_metadata(db, vaultf.id, "Plan.md", "[[Taxes]] #home")
    assert meta == {"note_kind": "obsidian", "note_title": "Plan", "note_links": "Taxes", "note_tags": "#home"}
    assert kbs.note_metadata(db, plain.id, "Plan.md", "[[Taxes]] #home") == {}
    db.close()


# ----- paths: only notes inside the vault -----

@pytest.mark.parametrize("bad", [
    "../outside.md", "Projects/../../outside.md", "/etc/passwd.md", "C:/Windows/x.md", "C:\\x.md", "\\\\server\\share\\x.md",
    ".obsidian/app.md", ".obsidian/daily-notes.json", "Projects/.git/x.md", "note.txt", "Projects/Plan.md\x00.md", "", ".md",
])
def test_paths_outside_or_hidden_or_not_notes_are_refused(vault, bad):
    with pytest.raises(VaultPathError):
        ObsidianVault(str(vault)).resolve(bad)


def test_a_link_out_of_the_vault_is_refused(vault, tmp_path):
    outside = tmp_path / "Outside"
    outside.mkdir()
    try:
        os.symlink(outside, vault / "Linked", target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("no links on this system")
    v = ObsidianVault(str(vault))
    with pytest.raises(VaultPathError):
        v.resolve("Linked/note.md")
    (vault / ".obsidian" / "daily-notes.json").write_text(json.dumps({"folder": "Linked"}), encoding="utf-8")
    with pytest.raises(VaultPathError):
        v.append_daily("text", now=NOW)
    assert v.save_note("Linked/note", "text", now=NOW) == "Linked note.md"   # a "/" in a title is no folder
    assert files_of(outside) == []


# ----- writing -----

def test_save_answer_as_new_note_never_replaces_a_file(vault):
    v = ObsidianVault(str(vault))
    first = v.save_note("Tax: what to send?", "Send the form.", now=NOW)
    assert first == "Tax what to send.md"
    second = v.save_note("Tax: what to send?", "Other text", now=NOW)
    assert second == "Tax what to send 2.md"
    text = (vault / first).read_text(encoding="utf-8")
    assert text.startswith("---\nsource: StarkLLM\ncreated: 2026-12-06T09:30\n---\n\n")
    assert "Send the form." in text
    assert "Other text" not in text
    assert v.save_note("", "untitled", now=NOW) == "StarkLLM 2026-12-06 0930.md"


def test_titles_become_safe_file_names():
    assert safe_title('a/b\\c: d? *e* "f" <g> |h| #i ^j [k]') == "a b c d e f g h i j k"
    assert safe_title("CON") == "_CON" and safe_title("lpt1.notes") == "_lpt1.notes"
    assert safe_title("  ..x..  ") == "x"
    assert len(safe_title("x" * 500)) == nv.MAX_TITLE_CHARS
    assert safe_title("../../etc/passwd") == "etc passwd"


def test_daily_note_defaults_to_the_vault_and_iso_date(vault):
    v = ObsidianVault(str(vault))
    assert v.daily_settings() == {"folder": "", "format": "YYYY-MM-DD"}
    rel = v.append_daily("First", now=NOW)
    assert rel == "2026-12-06.md"
    v.append_daily("Second", now=datetime(2026, 12, 6, 18, 5))
    text = (vault / rel).read_text(encoding="utf-8")
    assert text.index("First") < text.index("*StarkLLM, 18:05*") < text.index("Second")


def test_daily_note_uses_the_folder_and_format_of_the_vault(vault):
    (vault / ".obsidian" / "daily-notes.json").write_text(
        json.dumps({"folder": "Journal/", "format": "YYYY/MM/dddd, MMMM Do YYYY", "template": ""}), encoding="utf-8")
    v = ObsidianVault(str(vault))
    rel = v.append_daily("Answer", now=NOW)
    assert rel == "Journal/2026/12/Sunday, December 6th 2026.md"
    assert (vault / rel).read_text(encoding="utf-8").endswith("Answer\n")


def test_daily_note_appends_after_existing_text_without_newline(vault):
    (vault / "2026-12-06.md").write_text("my own line", encoding="utf-8")
    ObsidianVault(str(vault)).append_daily("added", now=NOW)
    text = (vault / "2026-12-06.md").read_text(encoding="utf-8")
    assert text.startswith("my own line\n") and text.endswith("added\n")


def test_a_daily_folder_outside_the_vault_is_refused(vault, tmp_path):
    for folder in ("../Elsewhere", ".obsidian", "Journal/../../Elsewhere"):
        (vault / ".obsidian" / "daily-notes.json").write_text(json.dumps({"folder": folder}), encoding="utf-8")
        with pytest.raises(VaultPathError):
            ObsidianVault(str(vault)).append_daily("x", now=NOW)
    assert not (tmp_path / "Elsewhere").exists()


def test_a_broken_settings_file_gives_the_defaults(vault):
    (vault / ".obsidian" / "daily-notes.json").write_text("{not json", encoding="utf-8")
    assert ObsidianVault(str(vault)).daily_settings() == {"folder": "", "format": "YYYY-MM-DD"}


def test_empty_or_huge_text_is_refused(vault):
    v = ObsidianVault(str(vault))
    with pytest.raises(ValueError):
        v.save_note("x", "   ")
    with pytest.raises(ValueError):
        v.append_daily("x" * (nv.MAX_NOTE_CHARS + 1))


def test_moment_formats():
    d = date(2026, 1, 2)
    assert moment_format(d, "YYYY-MM-DD") == "2026-01-02"
    assert moment_format(d, "DD.MM.YY") == "02.01.26"
    assert moment_format(d, "[Week] WW, ddd D MMM") == "Week 01, Fri 2 Jan"
    assert moment_format(date(2026, 12, 23), "Do") == "23rd"
    assert moment_format(date(2026, 12, 11), "Do") == "11th"


# ----- the API -----

@pytest.fixture
def user_db(tmp_path, monkeypatch, vault):
    monkeypatch.setattr(settings, "KB_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(api, "native_engine", lambda: False)
    engine = create_engine(f"sqlite:///{tmp_path}/t.db")
    Base.metadata.create_all(bind=engine)
    db = sessionmaker(bind=engine)()
    users = [models.User(username=n, hashed_password="x") for n in ("a", "b")]
    db.add_all(users)
    db.commit()
    yield db, users
    db.close()


def test_api_add_write_and_remove_keeps_the_files(user_db, vault, monkeypatch):
    db, (a, b) = user_db
    def delete_folder(db, folder_id, user_id):
        db.query(models.KnowledgeBaseFolder).filter_by(id=folder_id).delete()
        db.commit()
    monkeypatch.setattr(api.kb_service, "delete_folder", delete_folder)
    out = api.add_vault(api.VaultIn(vault_path=str(vault)), db=db, current_user=a)
    assert out["kind"] == "obsidian" and out["looks_like_vault"] and out["daily"]["format"] == "YYYY-MM-DD"
    with pytest.raises(HTTPException) as e:                       # the same vault again
        api.add_vault(api.VaultIn(vault_path=str(vault / "Projects")), db=db, current_user=a)
    assert e.value.status_code == 409
    with pytest.raises(HTTPException) as e:                       # another account's vault
        api.add_vault(api.VaultIn(vault_path=str(vault)), db=db, current_user=b)
    assert e.value.status_code == 409
    with pytest.raises(HTTPException) as e:                       # someone else's vault is not found
        api.save_note(out["id"], api.NoteIn(text="x"), db=db, current_user=b)
    assert e.value.status_code == 404
    saved = api.save_note(out["id"], api.NoteIn(text="Answer", title="Result"), db=db, current_user=a)
    assert saved["path"] == "Result.md"
    daily = api.append_daily(out["id"], api.NoteIn(text="Answer"), db=db, current_user=a)
    assert daily["path"].endswith(".md")
    before = files_of(vault)
    assert api.remove_vault(out["id"], db=db, current_user=a) == {"status": "removed"}
    assert files_of(vault) == before
    assert api.list_vaults(db=db, current_user=a) == []


def test_api_refuses_folders_it_may_not_use(user_db, tmp_path, monkeypatch):
    db, (a, _) = user_db
    for bad in ("", "relative/path", str(tmp_path / "missing"), "\\\\server\\share\\vault"):
        with pytest.raises(HTTPException) as e:
            api.add_vault(api.VaultIn(vault_path=bad), db=db, current_user=a)
        assert e.value.status_code == 400, bad
    with pytest.raises(HTTPException) as e:
        api.add_vault(api.VaultIn(vault_path=str(tmp_path), kind="notion"), db=db, current_user=a)
    assert e.value.status_code == 400
    # with Docker only a folder in the knowledge base folder
    monkeypatch.setattr(settings, "KB_DATA_DIR", str(tmp_path / "Vault" / "Projects"))
    with pytest.raises(HTTPException) as e:
        api.add_vault(api.VaultIn(vault_path=str(tmp_path / "Vault")), db=db, current_user=a)
    assert e.value.status_code == 403
