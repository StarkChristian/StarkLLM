"""#563: a local trace of every answer for testers: off by default, sizes, names and times only, never sent anywhere."""
import json

import pytest

from app.core.config import settings
from app.services import chat_trace

from test_chat_pipeline_characterization import LIST_DIR, chat_of, env  # noqa: F401 (env is the fixture)


@pytest.fixture
def api(env, monkeypatch, tmp_path):  # noqa: F811
    from fastapi.testclient import TestClient
    from app.api.auth import create_access_token
    from app.main import app
    monkeypatch.setattr(settings, "CHAT_TRACE_DIR", str(tmp_path / "traces"))
    monkeypatch.setattr(settings, "CHAT_TRACE", False)
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {create_access_token({'sub': env['name']})}"}
    return client, headers, tmp_path / "traces"


def test_off_by_default_nothing_is_written(env, api):  # noqa: F811
    client, headers, folder = api
    env["ask"]("What does the invoice say about the amount?", workspace="letters")
    assert not folder.exists()
    got = client.get("/api/v1/chat/trace", headers=headers).json()
    assert got == {"enabled": False, "answers": []}
    assert client.get("/api/v1/chat/settings", headers=headers).json()["trace"] is False


@pytest.mark.parametrize("stream", [False, True], ids=["json", "stream"])
def test_a_trace_of_each_answer_when_turned_on(env, api, stream):  # noqa: F811
    client, headers, folder = api
    assert client.put("/api/v1/chat/settings", headers=headers, json={"trace": True}).json()["trace"] is True
    question = "What does the invoice say about the amount?"
    r = env["ask"](question, workspace="letters", stream=stream)
    env["ask"]("Which files are in the folder?", workspace="letters", chat_id=chat_of(r), stream=stream,
               extra_tools=[LIST_DIR])
    got = client.get("/api/v1/chat/trace", headers=headers).json()
    assert got["enabled"] is True and len(got["answers"]) == 2
    tools, docs = got["answers"]                                     # newest first
    assert docs["model"] == "test-model" and docs["stream"] is stream and docs["files_read"] == ["Rechnung.txt"]
    for name in ("gather_chat", "retrieve", "fit_prompt", "fit_messages", "call_streamed" if stream else "call_json"):
        assert name in docs["stages_ms"], name
    parts = docs["parts"]
    assert parts["system_lasting"]["tokens"] > 0 and parts["documents"]["chars"] > 0
    assert parts["prompt_tokens_estimated"] > parts["system_lasting"]["tokens"]
    assert docs["answer_chars"] > 0 and docs["total_ms"] >= 0
    assert "ext__c1ab2cd__list_directory" in tools["tools_offered"] and tools["parts"]["history"]["messages"] >= 2
    # never the text of the question, the documents or the answer
    raw = "".join(p.read_text(encoding="utf-8") for p in folder.iterdir())
    for text in (question, "Stadtwerke", "According to"):
        assert text not in raw
    # the user can delete it
    assert client.delete("/api/v1/chat/trace", headers=headers).json() == {"ok": True}
    assert client.get("/api/v1/chat/trace", headers=headers).json()["answers"] == []


def test_a_full_file_is_kept_as_the_one_before(tmp_path, monkeypatch):
    # #639: the newest 200 lines were too few for a long test session; a full file now moves aside instead
    monkeypatch.setattr(settings, "CHAT_TRACE_DIR", str(tmp_path))
    monkeypatch.setattr(chat_trace, "MAX_LINES", 5)
    for i in range(12):
        chat_trace.write(7, {"n": i})
    assert [x["n"] for x in chat_trace.read(7, 50)] == [11, 10, 9, 8, 7, 6, 5]
    assert [x["n"] for x in chat_trace.read(7, 3)] == [11, 10, 9]
    lines = (tmp_path / "user-7.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(x)["n"] for x in lines] == [10, 11]
    older = (tmp_path / "user-7.1.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(x)["n"] for x in older] == [5, 6, 7, 8, 9]
    assert chat_trace.read(8) == []
    chat_trace.clear(7)
    assert chat_trace.read(7) == [] and not list(tmp_path.glob("user-7*"))


def test_the_number_of_answers_per_file_is_a_setting():
    import os
    import subprocess
    import sys
    backend = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    def lines(value):
        env = {k: v for k, v in os.environ.items() if k != "STARKLLM_CHAT_TRACE_LINES"}
        if value is not None:
            env["STARKLLM_CHAT_TRACE_LINES"] = value
        out = subprocess.run([sys.executable, "-c", "from app.core.config import settings; print(settings.CHAT_TRACE_LINES)"],
                             cwd=backend, env=env, capture_output=True, text=True, check=True)
        return int(out.stdout.strip().splitlines()[-1])
    assert lines("5000") == 5000 and lines("3") == 10 and lines(None) == 200


def test_the_environment_switch_turns_it_on_for_every_account(monkeypatch):
    monkeypatch.setattr(settings, "CHAT_TRACE", True)
    assert chat_trace.enabled({}) and chat_trace.enabled({"trace": False})
    monkeypatch.setattr(settings, "CHAT_TRACE", False)
    assert not chat_trace.enabled({}) and chat_trace.enabled({"trace": True})
