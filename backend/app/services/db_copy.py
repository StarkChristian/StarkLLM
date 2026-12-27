"""A consistent copy of a SQLite database file (SQLite online backup), for the backup and the .zip of the data folder.
A copy of the app's database keeps no temporary chat (services/temporary_chat.py)."""
import sqlite3

from app.services.temporary_chat import scrub_copy


def snapshot(src: str, dst: str) -> None:
    s, d = sqlite3.connect(src), sqlite3.connect(dst)
    try:
        s.backup(d)
        scrub_copy(d)
    finally:
        d.close()
        s.close()
