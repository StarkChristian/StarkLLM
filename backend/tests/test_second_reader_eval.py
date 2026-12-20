"""tools/eval_second_reader.py: the measurement on a device, here against a fake Ollama on this PC."""
import http.server
import importlib.util
import json
import pathlib
import threading
from types import SimpleNamespace

import pytest

spec = importlib.util.spec_from_file_location("eval_second_reader", pathlib.Path(__file__).parent.parent / "tools" / "eval_second_reader.py")
E = importlib.util.module_from_spec(spec)
spec.loader.exec_module(E)

TEXT = ("Alderwick Furniture Ltd\n\nDate: 25 June 2027\nInvoice number: PT-27-59723\n\nThe total of $1,654.47 is split:\n\n"
        "Instalment 1  9 July 2027  $551.49\nInstalment 2  9 August 2027  $551.49\n")


def letter(i, part="dev", **more):
    return {"id": f"{part}-{i}", "lang": "en", "part": part, "text": TEXT, "currency": "USD", "not_scored": [], "unsure_ok": [],
            "gold": {"kind": ["invoice"], "sender": "Alderwick Furniture Ltd", "letter_date": "2027-06-25", "amount_due": ["551.49", "1654.47"],
                     "deadlines": [{"date": "2027-07-09"}, {"date": "2027-08-09"}], "optional_dates": [], "objection": None, "appointment": None,
                     "references": [{"value": "PT-27-59723"}]}, **more}


@pytest.fixture
def ollama():
    class Handler(http.server.BaseHTTPRequestHandler):
        asked, tags = [], [{"name": "small:7b", "digest": "abc"}, {"name": "far:cloud", "digest": "d"},
                           {"name": "alias:latest", "digest": "e", "remote_host": "https://ollama.com"}]
        answer = {"sender": "Alderwick Furniture Ltd", "letter_date": "25 June 2027", "amount_due": "$1,654.47",
                  "deadlines": ["9 July 2027", "9 August 2027", "1 January 2030"], "references": ["PT-27-59723"]}

        def log_message(self, *a):
            pass

        def reply(self, data):
            body = json.dumps(data).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            self.reply({"models": Handler.tags} if self.path == "/api/tags" else {"version": "0.20"})

        def do_POST(self):
            Handler.asked.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.reply({"message": {"content": json.dumps(Handler.answer)}})
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    Handler.url = f"http://127.0.0.1:{server.server_port}"
    yield Handler
    server.shutdown()


def run(tmp_path, ollama, items, *more, model="small:7b"):
    file = tmp_path / "letters.jsonl"
    file.write_text("".join(json.dumps(i) + "\n" for i in items), encoding="utf-8")
    rows = E.main([str(file), "--model", model, "--out", str(tmp_path / "out"), "--url", ollama.url, "--pause", "0", "--max-temp", "999", *more])
    return rows, (tmp_path / "out" / "report.txt").read_text(encoding="utf-8")


def test_rules_and_second_reader_side_by_side(tmp_path, ollama):
    rows, report = run(tmp_path, ollama, [letter(1), letter(2, "public")])
    per = rows[0][1]
    assert per["rules"]["deadlines"]["missing"] == 2 and per["second"]["deadlines"]["check_right"] == 2
    assert per["second"]["deadlines"]["wrong"] == 0, "the invented date of 2030 came out"
    assert per["second"]["sender"]["right"] == per["rules"]["sender"]["right"] == 1
    assert "== dev: 1 letters" in report and "== public: 1 letters" in report and "median" in report
    for name in ("pred-rules.jsonl", "pred-second.jsonl"):
        lines = (tmp_path / "out" / name).read_text(encoding="utf-8").splitlines()
        assert len(lines) == 2 and set(json.loads(lines[0])["fields"]) >= {"deadlines", "amount_due", "scam", "references"}


def test_only_the_text_is_sent_and_in_the_apps_form(tmp_path, ollama):
    run(tmp_path, ollama, [letter(1)])
    assert len(ollama.asked) == 2
    for body in ollama.asked:
        assert "1654.47" not in json.dumps(body), "an expected value was sent"
        assert body["format"]["properties"]["amount_due"] == {"type": "string"} and body["stream"] is False


def test_a_stopped_run_goes_on_and_the_score_needs_no_model(tmp_path, ollama):
    run(tmp_path, ollama, [letter(1)])
    run(tmp_path, ollama, [letter(1), letter(2)])
    assert len(ollama.asked) == 4
    rows, _ = run(tmp_path, ollama, [letter(1), letter(2), letter(3)], "--score-only")
    assert len(ollama.asked) == 4 and len(rows) == 2


def test_a_hidden_letter_is_refused_before_anything_is_asked(tmp_path, ollama):
    with pytest.raises(SystemExit, match="hidden"):
        run(tmp_path, ollama, [letter(1), letter(2, "hidden")])
    assert ollama.asked == []


@pytest.mark.parametrize("model", ["far:cloud", "alias", "missing:7b"])
def test_a_cloud_or_missing_model_is_refused(tmp_path, ollama, model):
    with pytest.raises(SystemExit):
        run(tmp_path, ollama, [letter(1)], model=model)
    assert ollama.asked == []


def test_an_ollama_elsewhere_is_refused(tmp_path, ollama):
    ollama.url = "http://192.0.2.1:11434"
    with pytest.raises(SystemExit, match="this PC"):
        run(tmp_path, ollama, [letter(1)])


def test_answers_of_another_model_are_not_mixed(tmp_path, ollama):
    run(tmp_path, ollama, [letter(1)])
    ollama.tags[0]["digest"] = "other"
    with pytest.raises(SystemExit, match="another"):
        run(tmp_path, ollama, [letter(1)])
    ollama.tags[0]["digest"] = "abc"


def test_a_hot_card_stops_the_run(tmp_path, ollama, monkeypatch):
    monkeypatch.setattr(E, "gpu_temperature", lambda: 80)
    file = tmp_path / "l.jsonl"
    file.write_text(json.dumps(letter(1)) + "\n", encoding="utf-8")
    rows = E.main([str(file), "--model", "small:7b", "--out", str(tmp_path / "out"), "--url", ollama.url, "--pause", "0"])
    assert rows == [] and ollama.asked == [] and "STOPPED" in (tmp_path / "out" / "report.txt").read_text(encoding="utf-8")


def test_what_nobody_can_know_is_wrong_when_shown_as_sure():
    item = letter(1, unsure_ok=["amount_due"])
    c = E.outcomes(item, "amount_due", ([{"value": "551.49 USD", "number": "551.49", "currency": "USD"}], []))
    assert c["wrong"] == 1 and c["labelled"] == 0
    c = E.outcomes(item, "amount_due", ([], [{"value": "551.49 USD", "number": "551.49", "currency": "USD"}]))
    assert c["wrong"] == 0


def test_intervals():
    lo, hi = E.wilson(25, 120)
    assert 0.14 < lo < 0.15 and 0.28 < hi < 0.30 and E.wilson(0, 0) == (0.0, 1.0)


@pytest.mark.parametrize("said,degrees", [("38\n", 38), ("38.19\n", 38), ("45\n83.5\n", 83), ("[N/A]\n61.0\n", 61), ("[N/A]\n", None), ("", None)])
def test_the_temperature_is_read_with_and_without_decimals(monkeypatch, said, degrees):
    """MSI, 20 December 2026: nvidia-smi wrote "38.19" there, which was read as no temperature at all."""
    monkeypatch.setattr(E.shutil, "which", lambda name: "nvidia-smi")
    monkeypatch.setattr(E.subprocess, "run", lambda *a, **k: SimpleNamespace(stdout=said, returncode=0))
    assert E.gpu_temperature() == degrees
