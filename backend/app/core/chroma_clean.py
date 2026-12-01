"""Remove what deleted documents left in ChromaDB's database file. Run as a program of its own:

    python chroma_clean.py <chroma.sqlite3>

Not inside the engine: ChromaDB has its own copy of SQLite, and on Linux and macOS two copies in one process do not see
each other's file locks. Between two processes the locks work; ChromaDB waits for the second or two this takes.

Three places keep the text of a deleted document:
* ChromaDB's log (embeddings_queue): the added text stays there as a normal row until the vectors are saved, which for a
  collection of less than 1000 passages never happens;
* the full-text index: deleted words only go when its parts are merged ("optimize");
* free space in the file: SQLite does not overwrite deleted rows. Every page is written anew (VACUUM).
Uses nothing but the standard library. Any change is one SQLite transaction: a power cut leaves the old or the new file."""
import os
import pathlib
import sqlite3
import sys


# A row of no collection. The log numbers its rows with the highest number in it plus one, and every collection remembers
# up to which number it has read: if the last rows went, the next ones would get numbers that count as read, and would be
# lost. So the highest number always stays taken.
PLACEHOLDER = "persistent://default/default/00000000-0000-0000-0000-000000000000"


def clean_queue(con) -> int:
    """Log rows that are of no use any more: the text of passages that were replaced or deleted later. The row itself
    (id and vector) goes only where ChromaDB has saved no vectors of the collection yet: then it reads the log from the
    start, and a passage that was added and deleted is the same as one that never was."""
    con.execute("CREATE TEMP TABLE newest (topic TEXT, id TEXT, seq INTEGER, deleted INTEGER, PRIMARY KEY (topic, id)) WITHOUT ROWID")
    # 3 = delete
    con.execute("INSERT INTO newest SELECT topic, id, MAX(seq_id), MAX(CASE WHEN operation = 3 THEN seq_id END) "
                "FROM embeddings_queue GROUP BY topic, id")
    changed = con.execute(
        "UPDATE embeddings_queue SET metadata = NULL WHERE metadata IS NOT NULL AND seq_id < (SELECT n.seq FROM newest n "
        "WHERE n.topic = embeddings_queue.topic AND n.id = embeddings_queue.id)").rowcount
    con.execute("INSERT INTO embeddings_queue (seq_id, operation, topic, id) SELECT 1 + MAX("
                "COALESCE((SELECT MAX(seq_id) FROM embeddings_queue), 0), COALESCE((SELECT MAX(seq_id) FROM max_seq_id), 0)), "
                "3, ?, 'x'", (PLACEHOLDER,))
    con.execute("DELETE FROM embeddings_queue WHERE topic = ? AND seq_id < (SELECT MAX(seq_id) FROM embeddings_queue)", (PLACEHOLDER,))
    # A vector segment has an entry in max_seq_id from its first save on.
    unsaved = [c for (c,) in con.execute("SELECT collection FROM segments WHERE scope = 'VECTOR' "
                                         "AND id NOT IN (SELECT segment_id FROM max_seq_id)")]
    for collection in unsaved:
        for (topic,) in con.execute("SELECT DISTINCT topic FROM newest WHERE topic LIKE '%/' || ?", (collection,)).fetchall():
            changed += con.execute(
                "DELETE FROM embeddings_queue WHERE topic = ? AND seq_id <= (SELECT n.deleted FROM newest n "
                "WHERE n.topic = embeddings_queue.topic AND n.id = embeddings_queue.id)", (topic,)).rowcount
    con.execute("DROP TABLE newest")
    return changed


def clean(path: str) -> None:
    con = sqlite3.connect(pathlib.Path(path).absolute().as_uri() + "?mode=rw", uri=True, timeout=60, isolation_level=None)
    try:
        con.execute("PRAGMA secure_delete = ON")
        con.execute("BEGIN IMMEDIATE")
        try:
            clean_queue(con)
            con.execute("INSERT INTO embedding_fulltext_search (embedding_fulltext_search) VALUES ('optimize')")
            con.execute("COMMIT")
        except BaseException:
            con.execute("ROLLBACK")
            raise
        con.execute("VACUUM")
        con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    finally:
        con.close()


if __name__ == "__main__":
    if hasattr(os, "nice"):
        os.nice(10)
    clean(sys.argv[1])
