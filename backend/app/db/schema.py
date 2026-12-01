"""The database schema of this version: the tables, and the columns added since the first version.

Used at every start, and after a restore (a backup of an older version brings an older database; without this the app
answered "no such column" until it was restarted)."""
from sqlalchemy import text

from app.db import models  # noqa: F401  (registers the tables)
from app.db.session import Base

ADDED_COLUMNS = [
    "ALTER TABLE chats ADD COLUMN folder_id INTEGER REFERENCES chat_folders(id) ON DELETE SET NULL",
    "ALTER TABLE workspaces ADD COLUMN system_prompt TEXT",
    "ALTER TABLE messages ADD COLUMN feedback TEXT",
    "ALTER TABLE documents ADD COLUMN summary_status TEXT",
    # shared household workspaces (services/household.py)
    "ALTER TABLE workspaces ADD COLUMN shared INTEGER NOT NULL DEFAULT 0",
    "ALTER TABLE workspaces ADD COLUMN key_version INTEGER",
    "ALTER TABLE chats ADD COLUMN user_id INTEGER",
    "ALTER TABLE chat_folders ADD COLUMN user_id INTEGER",
    "ALTER TABLE documents ADD COLUMN added_by INTEGER",
    "ALTER TABLE document_reviews ADD COLUMN actor_id INTEGER",
    "ALTER TABLE date_choices ADD COLUMN actor_id INTEGER",
    "ALTER TABLE deadline_done ADD COLUMN actor_id INTEGER",
    # the question an answer belongs to (services/answer_runs.py)
    "ALTER TABLE messages ADD COLUMN question_id INTEGER",
    # how an answer ended when not normally (services/answer_runs.py)
    "ALTER TABLE messages ADD COLUMN status TEXT",
]


def ensure_schema(engine) -> None:
    """Create missing tables and add missing columns. Changes nothing in a database that is up to date."""
    Base.metadata.create_all(bind=engine)
    for sql in ADDED_COLUMNS:
        try:
            with engine.begin() as conn:
                conn.execute(text(sql))
        except Exception:
            pass  # the column is there already
