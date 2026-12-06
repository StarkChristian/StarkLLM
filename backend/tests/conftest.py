"""A key of its own for the tests: with the published example key the engine takes no session that names no password, and
app_auth answers nothing. Tests about that key set it themselves."""
import os

os.environ.setdefault("SECRET_KEY", "tests-" + "0" * 58)
