"""SECRET_KEY: no published example key outside development (#576).

SECRET_KEY signs the sessions and is how the desktop app and its engine know each other (core/app_auth.py). The
desktop app always gives its engine a random key of the installation. A run of docker-compose.yml without a SECRET_KEY
in .env got the example key written in that file, which everyone can read; with it anyone could sign a session.

Such an engine does not stop with the update (it would leave the user without StarkLLM): on its first start with the
example key it makes a random key of its own, keeps it in data/engine-secret.key (the data folder outlives updates and
new containers) and uses it from then on, also for the commands run in the same container (app.create_account). The
user signs in once more, as after any new key (docs/docker.md); documents, chats and passwords stay as they are,
nothing stored is encrypted with this key. Phones paired with the engine are paired again.

STARKLLM_ENV=development keeps an example key (a developer's own test run). A key set in .env or by the desktop app
is used as it is. When no key can be stored (a data folder that cannot be written), the engine does not start and
says what to do.
"""
import logging
import os
import secrets
import time

logger = logging.getLogger(__name__)

# published as examples (docker-compose.yml, .env.example of earlier versions)
EXAMPLE_SECRETS = ("starkllm_research_beta_secure_fallback_key", "dev_secret_key_please_change")
FILE_NAME = "engine-secret.key"
MIN_LENGTH = 32


def is_example(key: str) -> bool:
    return (key or "").strip().startswith(EXAMPLE_SECRETS)


def development() -> bool:
    return os.getenv("STARKLLM_ENV", "").strip().lower() == "development"


def _read(path: str) -> str:
    # another process of the same engine may be writing it this moment (the key is written in one piece, but the file
    # exists a moment before)
    for _ in range(40):
        try:
            with open(path, encoding="utf-8") as f:
                key = f.read().strip()
        except FileNotFoundError:
            return ""
        if len(key) >= MIN_LENGTH:
            return key
        time.sleep(0.05)
    raise RuntimeError(f"The key file {path} is damaged (too short). Delete it to get a new key (everyone signs in "
                       "again), or set a SECRET_KEY of your own in .env (docs/docker.md).")


def _store_new(path: str) -> str:
    key = secrets.token_hex(32)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return _read(path)          # another process was first: its key is the one
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(key)
        f.flush()
        os.fsync(f.fileno())
    return key


def settle(key: str, data_dir: str) -> tuple:
    """(the key to use, where it comes from: "set", "example" in development, "stored" when it was read from or
    written to data/engine-secret.key instead of a published example key)."""
    if not is_example(key):
        return key, "set"
    if development():
        return key, "example"
    path = os.path.join(data_dir, FILE_NAME)
    try:
        own = _read(path) or _store_new(path)
    except OSError as e:
        raise RuntimeError(f"SECRET_KEY is a published example key, and this engine could not store a key of its own in "
                           f"{path} ({e}). Set a random SECRET_KEY in .env next to docker-compose.yml "
                           "(docs/docker.md), or STARKLLM_ENV=development for a test run.") from e
    return own, "stored"
