"""A knowledge base folder is registered once, under whatever spelling of its path: its files would be indexed twice."""
import os

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.api import knowledge_base as kb
from app.core.config import settings
from app.db import models
from app.db.session import Base


@pytest.fixture
def user_db(tmp_path, monkeypatch):
    root = tmp_path / "kb"
    (root / "Briefe").mkdir(parents=True)
    monkeypatch.setattr(settings, "KB_DATA_DIR", str(root))
    engine = create_engine(f"sqlite:///{tmp_path}/t.db")
    Base.metadata.create_all(bind=engine)
    db = sessionmaker(bind=engine)()
    users = [models.User(username=n, hashed_password="x") for n in ("a", "b")]
    db.add_all(users)
    db.commit()
    monkeypatch.setattr(kb.kb_service, "add_folder", lambda db, user_id, folder_path, folder_name=None: _add(db, user_id, folder_path))
    yield root, db, users
    db.close()


def _add(db, user_id, folder_path):
    f = models.KnowledgeBaseFolder(user_id=user_id, folder_path=folder_path, folder_name="x", is_active=1)
    db.add(f)
    db.commit()
    db.refresh(f)
    return f


def register(path, db, user):
    return kb.register_folder(kb.FolderCreate(folder_path=str(path)), db=db, current_user=user)


def test_other_spellings_of_the_path_are_the_same_folder(user_db):
    root, db, (a, b) = user_db
    first = register(root / "Briefe", db, a)
    spellings = [f"{root}/Briefe/", f"{root}/Briefe/../Briefe", f"{root}/./Briefe"]
    if os.path.exists(root / "BRIEFE"):                    # a disk that does not tell upper and lower case apart
        spellings.append(f"{root}/BRIEFE")
    else:
        os.symlink(root / "Briefe", root / "BRIEFE")       # elsewhere a link stands in for it
        spellings.append(f"{root}/BRIEFE")
    for s in spellings:
        with pytest.raises(HTTPException) as e:
            register(s, db, a)
        assert e.value.status_code == 400, s
    assert db.query(models.KnowledgeBaseFolder).count() == 1
    # paused: it comes back, as the same entry
    first.is_active = 0
    db.commit()
    assert register(spellings[-1], db, a).id == first.id and first.is_active == 1
    # another folder is none of it; another account does not get this one
    with pytest.raises(HTTPException) as e:
        register(root / "Briefe", db, b)
    assert e.value.status_code == 409
    (root / "Andere").mkdir()
    assert register(root / "Andere", db, a).id != first.id


def test_a_registered_folder_that_is_gone_is_no_obstacle(user_db):
    root, db, (a, _) = user_db
    (root / "Weg").mkdir()
    register(root / "Weg", db, a)
    (root / "Weg").rmdir()
    assert register(root / "Briefe", db, a).id
