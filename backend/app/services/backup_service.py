"""Encrypted backup and restore (B7).

One file (extension .starkbackup):

    header   "SLLMBKP" 0x01 | kdf id (1 = Argon2id) | time cost u32 | memory KiB u32 | lanes u8 | salt 16 bytes
    body     AES-256-GCM chunks (see core/crypto.py), key = Argon2id(passphrase, salt), header authenticated
             inside: a gzip-compressed tar with
                 db/starkllm.db           consistent snapshot of the database (SQLite online backup)
                 uploads/...              the uploaded documents exactly as stored (protected ones stay protected)
                 chroma/...               the vector store
                 protection/state.json    and, when protection at rest is on, protection/data-key.b64 (the data key;
                                          the backup is encrypted, so the key travels safely with its data)
                 manifest.json            last: format, versions, sizes and SHA-256 of every file, the SHA-256 of every
                                          document's own content, row counts and row hashes of every table,
                                          the number of chunks in every vector collection

A backup is only trusted after the *restore test*: the whole file is read (every chunk is authenticated), unpacked into a
temporary folder, and compared with the manifest: file hashes, document content hashes, database integrity and row
hashes, protected values decrypt, the vector store opens and has the same number of chunks. Nothing in the real data
folder is touched by the test. The same code runs after every backup, on request for an existing file, and before a
restore (a restore of a file that fails the test is refused).
"""
import base64
import contextlib
import errno
import gc
import gzip
import hashlib
import io
import json
import logging
import os
import re
import shutil
import sqlite3
import struct
import tarfile
import tempfile
import time
import zlib
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable, Iterator, Optional

from app.core import crypto, index_repair, index_space
from app.core.config import settings
from app.core.protection import ProtectionState, protection as default_protection
from app.services import backup_without_index, vault

logger = logging.getLogger(__name__)

FORMAT = 1
EXTENSION = ".starkbackup"
MIN_PASSPHRASE = 12
HEADER_STRUCT = struct.Struct(">BIIB16s")                     # kdf id, time cost, memory KiB, lanes, salt
HEADER_LEN = len(crypto.BACKUP_MAGIC) + HEADER_STRUCT.size
ALLOWED_TOP = ("db/", "uploads/", "chroma/", "secure/", "protection/")


class BackupError(Exception):
    """A backup or restore that must not go on. `code` is stable (the UI translates it), `message` is plain English."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code, self.message = code, message


# --- Where the data lives --------------------------------------------------------------------------------------------

@dataclass
class Paths:
    database: str
    uploads: str
    chroma: str
    protection_dir: str
    root: str                        # parent of the above: restore-staging and restore-undo live here
    secure_index: str = ""           # the encrypted search index (a folder with index.db), if the engine uses it

    @property
    def staging(self) -> str:
        return os.path.join(self.root, "restore-staging")

    @property
    def undo(self) -> str:
        return os.path.join(self.root, "restore-undo")


def default_paths() -> Paths:
    url = settings.SQLITE_URL
    db = os.path.abspath(url.split("///", 1)[1]) if url.startswith("sqlite:///") else ""
    chroma = os.path.abspath(settings.CHROMA_PERSIST_DIRECTORY)
    return Paths(database=db, uploads=os.path.abspath(settings.UPLOAD_DIR), chroma=chroma,
                 protection_dir=os.path.abspath(settings.PROTECTION_DIR), root=os.path.dirname(chroma),
                 secure_index=os.path.abspath(settings.SECURE_INDEX_DIR))


# --- Passphrase and container ----------------------------------------------------------------------------------------

def check_passphrase(passphrase: str):
    if not isinstance(passphrase, str) or len(passphrase) < MIN_PASSPHRASE:
        raise BackupError("weak_passphrase", f"Use a passphrase of at least {MIN_PASSPHRASE} characters. "
                          "Anyone who gets the backup file can try to guess it.")


def _make_header(kdf: dict) -> tuple:
    salt = os.urandom(16)
    header = crypto.BACKUP_MAGIC + HEADER_STRUCT.pack(crypto.KDF_ARGON2ID, kdf["time_cost"], kdf["memory_kib"],
                                                      kdf["parallelism"], salt)
    return header, salt


def _read_header(raw) -> tuple:
    header = raw.read(HEADER_LEN)
    if len(header) < len(crypto.BACKUP_MAGIC) or header[:len(crypto.BACKUP_MAGIC) - 1] != crypto.BACKUP_MAGIC[:-1]:
        raise BackupError("not_a_backup", "This is not a StarkLLM backup file.")
    if header[len(crypto.BACKUP_MAGIC) - 1] != crypto.BACKUP_MAGIC[-1]:
        raise BackupError("newer_version", "This backup was made by a newer version of StarkLLM. Update StarkLLM first.")
    if len(header) < HEADER_LEN:
        raise BackupError("damaged", "The backup file is damaged or incomplete.")
    kdf_id, t, m, p, salt = HEADER_STRUCT.unpack(header[len(crypto.BACKUP_MAGIC):])
    if kdf_id != crypto.KDF_ARGON2ID:
        raise BackupError("newer_version", "This backup uses a method this version of StarkLLM does not know.")
    return header, {"time_cost": t, "memory_kib": m, "parallelism": p}, salt


class _Reader(io.RawIOBase):
    """File-like view of the decrypted chunks (tarfile reads from it)."""

    def __init__(self, chunks: Iterator[bytes]):
        self._chunks, self._buf = chunks, b""

    def readable(self):
        return True

    def readinto(self, b):
        while not self._buf:
            try:
                self._buf = next(self._chunks)
            except StopIteration:
                return 0
        n = min(len(b), len(self._buf))
        b[:n], self._buf = self._buf[:n], self._buf[n:]
        return n


def _hash_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def table_digests(db_path: str) -> dict:
    """Row count and SHA-256 over all rows of every table: what 'the same database rows' means in the restore test."""
    out = {}
    con = sqlite3.connect(db_path)
    try:
        for (name,) in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' "
                                   "ORDER BY name").fetchall():
            h, n = hashlib.sha256(), 0
            try:
                rows = con.execute(f'SELECT * FROM "{name}" ORDER BY rowid')
            except sqlite3.OperationalError:
                rows = con.execute(f'SELECT * FROM "{name}"')
            for row in rows:
                h.update(repr(row).encode("utf-8", "surrogatepass"))
                n += 1
            out[name] = {"rows": n, "sha256": h.hexdigest()}
    finally:
        con.close()
    return out


# --- Create ----------------------------------------------------------------------------------------------------------

def _sqlite_snapshot(src: str, dst: str):
    s, d = sqlite3.connect(src), sqlite3.connect(dst)
    try:
        s.backup(d)
    finally:
        d.close()
        s.close()


def _walk(root: str):
    for base, _dirs, files in os.walk(root):
        for name in sorted(files):
            if name.endswith((".protecting", ".unprotecting", "-wal", "-shm")) or name.startswith(".index-deletions."):
                continue
            full = os.path.join(base, name)
            yield full, os.path.relpath(full, root).replace(os.sep, "/")


def _counts_as_document(rel: str) -> bool:
    """What a person names a document: not the small note a document in the trash has beside it ("<file>.trash.json"),
    and not the parts of a live recording (uploads/meetings/). Those are saved and tested like all files, but not counted."""
    if rel.startswith("uploads/meetings/"):
        return False
    return not rel.endswith((".trash.json", ".trash.json.part"))


def _not_part_of_the_store(rel: str) -> bool:
    """SQLite's journal and temporary files do not belong to the snapshot beside them (a journal would be played back
    into it), and the note of the last clean-up is about the files on this PC (chroma_clean.py)."""
    name = rel.rsplit("/", 1)[-1]
    return name.endswith("-journal") or name.startswith(("etilqs_", ".deleted-text-"))


def _collection_counts(chroma_client) -> dict:
    if chroma_client is None:
        return {}
    return {getattr(c, "name", c): chroma_client.get_collection(getattr(c, "name", c)).count()
            for c in chroma_client.list_collections()}


def _secure_counts(secure_client) -> dict:
    if secure_client is None:
        return {}
    return {n: secure_client.get_collection(n).count() for n in secure_client.store.list_names()}


def create_backup(out_path: str, passphrase: str, paths: Paths = None, chroma_client=None, state: ProtectionState = None,
                  app_version: str = "", kdf: Optional[dict] = None, busy_check: Optional[Callable[[], int]] = None,
                  secure_client=None) -> dict:
    """Write an encrypted backup to out_path. Returns the manifest. Does not run the restore test (see create_and_test)."""
    check_passphrase(passphrase)
    paths, state, kdf = paths or default_paths(), state or default_protection, kdf or crypto.DEFAULT_KDF
    if busy_check and busy_check():
        raise BackupError("busy", "Documents are still being processed. Make the backup when they are finished.")
    if state.locked:
        raise BackupError("locked", "StarkLLM is locked: unlock it first, a backup needs the key to check your documents.")
    header, salt = _make_header(kdf)
    key = crypto.passphrase_key(passphrase, salt, **kdf)
    manifest = {"format": FORMAT, "app_version": app_version, "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "files": {}, "documents": {}, "tables": {}, "collections": index_space.ask_the_live_store(lambda: _collection_counts(chroma_client), paths.chroma, vault.temp_dir()),
                "secure_collections": _secure_counts(secure_client),
                "protection": {"enabled": state.enabled, "key_id": state.state().get("key_id")}}
    scratch = tempfile.mkdtemp(dir=vault.temp_dir())
    tmp_out = out_path + ".part"
    try:
        with open(tmp_out, "wb") as raw, crypto.StreamWriter(raw, key, header) as stream, \
                tarfile.open(fileobj=stream, mode="w|gz") as tar:
            def add(src: str, arcname: str):
                info = tar.gettarinfo(src, arcname=arcname)
                info.uid = info.gid = 0
                info.uname = info.gname = ""
                with open(src, "rb") as f:
                    tar.addfile(info, f)
                manifest["files"][arcname] = {"size": os.path.getsize(src), "sha256": _hash_file(src)}

            def add_bytes(data: bytes, arcname: str):
                info = tarfile.TarInfo(arcname)
                info.size, info.mtime = len(data), int(datetime.now().timestamp())
                tar.addfile(info, io.BytesIO(data))
                manifest["files"][arcname] = {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}

            if paths.database and os.path.exists(paths.database):
                snap = os.path.join(scratch, "starkllm.db")
                _sqlite_snapshot(paths.database, snap)
                manifest["tables"] = table_digests(snap)
                add(snap, "db/starkllm.db")
            if os.path.isdir(paths.uploads):
                for full, rel in _walk(paths.uploads):
                    add(full, "uploads/" + rel)
                    manifest["documents"]["uploads/" + rel] = {"sha256": vault.sha256(full), "size": vault.size(full)}
            if os.path.isdir(paths.chroma):
                for full, rel in index_space.files_for_a_copy(_walk(paths.chroma), paths.chroma, scratch):
                    if _not_part_of_the_store(rel):
                        continue
                    if rel == "chroma.sqlite3":
                        full = index_space.snapshot(full, os.path.join(scratch, rel))
                    add(full, "chroma/" + rel)
            if paths.secure_index and os.path.isdir(paths.secure_index):
                for full, rel in _walk(paths.secure_index):
                    if _not_part_of_the_store(rel):
                        continue
                    if rel == "index.db":
                        snap = os.path.join(scratch, "index.db")
                        _sqlite_snapshot(full, snap)             # a consistent copy of the encrypted file, still encrypted
                        add(snap, "secure/" + rel)
                    else:
                        add(full, "secure/" + rel)
            if state.enabled and os.path.exists(state.state_path):
                add_bytes(json.dumps(state.state(), indent=2).encode(), "protection/state.json")
                add_bytes(base64.b64encode(state.key), "protection/data-key.b64")
            add_bytes(json.dumps(manifest, indent=2).encode(), "manifest.json")
        os.replace(tmp_out, out_path)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
        if os.path.exists(tmp_out):
            os.remove(tmp_out)
    return manifest


# --- Read, restore test ----------------------------------------------------------------------------------------------

def _safe_member(name: str) -> bool:
    return (name == "manifest.json" or name.startswith(ALLOWED_TOP)) and ".." not in name.split("/") \
        and not name.startswith("/") and "\\" not in name and ":" not in name


KEY_MEMBER = "protection/data-key.b64"
# The data key of an unpacked backup, by its folder: in memory only, never a file of its own on the disk.
_unpacked_keys: dict = {}


# The key of a restore that was put in place, until the desktop app has it (its answer can get lost on the way). In memory
# only; after a power cut the same backup is restored again, which also works while the data is locked.
waiting_key: Optional[str] = None


def key_arrived(key_b64: Optional[str] = None) -> None:
    """The desktop app has stored the key of the restore (or handed this very key to the engine)."""
    global waiting_key
    if key_b64 is None or key_b64 == waiting_key:
        waiting_key = None


def _forget_key(dest: str) -> None:
    _unpacked_keys.pop(os.path.abspath(dest), None)


def extract_backup(path: str, passphrase: str, dest: str) -> dict:
    """Authenticate the whole file and unpack it into `dest`. Returns the manifest. Nothing outside `dest` is written."""
    try:
        raw = open(path, "rb")
    except OSError as e:
        raise BackupError("unreadable", f"The backup file cannot be opened: {e.strerror or e}")
    with raw:
        header, kdf, salt = _read_header(raw)
        try:
            key = crypto.passphrase_key(passphrase, salt, **kdf)
        except crypto.CorruptData:
            raise BackupError("damaged", "The backup file is damaged.")
        chunks = crypto.read_stream(raw, key, HEADER_LEN, header)
        try:
            with tarfile.open(fileobj=io.BufferedReader(_Reader(chunks)), mode="r|gz") as tar:
                for member in tar:
                    if not _safe_member(member.name) or not member.isreg():
                        raise BackupError("damaged", "The backup contains an unexpected entry.")
                    if member.name == KEY_MEMBER:
                        if member.size > 4096:
                            raise BackupError("damaged", "The backup contains an unexpected entry.")
                        _unpacked_keys[os.path.abspath(dest)] = tar.extractfile(member).read()
                        continue
                    target = os.path.join(dest, *member.name.split("/"))
                    os.makedirs(os.path.dirname(target), exist_ok=True)
                    with open(target, "wb") as out:
                        shutil.copyfileobj(tar.extractfile(member), out)
            for _ in chunks:        # tar stops at its end marker: read on, so the final chunk is checked as well
                pass
        except crypto.WrongKey:
            raise BackupError("wrong_passphrase", "Wrong passphrase, or the backup file was changed. Nothing was restored.")
        except crypto.CorruptData:
            raise BackupError("damaged", "The backup file is damaged, incomplete or was changed. Nothing was restored.")
        except (tarfile.TarError, EOFError, gzip.BadGzipFile, zlib.error):
            raise BackupError("damaged", "The backup file is damaged or incomplete. Nothing was restored.")
    manifest_path = os.path.join(dest, "manifest.json")
    if not os.path.exists(manifest_path):
        raise BackupError("damaged", "The backup file is incomplete (no manifest).")
    try:
        with open(manifest_path, "r", encoding="utf-8") as f:
            manifest = json.load(f)
        manifest["files"], manifest["documents"], manifest["tables"], manifest["collections"]
    except (ValueError, KeyError):
        raise BackupError("damaged", "The backup's manifest is damaged.")
    if manifest.get("format", 0) > FORMAT:
        raise BackupError("newer_version", "This backup was made by a newer version of StarkLLM. Update StarkLLM first.")
    return manifest


def _check_against_manifest(dest: str, manifest: dict, restoring: bool = False) -> dict:
    """The comparison of the restore test. Returns counts; raises BackupError at the first difference."""
    seen = {rel for _full, rel in _walk(dest) if rel != "manifest.json"}
    key_bytes = _unpacked_keys.get(os.path.abspath(dest))
    if key_bytes is not None:
        seen.add(KEY_MEMBER)
    expected = set(manifest["files"])
    if seen != expected:
        raise BackupError("mismatch", "The backup does not contain the files it lists: "
                          f"{len(expected - seen)} missing, {len(seen - expected)} unexpected.")
    for rel, info in manifest["files"].items():
        full = os.path.join(dest, *rel.split("/"))
        if rel == KEY_MEMBER:
            if len(key_bytes) != info["size"] or hashlib.sha256(key_bytes).hexdigest() != info["sha256"]:
                raise BackupError("mismatch", f"A file in the backup does not match its checksum: {rel}")
        elif os.path.getsize(full) != info["size"] or _hash_file(full) != info["sha256"]:
            raise BackupError("mismatch", f"A file in the backup does not match its checksum: {rel}")
    report = {"files": len(expected), "documents": 0, "rows": 0, "tables": 0, "collections": 0, "protected": False,
              "index_left_out": not any(f.startswith(("chroma/", "secure/")) for f in expected)}

    key, prot = None, manifest.get("protection") or {}
    if prot.get("enabled"):
        try:
            key = base64.b64decode(key_bytes)
            if crypto.key_id(key) != prot.get("key_id"):
                raise ValueError("key id")
        except Exception:
            raise BackupError("mismatch", "The backup's key does not match its data.")
        report["protected"] = True

    # the documents of shared workspaces have their own keys, wrapped (through the account keys) with the backup's key
    ws_keys = {}
    if key is not None and os.path.exists(os.path.join(dest, "db", "starkllm.db")):
        from app.services.household import file_keys_from_database
        ws_keys = file_keys_from_database(os.path.join(dest, "db", "starkllm.db"), key)

    # documents: the content of every document (decrypted if protected) against the hash taken from the live data
    for rel, info in manifest["documents"].items():
        full = os.path.join(dest, *rel.split("/"))
        h, size = hashlib.sha256(), 0
        try:
            for block in _content_blocks(full, key, ws_keys):
                h.update(block)
                size += len(block)
        except crypto.CryptoError:
            raise BackupError("mismatch", f"A document in the backup cannot be decrypted: {rel}")
        if h.hexdigest() != info["sha256"] or size != info["size"]:
            raise BackupError("mismatch", f"A document in the backup does not match: {rel}")
        if _counts_as_document(rel):
            report["documents"] += 1

    # database: integrity, row hashes, and every protected value must decrypt
    db = os.path.join(dest, "db", "starkllm.db")
    if os.path.exists(db):
        con = sqlite3.connect(db)
        try:
            if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise BackupError("mismatch", "The database in the backup is damaged.")
            if key is not None:
                fields = crypto.derive_key(key, "fields")
                for table, col, ctx in _protected_columns():
                    try:
                        rows = con.execute(f'SELECT "{col}" FROM "{table}" WHERE "{col}" IS NOT NULL').fetchall()
                    except sqlite3.OperationalError:
                        continue
                    for (value,) in rows:
                        if crypto.is_token(value):
                            crypto.decrypt_text(fields, value, ctx)
        except crypto.CryptoError:
            raise BackupError("mismatch", "A protected value in the backup's database cannot be decrypted.")
        finally:
            con.close()
        digests = table_digests(db)
        if digests != manifest["tables"]:
            bad = sorted(t for t in set(digests) | set(manifest["tables"]) if digests.get(t) != manifest["tables"].get(t))
            raise BackupError("mismatch", f"Database rows in the backup do not match: {', '.join(bad)}")
        report["tables"], report["rows"] = len(digests), sum(t["rows"] for t in digests.values())

    # vector store: opens, and has as many chunks as when the backup was made
    chroma_dir = os.path.join(dest, "chroma")
    if manifest["collections"] and os.path.isdir(chroma_dir):
        report["collections"] = _check_vector_store(chroma_dir, manifest["collections"], restoring)
    # encrypted search index: every row authenticates with the key from the backup, and the counts are the same
    if manifest.get("secure_collections") is not None and os.path.exists(os.path.join(dest, "secure", "index.db")):
        report["collections"] += _check_secure_index(os.path.join(dest, "secure", "index.db"), key, manifest["secure_collections"])
    return report


class _KeyOnly:
    def __init__(self, key):
        self.key = key


def _check_secure_index(db_path: str, key: Optional[bytes], expected: dict) -> int:
    from app.services.secure_index import SecureStore
    if key is None:
        raise BackupError("mismatch", "The backup has an encrypted search index but no key.")
    copy = tempfile.mkdtemp(dir=vault.temp_dir(), prefix="secure-")          # opening a store may write to it: open a copy
    try:
        shutil.copyfile(db_path, os.path.join(copy, "index.db"))
        store = SecureStore(os.path.join(copy, "index.db"), state=_KeyOnly(key))
        try:
            got = store.verify_all()
        finally:
            store.close()
    except crypto.CryptoError:
        raise BackupError("mismatch", "The encrypted search index in the backup cannot be decrypted.")
    finally:
        shutil.rmtree(copy, ignore_errors=True)
    if got != expected:
        raise BackupError("mismatch", "The encrypted search index in the backup has different content than when it was saved.")
    return len(got)


def _content_blocks(path: str, key: Optional[bytes], ws_keys: Optional[dict] = None):
    """The content of a document in the unpacked backup: decrypted if it is protected (with the PC's files key, or
    the files key of the shared workspace named by the key id in the file's header)."""
    if crypto.is_encrypted_file(path):
        if key is None:
            raise crypto.CorruptData("A protected document but no key.")
        files = crypto.derive_key(key, "files")
        kid = crypto.file_key_id(path)
        yield from crypto.iter_decrypted(path, (ws_keys or {}).get(kid, files) if kid != crypto.key_id(files) else files)
        return
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            yield block


def _protected_columns():
    from app.db.session import Base
    from app.services.protection_migration import protected_columns
    return protected_columns(Base)


def _check_vector_store(chroma_dir: str, expected: dict, restoring: bool = False) -> int:
    from app.core.chroma_store import open_chroma
    copy = tempfile.mkdtemp(dir=vault.temp_dir(), prefix="vectors-")   # opening a store writes to it: open a copy
    try:
        shutil.copytree(chroma_dir, os.path.join(copy, "c"))
        if index_space.damaged(os.path.join(copy, "c"), restoring):
            return len(expected)                                   # the start after the restore builds it again
        client = open_chroma(os.path.join(copy, "c"))
        got = _collection_counts(client)
    except Exception as e:
        raise BackupError("mismatch", f"The vector store in the backup cannot be opened: {e}")
    finally:
        client = None
        close_vector_stores(copy)                                  # only the copy: the live store stays open
        shutil.rmtree(copy, ignore_errors=True)
    if got != expected:
        raise BackupError("mismatch", "The vector store in the backup has different content than when it was saved.")
    return len(got)


def restore_test(path: str, passphrase: str) -> dict:
    """Unpack the backup into a temporary folder and compare everything with its manifest. The real data is not touched."""
    scratch = tempfile.mkdtemp(dir=vault.temp_dir(), prefix="restore-test-")
    try:
        manifest = extract_backup(path, passphrase, scratch)
        report = _check_against_manifest(scratch, manifest)
        report.update(ok=True, created=manifest.get("created"), app_version=manifest.get("app_version"),
                      size=os.path.getsize(path))
        return report
    finally:
        _forget_key(scratch)
        shutil.rmtree(scratch, ignore_errors=True)


def create_and_test(out_path: str, passphrase: str, **kwargs) -> dict:
    """Make a backup and run the restore test on the file just written. A backup that fails the test is deleted."""
    manifest = backup_without_index.create(create_backup, out_path, passphrase, **kwargs)
    try:
        report = restore_test(out_path, passphrase)
    except BackupError:
        with contextlib.suppress(OSError):
            os.remove(out_path)
        raise
    report["manifest"] = {"documents": sum(1 for rel in manifest["documents"] if _counts_as_document(rel)), "tables": len(manifest["tables"])}
    return report


# --- Restore ---------------------------------------------------------------------------------------------------------

# The parts of the data folder, in the order they are exchanged. The old database's write-ahead log goes aside with it:
# it must not meet the new database, and it can hold the last changes of the old one.
COMPONENTS = ("database", "database-wal", "database-shm", "uploads", "chroma", "secure", "protection")
JOURNAL = "journal.json"
MOVE_TRIES, MOVE_PAUSE = 3, 0.3                    # a virus scanner or indexer lets go of a file after a moment


def _component_paths(paths: Paths) -> dict:
    return {"database": paths.database, "database-wal": paths.database and paths.database + "-wal",
            "database-shm": paths.database and paths.database + "-shm", "uploads": paths.uploads, "chroma": paths.chroma,
            "secure": paths.secure_index, "protection": paths.protection_dir}


def _staged_component_paths(stage: str) -> dict:
    return {"database": os.path.join(stage, "db", "starkllm.db"), "database-wal": "", "database-shm": "",
            "uploads": os.path.join(stage, "uploads"), "chroma": os.path.join(stage, "chroma"),
            "secure": os.path.join(stage, "secure"), "protection": os.path.join(stage, "protection")}


# --- Written so that a power cut leaves the old or the new state ---

def _sync_dir(path: str):
    with contextlib.suppress(OSError):                             # Windows cannot sync a folder
        fd = os.open(path, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def _sync_file(path: str):
    with open(path, "r+b") as f:
        os.fsync(f.fileno())


def _sync_tree(root: str):
    for base, _dirs, files in os.walk(root):
        for name in files:
            _sync_file(os.path.join(base, name))
        _sync_dir(base)


def _write_durably(path: str, text: str):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    _sync_dir(os.path.dirname(path))


def _remove(path: str):
    if os.path.isdir(path):
        shutil.rmtree(path, ignore_errors=True)
    else:
        with contextlib.suppress(OSError):
            os.remove(path)


def _move(src: str, dst: str):
    """Move a file or folder as a whole or not at all. A rename is one step; on Windows it fails, and changes nothing,
    while a file in the folder is open. (shutil.move copied instead and stopped half way through deleting the
    original.) Between two drives: a complete copy first, the original goes only when the copy is in place."""
    for attempt in range(MOVE_TRIES):
        try:
            os.rename(src, dst)
            break
        except OSError as e:
            if e.errno == errno.EXDEV:
                _move_between_drives(src, dst)
                break
            if not isinstance(e, PermissionError) or attempt == MOVE_TRIES - 1:
                raise
            time.sleep(MOVE_PAUSE)
    _sync_dir(os.path.dirname(src))
    _sync_dir(os.path.dirname(dst))


def _move_between_drives(src: str, dst: str):
    part, old = dst + ".restore-part", src + ".restore-old"
    _remove(part)
    _remove(old)
    try:
        if os.path.isdir(src):
            shutil.copytree(src, part)
            _sync_tree(part)
        else:
            shutil.copy2(src, part)
            _sync_file(part)
        os.rename(part, dst)
        try:
            os.rename(src, old)                                    # an open file shows here, before anything is deleted
        except OSError:
            _remove(dst)
            raise
    finally:
        _remove(part)
    _remove(old)


def _load_journal(paths: Paths) -> Optional[dict]:
    try:
        with open(os.path.join(paths.staging, JOURNAL), "r", encoding="utf-8") as f:
            journal = json.load(f)
        journal["undo"], journal["parts"], journal["finished"], journal["direction"]
        return journal
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _save_journal(paths: Paths, journal: dict):
    _write_durably(os.path.join(paths.staging, JOURNAL), json.dumps(journal, indent=2))


def _backup_has(manifest: dict, comp: str) -> bool:
    if comp in ("uploads", "chroma"):                              # stage_restore makes these folders always
        return True
    top = {"database": "db/", "secure": "secure/", "protection": "protection/"}.get(comp)
    return bool(top) and any(f.startswith(top) for f in manifest.get("files", {}))


def _start_journal(paths: Paths) -> dict:
    """The plan of a restore, written before the first move: for every part whether there is data to put aside (had) and
    whether the backup brings its own (new). Also for a restore an older version (without a journal) stopped in."""
    current, staged = _component_paths(paths), _staged_component_paths(paths.staging)
    manifest = {}
    with contextlib.suppress(OSError, ValueError):
        with open(os.path.join(paths.staging, "manifest.json"), "r", encoding="utf-8") as f:
            manifest = json.load(f)
    new = {c: bool(staged[c]) and (os.path.exists(staged[c]) or _backup_has(manifest, c)) for c in COMPONENTS}
    in_place = {c: new[c] and not os.path.exists(staged[c]) for c in COMPONENTS}
    begun = any(in_place[c] for c in COMPONENTS if current[c])
    earlier = sorted(os.listdir(paths.undo)) if begun and os.path.isdir(paths.undo) else []
    if earlier:                                                    # go on with the folder that start had made
        name = earlier[-1]
    else:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        name, n = stamp, 2
        while os.path.exists(os.path.join(paths.undo, name)):
            name, n = f"{stamp}-{n}", n + 1
    undo = os.path.join(paths.undo, name)
    parts = {}
    for c in COMPONENTS:
        if current[c]:                                             # else not configured (no SQLite file, no encrypted index)
            parts[c] = {"had": os.path.exists(os.path.join(undo, c)) or (os.path.exists(current[c]) and not in_place[c]),
                        "new": new[c]}
    journal = {"undo": name, "direction": "forward", "parts": parts, "finished": []}
    _save_journal(paths, journal)
    return journal


def _set_aside(path: str, undo: str, comp: str):
    """Something that appeared where a part was already moved away (the engine ran in between): kept, not deleted."""
    if os.path.isdir(path) and not os.listdir(path):
        os.rmdir(path)
        return
    n = 1
    while os.path.exists(os.path.join(undo, f"{comp}.made-in-between-{n}")):
        n += 1
    _move(path, os.path.join(undo, f"{comp}.made-in-between-{n}"))


def _put_in_place(paths: Paths, journal: dict):
    """Exchange every part that is not exchanged yet. Every move is one step, so what was done shows in the folders:
    a part of the backup that is no longer in staging is in place."""
    current, staged = _component_paths(paths), _staged_component_paths(paths.staging)
    undo = os.path.join(paths.undo, journal["undo"])
    os.makedirs(undo, exist_ok=True)
    _sync_dir(paths.undo)
    for comp, part in journal["parts"].items():
        dst, src, away = current[comp], staged[comp], os.path.join(undo, comp)
        if comp in journal["finished"] and not (part["new"] and os.path.exists(src))                 and not (part["had"] and not os.path.exists(away)):    # else it was put back since: the folders count
            continue
        if not (part["new"] and not os.path.exists(src)):          # else: in place, only the note was missing
            if part["had"] and not os.path.exists(away) and os.path.exists(dst):
                _move(dst, away)
            elif os.path.exists(dst):
                _set_aside(dst, undo, comp)
            if part["new"]:
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                _move(src, dst)
            elif comp in ("uploads", "chroma"):
                os.makedirs(dst, exist_ok=True)
        journal["finished"].append(comp)
        _save_journal(paths, journal)


def _put_back(paths: Paths, journal: dict):
    """Undo a restore that could not be put in place: the parts of the backup go back to staging (the next start tries
    again), the data that was put aside goes back to its place. Raises BackupError("restore_incomplete") if not
    everything could be moved; the journal stays, and the next start goes on here."""
    current, staged = _component_paths(paths), _staged_component_paths(paths.staging)
    undo = os.path.join(paths.undo, journal["undo"])
    failed = []
    for comp, part in reversed(list(journal["parts"].items())):
        dst, src, away = current[comp], staged[comp], os.path.join(undo, comp)
        try:
            if part["new"] and not os.path.exists(src) and os.path.exists(dst):
                os.makedirs(os.path.dirname(src), exist_ok=True)
                _move(dst, src)
            if part["had"] and os.path.exists(away):
                if os.path.exists(dst):
                    _set_aside(dst, undo, comp)
                _move(away, dst)
        except OSError as e:
            logger.error("Restore: the part '%s' could not be put back: %s", comp, e)
            failed.append(comp)
    if failed:
        raise BackupError("restore_incomplete", "A restore was interrupted and these files are in use: "
                          f"{', '.join(failed)}. Close StarkLLM completely and open it again to finish it. "
                          "Nothing was deleted.")
    with contextlib.suppress(OSError):
        os.remove(os.path.join(paths.staging, JOURNAL))
    _sync_dir(paths.staging)
    for folder in (undo, paths.undo):                              # only when empty
        with contextlib.suppress(OSError):
            os.rmdir(folder)


def _inside_uploads(stored: str) -> Optional[str]:
    """The same path when it is one of the folder of documents, else the one that a file of this name has there. Judged by
    the text alone: a backup can come from somebody else, and what it names is opened and deleted later."""
    flat = str(stored).replace("\\", "/")
    parts = [p for p in flat.split("/")]
    safe = not any(p in ("..", "") or "\x00" in p or ":" in p for p in parts[1:]) and "\x00" not in flat
    here = {settings.UPLOAD_DIR.replace("\\", "/").rstrip("/"), os.path.abspath(settings.UPLOAD_DIR).replace("\\", "/").rstrip("/")}
    if safe and any(flat.startswith(h + "/") for h in here):
        return stored
    tail = [p for p in parts if p not in ("", ".", "..")]
    name = re.sub(r"[\x00:*?\"<>|]", "_", tail[-1]) if tail else "missing"
    folder = ["meetings"] if len(tail) > 1 and tail[-2] == "meetings" else []
    return os.path.join(os.path.abspath(settings.UPLOAD_DIR), *folder, name) if folder else os.path.join(settings.UPLOAD_DIR, name)


def keep_files_inside(db_path: str) -> int:
    """The files of documents and recordings of a backup's database lie in the folder of documents. Returns how many
    entries named another place (a backup of another PC has its folders; one made by a stranger could name any file)."""
    changed = 0
    con = sqlite3.connect(db_path)
    try:
        for table, column in (("documents", "filepath"), ("meeting_recordings", "audio_path")):
            try:
                if column not in {r[1] for r in con.execute(f'PRAGMA table_info("{table}")')}:
                    continue             # SQLite reads the name of a missing column as a text
                rows = con.execute(f'SELECT rowid, "{column}" FROM "{table}" WHERE "{column}" IS NOT NULL').fetchall()
            except sqlite3.DatabaseError:        # no such table, or no database: nothing in it can name a file
                continue
            for rowid, value in rows:
                new = _inside_uploads(value)
                if new != value:
                    con.execute(f'UPDATE "{table}" SET "{column}" = ? WHERE rowid = ?', (new, rowid))
                    changed += 1
        con.commit()
    finally:
        con.close()
    if changed:
        logger.warning("Restore: %d entries named files outside the folder of documents", changed)
    return changed


def stage_restore(path: str, passphrase: str, paths: Paths = None) -> dict:
    """Test the backup, then unpack it next to the data, ready to be put in place. Refuses a backup that fails the test."""
    paths = paths or default_paths()
    if pending_restore(paths) and _load_journal(paths):
        # half of an earlier restore is in place: staging holds the other half
        raise BackupError("restore_pending", "An earlier restore is not finished yet. Close StarkLLM completely and open "
                          "it again, then restore this backup.")
    shutil.rmtree(paths.staging, ignore_errors=True)
    os.makedirs(paths.staging)
    try:
        manifest = extract_backup(path, passphrase, paths.staging)   # authenticates the whole file first
        report = _check_against_manifest(paths.staging, manifest, True)    # the restore test, on the staged files
        # a backup of an older version gets the columns of this one before it is put in place
        from app.db.schema import SchemaFailed, ensure_schema_of_file
        database = _staged_component_paths(paths.staging)["database"]
        try:
            if os.path.exists(database):
                keep_files_inside(database)
                ensure_schema_of_file(database)
        except SchemaFailed as e:
            logger.error("Restore: %s", e)
            raise BackupError("migration", "The backup could not be brought to this version. Nothing was changed.")
        for part in ("uploads", "chroma"):
            os.makedirs(os.path.join(paths.staging, part), exist_ok=True)
        _sync_tree(paths.staging)                                    # on the disk before anything is moved away for it
        _write_durably(os.path.join(paths.staging, "READY"), manifest.get("created") or "")
    except Exception:
        _forget_key(paths.staging)
        shutil.rmtree(paths.staging, ignore_errors=True)
        raise
    report.update(ok=True, staged=True, created=manifest.get("created"), app_version=manifest.get("app_version"))
    return report


def staged_data_key(paths: Paths = None) -> Optional[str]:
    """The data key (base64) of a staged restore, if the backup was protected: the desktop app stores it in the
    Windows key store so the restored data can be opened after the restart."""
    staging = (paths or default_paths()).staging
    if os.path.abspath(staging) in _unpacked_keys:
        return _unpacked_keys[os.path.abspath(staging)].decode("ascii")
    key_file = os.path.join(staging, "protection", "data-key.b64")        # staged by 2.7.0 or older
    if os.path.exists(key_file):
        with open(key_file, "rb") as f:
            return f.read().decode("ascii")
    return None


def pending_restore(paths: Paths = None) -> bool:
    return os.path.exists(os.path.join((paths or default_paths()).staging, "READY"))


def close_vector_stores(under: Optional[str] = None) -> int:
    """Close the open ChromaDB stores of this process (all of them, or the ones in the folder `under`).

    Windows does not let a folder be moved or deleted while a file in it is open (WinError 32); Linux does, so the
    Docker engine never needed this. Dropping the reference to a store is not enough: ChromaDB keeps every store in
    a process-wide cache and its index files stay open until the store's system is stopped. A store that is used
    again later is simply opened again (PersistentClient)."""
    gc.collect()
    closed = 0
    try:
        from chromadb.api.shared_system_client import SharedSystemClient
    except ImportError:
        return 0
    root = os.path.abspath(under) if under else None
    for identifier, system in list(SharedSystemClient._identifier_to_system.items()):
        if root:
            where = os.path.abspath(identifier) if identifier and identifier != "ephemeral" else ""
            try:
                inside = bool(where) and os.path.commonpath([where, root]) == root
            except ValueError:                                     # another drive
                inside = False
            if not inside:
                continue
        with contextlib.suppress(Exception):
            system.stop()
        SharedSystemClient._identifier_to_system.pop(identifier, None)
        SharedSystemClient._identifier_to_refcount.pop(identifier, None)
        closed += 1
    gc.collect()
    return closed


def apply_pending_restore(paths: Paths = None) -> Optional[dict]:
    """Put a staged restore in place. The current data is moved to restore-undo/<time>, not deleted. If a move fails
    (a locked file on Windows) everything is moved back and the restore stays pending for the next start.

    A power cut at any point: the journal in the staging folder says what was planned and what is done, and the next
    start goes on with it (the same undo folder; a part that is in place is never moved away again)."""
    paths = paths or default_paths()
    if not pending_restore(paths):
        return None
    close_vector_stores(paths.root)                                # Windows: open index files cannot be moved
    journal = _load_journal(paths)
    if journal and journal["direction"] == "back":                 # the cut came while putting back: finish that first
        _put_back(paths, journal)
        journal = None
    try:
        journal = journal or _start_journal(paths)
        index_repair.ask_for_check(paths.chroma, "a backup was restored", restored=True)
        _put_in_place(paths, journal)
    except OSError as e:
        logger.error("Restore could not be put in place (%s); putting the current data back", e)
        if journal:
            journal["direction"], journal["finished"] = "back", []
            with contextlib.suppress(OSError):
                _save_journal(paths, journal)
            _put_back(paths, journal)
        raise BackupError("locked_files", "The data files are in use. StarkLLM will put the backup in place the next "
                          "time it starts; close it completely and open it again.")
    result = {"applied": True, "undo": os.path.join(paths.undo, journal["undo"]), "data_key": None}
    in_memory = _unpacked_keys.pop(os.path.abspath(paths.staging), None)
    if in_memory is not None:
        result["data_key"] = in_memory.decode("ascii")
    key_file = os.path.join(paths.protection_dir, "data-key.b64")
    if os.path.exists(key_file):                                   # staged by 2.7.0 or older: it does not stay on the disk
        with open(key_file, "rb") as f:
            result["data_key"] = f.read().decode("ascii")
        os.remove(key_file)
    global waiting_key
    waiting_key = result["data_key"] or waiting_key
    os.remove(os.path.join(paths.staging, "READY"))                # last: until here the next start comes back to this
    _sync_dir(paths.staging)
    shutil.rmtree(paths.staging, ignore_errors=True)
    return result


def discard_undo(paths: Paths = None) -> bool:
    """Delete the data that restores replaced. Refused while a restore is not finished: then this folder holds the
    only copy of data that still has to go back to its place."""
    paths = paths or default_paths()
    if pending_restore(paths) or (paths.database and os.path.isdir(paths.undo) and not os.path.exists(paths.database)):
        raise BackupError("restore_pending", "A restore is not finished yet. Close StarkLLM completely and open it "
                          "again; after that you can delete the copy.")
    existed = os.path.isdir(paths.undo)
    shutil.rmtree(paths.undo, ignore_errors=True)
    return existed
