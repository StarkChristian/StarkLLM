"""The database schema of this version: the tables, and the columns added since the first version.

Used at every start, and for a backup before it is put in place (a backup of an older version brings an older database;
without this the app answered "no such column" until it was restarted)."""
import logging
import time

from sqlalchemy import create_engine, inspect, text

from app.db import models  # noqa: F401  (registers the tables)
from app.db.session import Base

logger = logging.getLogger(__name__)

# (table, column, definition)
ADDED_COLUMNS = (
    ("chats", "folder_id", "INTEGER REFERENCES chat_folders(id) ON DELETE SET NULL"),
    ("workspaces", "system_prompt", "TEXT"),
    ("messages", "feedback", "TEXT"),
    ("documents", "summary_status", "TEXT"),
    # shared household workspaces (services/household.py)
    ("workspaces", "shared", "INTEGER NOT NULL DEFAULT 0"),
    ("workspaces", "key_version", "INTEGER"),
    ("chats", "user_id", "INTEGER"),
    ("chat_folders", "user_id", "INTEGER"),
    ("documents", "added_by", "INTEGER"),
    ("document_reviews", "actor_id", "INTEGER"),
    ("date_choices", "actor_id", "INTEGER"),
    ("deadline_done", "actor_id", "INTEGER"),
    # 2.7.1
    ("users", "own_password", "INTEGER"),
    ("users", "own_password_for", "TEXT"),
    ("users", "name_key", "TEXT"),
    ("documents", "index_attempts", "INTEGER"),
    ("documents", "by_phone", "INTEGER"),
    ("mail_accounts", "secret_for", "TEXT"),
    # the question an answer belongs to (services/answer_runs.py)
    ("messages", "question_id", "INTEGER"),
    # how an answer ended when not normally (services/answer_runs.py)
    ("messages", "status", "TEXT"),
    # 2.8.1: the running summary of a long chat (services/chat_compaction.py)
    ("chats", "summary", "TEXT"),
    ("chats", "summary_upto", "INTEGER"),
    ("chats", "summary_at", "DATETIME"),
    ("chats", "summary_prev", "TEXT"),
    ("chats", "summary_prev_upto", "INTEGER"),
    ("chats", "summary_auto", "INTEGER"),
    ("users", "chat_settings", "TEXT"),   # Settings > Chat (services/chat_settings.py)
    ("chats", "pins", "TEXT"),   # pinned messages and documents of a chat (services/chat_pins.py)
    # the trash (services/trash.py)
    ("chats", "trashed_at", "DATETIME"),
    ("documents", "trashed_at", "DATETIME"),
    ("documents", "trashed_by", "INTEGER"),
    ("documents", "trashed_status", "TEXT"),
    # the answer language and the form of address (services/answer_persona.py)
    ("users", "answer_language", "TEXT"),
    ("users", "call_me", "TEXT"),
    ("users", "memory_settings", "TEXT"),   # "Use memory" and "Look into earlier chats" (services/chat_recall.py)
    ("users", "hint_settings", "TEXT"),   # "Show hints before deadlines" (services/hints_service.py)
    ("hint_states", "scope", "TEXT"),     # a hint choice goes with its letter (models.DOCUMENT_LINKED)
    ("hint_states", "document_id", "INTEGER"),
    # attachments of saved mails (services/mail_files.py)
    ("documents", "parent_id", "INTEGER"),
    ("chats", "temporary", "INTEGER"),   # 2.10: a chat kept only while it is open (services/temporary_chat.py)
    # "Use memory" is off for new workspaces; the workspaces that exist when this column is added keep it on
    # (services/chat_recall.py, docs/design/proactive.md 5.1)
    ("workspaces", "memory_on_by_default", "INTEGER NOT NULL DEFAULT 1"),
    # the part "Rewind to here" took out of a chat (services/chat_rewind.py)
    ("chats", "rewound_from", "INTEGER"),
    ("chats", "rewound_after", "INTEGER"),
    # "Report this answer" (services/answer_reports.py)
    ("messages", "report", "TEXT"),
)

TRIES = 6          # another program can hold the file for a moment (a virus scanner, a second start)
PAUSE_SECONDS = 0.5


class SchemaFailed(RuntimeError):
    """The database does not have what this version needs: it must not be used as if it had."""


def _missing(engine) -> list:
    tables = inspect(engine)
    names = set(tables.get_table_names())
    have = {t: {c["name"] for c in tables.get_columns(t)} for t in names}
    missing = [(t, None, None) for t in Base.metadata.tables if t not in names]
    return missing + [(t, c, kind) for t, c, kind in ADDED_COLUMNS if t in have and c not in have[t]]


def ensure_schema(engine, tries: int = TRIES, pause: float = PAUSE_SECONDS) -> list:
    """Creates missing tables and adds missing columns. Returns the columns it added ("users.own_password"). Tries a few
    times; raises SchemaFailed when something is still missing."""
    added, error = [], None
    for attempt in range(max(1, tries)):
        if attempt:
            time.sleep(pause)
        try:
            Base.metadata.create_all(bind=engine)
            for table, column, kind in _missing(engine):
                if column is None:
                    continue
                with engine.begin() as conn:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {kind}"))
                added.append(f"{table}.{column}")
            error = None
            if not _missing(engine):
                break
        except Exception as e:
            error = e
            logger.warning("The database could not be brought up to date (try %d): %s", attempt + 1, e)
    try:
        missing = [f"{t}.{c}" if c else t for t, c, _ in _missing(engine)]
    except Exception as e:
        missing, error = ["?"], e
    if missing or error is not None:
        raise SchemaFailed(f"The database could not be brought up to date ({', '.join(missing) or error}): {error}")
    _unique_names(engine)
    _append_only(engine)
    if added:
        logger.info("Added to the database: %s", ", ".join(added))
    return added


AUDIT_TRIGGER = ("CREATE TRIGGER IF NOT EXISTS audit_log_append_only BEFORE UPDATE ON audit_log "
                 "BEGIN SELECT RAISE(ABORT, 'the activity log is append-only'); END")


def _append_only(engine) -> None:
    """The trigger that refuses changes to rows of the activity log (services/audit_log.py), at every start and also
    in a restored older database."""
    try:
        with engine.begin() as conn:
            conn.execute(text(AUDIT_TRIGGER))
    except Exception as e:
        logger.warning("The activity log could not be made append-only: %s", e)


def _unique_names(engine) -> None:
    """Account names are unique as people read them (core/names.py), also when two are created at the same time by two
    programs. SQLite's own lower() knows ASCII letters only and no half-space, so the key is stored, computed here: for
    accounts of older versions at the start. Of older names that are alike the first one has the key; both stay."""
    from app.core.names import name_key
    try:
        with engine.begin() as conn:
            rows = conn.execute(text("SELECT id, username, name_key FROM users ORDER BY id")).all()
            taken, change = set(), []
            for uid, name, have in rows:
                key = name_key(name) or None
                if key in taken:
                    logger.warning("Two accounts have names that look alike (%s); both stay.", uid)
                    key = None
                elif key:
                    taken.add(key)
                if key != have:
                    change.append((uid, key))
            for uid, _ in change:
                conn.execute(text("UPDATE users SET name_key = NULL WHERE id = :i"), {"i": uid})
            for uid, key in change:
                conn.execute(text("UPDATE users SET name_key = :k WHERE id = :i"), {"k": key, "i": uid})
            conn.execute(text("DROP INDEX IF EXISTS ux_users_name"))   # of a test version
            conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ux_users_name_key ON users (name_key)"))
    except Exception as e:
        logger.warning("The index of account names could not be made: %s", e)


def ensure_schema_of_file(path: str) -> list:
    """The same for a database file that is not in use yet (a backup, before it is put in place)."""
    engine = create_engine(f"sqlite:///{path}")
    try:
        return ensure_schema(engine)
    finally:
        engine.dispose()
