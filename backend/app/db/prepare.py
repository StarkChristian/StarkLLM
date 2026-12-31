"""The database at the start of the engine, before the server: a copy of an older database, the tables and migrations of
this version, the one-time rewrite of deleted data (db/deleted_data.py).

The engine without Docker calls prepare_database() from serve_native.py. The Docker container runs this module
(backend/Dockerfile: python -m app.db.prepare): the same steps, with the copies in /app/backups, the folder the desktop
app mounts there (docker-compose.yml, STARKLLM_BACKUP_DIR: the same backups folder as without Docker). A container
without that folder (a docker-compose.yml of before, or one of the user's own) keeps no copy that would outlive it: it
makes none and leaves deleted data to a later start, and brings the database up to date as before."""
import os
import sys

BACKEND = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def backups_folder(db: str) -> str:
    """..\\backups next to the data folder: %APPDATA%\\StarkLLM\\backups without Docker, /app/backups in the container."""
    return os.path.join(os.path.dirname(os.path.dirname(db)), "backups")


def backup_before_upgrade(cfg, engine, version, also_if_current=False):
    """A database of an earlier version is copied to ..\\backups before anything of this version is added to it, also
    when the update was installed without the in-app updater (app/db/upgrade_backup.py). also_if_current: one that is up
    to date, too (before the one-time rewrite of app/db/deleted_data.py)."""
    from alembic.script import ScriptDirectory
    from app.db import upgrade_backup
    from app.db.schema import ADDED_COLUMNS
    from app.db.session import Base

    db = os.path.abspath(engine.url.database or "")
    if not engine.url.database or engine.url.get_backend_name() != "sqlite":
        return None
    heads = ScriptDirectory.from_config(cfg).get_heads()
    return upgrade_backup.backup_if_older(db, backups_folder(db), version, Base.metadata.tables, ADDED_COLUMNS, heads,
                                          also_if_current=also_if_current)


def backed_up_for_overwrite(cfg, engine, version, db):
    """Makes the copy of the database before anything changes it; True when a copy of it is there before the one-time
    rewrite of deleted data (app/db/deleted_data.py). A copy that this version does not need otherwise and that cannot
    be made only puts the rewrite off."""
    from app.db import deleted_data, upgrade_backup
    wanted = bool(db) and not deleted_data.is_done(db) and deleted_data.has_room(db, extra=1)
    try:
        copy = backup_before_upgrade(cfg, engine, version, also_if_current=wanted)
    except upgrade_backup.BackupFailed as e:
        if e.required:
            raise
        print(f"database: no copy before overwriting deleted data ({e})", flush=True)
        return False
    return wanted or bool(copy)


def prepare_database(version: str, mounted_backups_only: bool = False, is_mount=os.path.ismount):
    """mounted_backups_only (the container): copies only into a backups folder that is mounted from the computer."""
    from app.db.session import engine, Base
    import app.db.models  # noqa: F401  (registers the tables)

    from alembic import command
    from alembic.config import Config

    cfg = Config(os.path.join(BACKEND, "alembic.ini"))
    # alembic.ini names its folder relative to the working directory, which is the data folder without Docker
    cfg.set_main_option("script_location", os.path.join(BACKEND, "alembic"))

    sqlite_file = engine.url.get_backend_name() == "sqlite" and engine.url.database not in (None, "", ":memory:")
    db = os.path.abspath(engine.url.database) if sqlite_file else ""
    if db and mounted_backups_only and not is_mount(backups_folder(db)):
        print("database: no backups folder from the computer at " + backups_folder(db)
              + ": no copy, and deleted data is overwritten at a later start", flush=True)
        backed_up, db_for_copies = False, ""
    else:
        db_for_copies = db
        backed_up = backed_up_for_overwrite(cfg, engine, version, db)   # before create_all: it adds this version's tables
    Base.metadata.create_all(bind=engine)
    command.upgrade(cfg, "head")
    if db_for_copies:
        from app.db import deleted_data
        engine.dispose()   # the rewrite needs the database to itself
        deleted_data.overwrite_once(db_for_copies, backed_up)

    from app.db import upgrade_backup
    upgrade_backup.remember_version(os.path.abspath(engine.url.database or ""), version)

    # create_all leaves its connection open for the next use. A restore that waits for this start (app/main.py) has to
    # move the database file, and Windows does not let a file be moved that is open, not even by the engine itself.
    engine.dispose()


def main() -> int:
    """The container's start (backend/Dockerfile), before uvicorn."""
    from app.core.config import settings
    os.makedirs("data", exist_ok=True)
    prepare_database(settings.VERSION, mounted_backups_only=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
