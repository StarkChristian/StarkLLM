"""An encrypted backup when the search index is damaged and could not be repaired (core/index_repair.given_up).

Documents, chats and settings are whole then, and a backup of them is needed most of all. So the index is left out, and in
the database of the backup every document counts as not yet indexed: after a restore, also into an older version, the
documents are read again from their files and the index is built anew. What exists only in the index (the memories) is not
in such a backup; the damaged index itself stays on the PC, also after a restore (restore-undo)."""
import dataclasses
import logging
import os
import shutil
import tempfile

from app.core import index_repair
from app.core.index_space import StoreNotWhole
from app.services import vault

logger = logging.getLogger(__name__)


def create(create_backup, out_path: str, passphrase: str, paths=None, chroma_client=None, secure_client=None, **kwargs) -> dict:
    """create_backup(...), and without the index when it is damaged beyond repair."""
    if paths is None:
        from app.services.backup_service import default_paths
        paths = default_paths()
    if not index_repair.beyond_repair(paths.chroma):
        try:
            return create_backup(out_path, passphrase, paths=paths, chroma_client=chroma_client, secure_client=secure_client, **kwargs)
        except StoreNotWhole:
            if not index_repair.given_up(paths.chroma):
                raise                                         # the next start repairs it
    logger.warning("The search index is damaged and could not be repaired: the backup is made without it")
    scratch = tempfile.mkdtemp(dir=vault.temp_dir())
    try:
        database = os.path.join(scratch, "starkllm.db")
        if paths.database and os.path.exists(paths.database):
            from app.services.backup_service import _sqlite_snapshot
            _sqlite_snapshot(paths.database, database)
            if secure_client is None:                         # else the documents are in the encrypted index, which is there
                _read_again_after_a_restore(database)
        left_out = dataclasses.replace(paths, database=database, chroma=os.path.join(scratch, "left-out"))
        return create_backup(out_path, passphrase, paths=left_out, chroma_client=None, secure_client=secure_client, **kwargs)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def _read_again_after_a_restore(database: str) -> None:
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session
    engine = create_engine(f"sqlite:///{database}")
    try:
        with Session(engine) as db:
            index_repair.to_be_read_again(db, failed_too=True)
    finally:
        engine.dispose()
