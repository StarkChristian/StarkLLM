import threading

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.pool import NullPool
from app.core.config import settings

# How long a request waits for the database while another connection writes to it (SQLite's own default: 5 s). A
# background reading writes the state of each document; on a slow or busy disk one such write can take longer, and a
# request then failed at once with "database is locked" instead of waiting its turn.
BUSY_WAIT_SECONDS = 30
CONNECT_ARGS = {"check_same_thread": False, "timeout": BUSY_WAIT_SECONDS}



def overwrite_deleted(dbapi_connection, _record=None) -> None:
    """Deleted data is overwritten: SQLite fills the space a deleted or changed row leaves with zeros, so nothing of it
    stays in the file (secure_delete). Set on every connection of the database: the setting belongs to the connection."""
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA secure_delete = ON")
    finally:
        cursor.close()


def _sqlite_engine(url, **kw):
    made = create_engine(url, connect_args=CONNECT_ARGS, **kw)
    if made.url.get_backend_name() == "sqlite":
        event.listen(made, "connect", overwrite_deleted)
    return made


engine = _sqlite_engine(settings.SQLITE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

_SIDE = {}
_SIDE_LOCK = threading.Lock()


def side_session():
    """A session on a connection of its own, not taken from the pool: for a short lookup deep inside a request that
    already holds a pooled connection (a key, a workspace's owner). A second pooled connection there waited for the
    pool while every request held one. The connection is closed with the session, so nothing stays open (a backup or
    restore that replaces the database file is not held up). A database in memory has only the pool's connection."""
    factory = SessionLocal
    url = getattr(factory.kw.get("bind"), "url", None)
    if url is None or url.get_backend_name() != "sqlite" or url.database in (None, "", ":memory:"):
        return factory()
    key = url.render_as_string(hide_password=False)
    with _SIDE_LOCK:
        maker = _SIDE.get(key)
        if maker is None:
            side = _sqlite_engine(url, poolclass=NullPool)
            maker = _SIDE[key] = sessionmaker(autocommit=False, autoflush=False, bind=side)
    return maker()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
