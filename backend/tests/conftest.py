"""Shared by all backend tests.

A key of its own for the tests: with the published example key the engine takes no session that names no password, and
app_auth answers nothing. Tests about that key set it themselves."""
import os
import sys

import pytest

os.environ.setdefault("SECRET_KEY", "tests-" + "0" * 58)


@pytest.fixture(autouse=True)
def _the_docker_engines_code_runner(monkeypatch):
    """The code runner is the Docker engine's (Linux) and always off on macOS (test_code_runner.py tests that rule with
    the platform set to darwin). Run on a Mac, the tests of the runner itself test it as the Docker engine has it."""
    system = sys.modules.get("app.api.system")
    if sys.platform == "darwin" and system is not None:
        monkeypatch.setattr(system, "RUNNER_PLATFORM", "linux")
