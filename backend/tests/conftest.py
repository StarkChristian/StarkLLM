"""Shared by all backend tests."""
import sys

import pytest


@pytest.fixture(autouse=True)
def _the_docker_engines_code_runner(monkeypatch):
    """The code runner is the Docker engine's (Linux) and always off on macOS (test_code_runner.py tests that rule with
    the platform set to darwin). Run on a Mac, the tests of the runner itself test it as the Docker engine has it."""
    system = sys.modules.get("app.api.system")
    if sys.platform == "darwin" and system is not None:
        monkeypatch.setattr(system, "RUNNER_PLATFORM", "linux")
