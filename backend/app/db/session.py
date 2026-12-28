import threading

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.pool import NullPool
from app.core.config import settings

engine = create_engine(
    settings.SQLITE_URL, connect_args={"check_same_thread": False}
)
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
            side = create_engine(url, connect_args={"check_same_thread": False}, poolclass=NullPool)
            maker = _SIDE[key] = sessionmaker(autocommit=False, autoflush=False, bind=side)
    return maker()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
