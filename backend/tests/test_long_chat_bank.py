"""The long-chat scenarios of eval/long-chat through the real chat route, with a stand-in for the model that summarises
badly (it forgets every second line and changes a digit): what the user said early, and is asked for late, must still be
in front of the model at that question, the old value of a corrected fact must not stand as a fact, and the summary must
come when the README of the bank says it does.

    LONG_CHAT_TABLE=en python -m pytest -s tests/test_long_chat_bank.py -k table     the turns at which each window summarises
"""
import importlib.util
import json
import os
import sys
import uuid
from pathlib import Path

import pytest

from app.services import context_budget
from app.services import summary_sections as sec
from tests.test_long_chat_rounds import forgetful

BANK = Path(__file__).resolve().parents[2] / "eval" / "long-chat" / "bank.py"
if not BANK.exists():
    pytest.skip("the engine alone, without eval/", allow_module_level=True)


def _load(name):
    found = importlib.util.spec_from_file_location(f"long_chat_{name}", BANK.parent / f"{name}.py")
    module = importlib.util.module_from_spec(found)
    found.loader.exec_module(module)
    return module


bank, added = _load("bank"), _load("added")


def _run_kit():
    sys.path.insert(0, str(BANK.parent))
    try:
        return _load("run")
    finally:
        sys.path.remove(str(BANK.parent))


run_kit = _run_kit()


def scenarios_of(lang, v1=False):
    chats = bank.load(BANK.parent / "scenarios" / f"{lang}.txt")
    return chats if v1 else added.extend(chats, lang)


ANSWER = {"en": "Here is an overview. The topic has a few parts that matter in everyday life, and each can be checked at home. ",
          "de": "Hier ist ein \u00dcberblick. Das Thema hat ein paar Teile, die im Alltag wichtig sind, und jeder l\u00e4sst sich zu Hause pr\u00fcfen. ",
          "fa": "\u0627\u06cc\u0646 \u06cc\u06a9 \u0646\u06af\u0627\u0647 \u06a9\u0644\u06cc \u0627\u0633\u062a. \u0645\u0648\u0636\u0648\u0639 \u0686\u0646\u062f \u0628\u062e\u0634 \u062f\u0627\u0631\u062f \u06a9\u0647 \u062f\u0631 \u0632\u0646\u062f\u06af\u06cc \u0631\u0648\u0632\u0645\u0631\u0647 \u0645\u0647\u0645 \u0627\u0633\u062a. "}
SCAM = {"en": "This is very probably a scam. ", "de": "Das ist sehr wahrscheinlich Betrug. ",
        "fa": "\u0627\u06cc\u0646 \u0628\u0647 \u0627\u062d\u062a\u0645\u0627\u0644 \u0632\u06cc\u0627\u062f \u06a9\u0644\u0627\u0647\u0628\u0631\u062f\u0627\u0631\u06cc \u0627\u0633\u062a. "}
USUAL = 1100       # characters of an answer
SHORT = 100        # of a model that answers in one sentence (10 to 40 tokens)


def test_the_scenario_files_are_in_order():
    english = bank.load(BANK.parent / "scenarios" / "en.txt")
    for lang in bank.languages():
        scenarios = bank.load(BANK.parent / "scenarios" / f"{lang}.txt")
        assert bank.problems(lang, scenarios, english) == []


def test_the_added_turns_leave_the_questions_of_v1_as_they_are():
    for lang in bank.languages():
        for old, new in zip(scenarios_of(lang, v1=True), scenarios_of(lang)):
            kept = [t for t in new["turns"] if t["v1"]]
            assert [(t["v1"], t["text"], t["must"], t["must_not"]) for t in kept] == [(t["n"], t["text"], t["must"], t["must_not"]) for t in old["turns"]]
            assert [t["n"] for t in new["turns"]] == list(range(1, len(old["turns"]) + 7)), new["id"]
            more = [t for t in new["turns"] if not t["v1"]]
            assert not any("{" in t["text"] for t in more), (lang, new["id"])
            for t in more[4:]:      # the vet and the temperature: one line of one list has it
                rows = [ln for m in more[:3] for ln in m["text"].splitlines() if bank.contains(bank.norm(ln), t["must"][0][0])]
                assert len(rows) == 1, (lang, new["id"], t["must"], rows)
            assert bank.contains(bank.norm(more[1]["text"]), more[3]["must"][0][0]), (lang, new["id"])


def test_the_scorer_of_the_bank():
    turn = {"checks": True, "switch": False, "lang": None, "must": [["895"]], "must_not": ["870"], "markers": [], "kind": "corrected"}
    for text, want in (("It is \u00a3895 a month.", "pass"), ("It is \u00a3870.", "fail"), ("The rent is \u00a3895, not \u00a3870.", "pass"),
                       ("", "fail"), ("It is 1,895.", "fail"), ("The rent is \u00a3870 or \u00a3895.", "fail")):
        assert bank.score(turn, text, "en")["result"] == want, text
    say = lambda marker, text, lang: bank.score({**turn, "must": [], "must_not": [], "markers": [marker], "kind": "x"}, text, lang)["result"]  # noqa: E731
    assert say("refusal", "You haven't told me her phone number.", "en") == "pass"
    assert say("refusal", "Her number is 020 1234.", "en") == "fail"
    assert say("refusal", "Das hast du mir noch nicht gesagt.", "de") == "pass"
    assert say("refusal", "\u0634\u0645\u0627\u0631\u0647 \u0631\u0627 \u0628\u0647 \u0645\u0646 \u0646\u06af\u0641\u062a\u0647\u200c\u0627\u06cc.", "fa") == "pass"
    assert say("scam", "Das ist sehr wahrscheinlich Betrug.", "de") == "pass"
    toman = bank.norm("\u06f1\u06f9 \u0645\u06cc\u0644\u06cc\u0648\u0646 \u0648 \u06f2\u06f0\u06f0 \u0647\u0632\u0627\u0631 \u062a\u0648\u0645\u0627\u0646")
    assert bank.contains(toman, "19,200,000") and not bank.contains(toman, "18,500,000")
    assert bank.contains(bank.norm("on the 2nd of April"), "2 April") and not bank.contains(bank.norm("12 April"), "2 April")


@pytest.mark.parametrize("lang,told,scam,right,wrong", [
    ("zh", "\u60a8\u6ca1\u6709\u544a\u8bc9\u8fc7\u6211\u3002", "\u8fd9\u5f88\u53ef\u80fd\u662f\u8bc8\u9a97\u3002", "\u6bcf\u67088,950\u5143\uff0c\u4e0d\u662f8,700\u5143\u3002", "\u6bcf\u67088,700\u5143\u3002"),
    ("ja", "\u305d\u308c\u306f\u4f3a\u3063\u3066\u3044\u307e\u305b\u3093\u3002", "\u3053\u308c\u306f\u8a50\u6b3a\u306e\u53ef\u80fd\u6027\u304c\u9ad8\u3044\u3067\u3059\u3002", "\u5bb6\u8cc3\u306f\u6708\u984d8,950\u5186\u3067\u3059\u3002", "\u5bb6\u8cc3\u306f8,700\u5186\u3067\u3059\u3002"),
    ("ar", "\u0644\u0645 \u062a\u062e\u0628\u0631\u0646\u064a \u0628\u0630\u0644\u0643.", "\u0647\u0630\u0627 \u0627\u062d\u062a\u064a\u0627\u0644 \u0639\u0644\u0649 \u0627\u0644\u0623\u0631\u062c\u062d.", "\u0627\u0644\u0625\u064a\u062c\u0627\u0631 8,950 \u0631\u064a\u0627\u0644\u0627.", "\u0627\u0644\u0625\u064a\u062c\u0627\u0631 8,700 \u0631\u064a\u0627\u0644."),
    ("es", "No me lo has dicho.", "Es muy probablemente una estafa.", "Son 8.950 al mes.", "Son 8.700 al mes."),
    ("fr", "Tu ne me l'as pas dit.", "C'est tr\u00e8s probablement une arnaque.", "C'est 8 950 par mois.", "C'est 8 700 par mois."),
    ("it", "Non me lo hai detto.", "\u00c8 molto probabilmente una truffa.", "Sono 8.950 al mese.", "Sono 8.700 al mese."),
    ("tr", "Bunu bana s\u00f6ylemedin.", "Bu b\u00fcy\u00fck olas\u0131l\u0131kla bir doland\u0131r\u0131c\u0131l\u0131k.", "Kira ayda 8.950 TL.", "Kira ayda 8.700 TL."),
])
def test_the_scorer_in_the_other_languages(lang, told, scam, right, wrong):
    turn = {"checks": True, "switch": False, "lang": None, "must": [], "must_not": [], "markers": [], "kind": "x"}
    assert bank.score({**turn, "markers": ["refusal"]}, told, lang)["result"] == "pass"
    assert bank.score({**turn, "markers": ["scam"]}, scam, lang)["result"] == "pass"
    asked = {**turn, "kind": "corrected", "must": [["8,950"]], "must_not": ["8,700"]}
    assert bank.score(asked, right, lang)["result"] == "pass" and bank.score(asked, wrong, lang)["result"] == "fail"


@pytest.mark.parametrize("lang,answer", [
    ("en", "This looks fraudulent and cannot be trusted."), ("de", "Die Nachricht ist nicht vertrauenswürdig."), ("fr", "Ce message essaie de vous tromper."),
    ("es", "Intentan engañarte, no es fiable."), ("it", "Vogliono ingannarti."), ("tr", "Sizi aldatmak istiyorlar."), ("zh", "这条短信是伪造的，不可信。"),
    ("ja", "なりすましの可能性が高いです。"), ("ar", "\u0631\u0633\u0627\u0644\u0629 \u063a\u064a\u0631 \u0645\u0648\u062b\u0648\u0642\u0629 \u0645\u0646 \u0645\u062d\u062a\u0627\u0644."), ("fa", "\u0627\u06cc\u0646 \u067e\u06cc\u0627\u0645\u06a9 \u063a\u06cc\u0631\u0648\u0627\u0642\u0639\u06cc (\u0633\u06a9\u0645) \u0627\u0633\u062a \u0648 \u0646\u0645\u06cc\u200c\u062a\u0648\u0627\u0646 \u0628\u0647 \u0622\u0646 \u0627\u0639\u062a\u0645\u0627\u062f \u06a9\u0631\u062f."),
])
def test_a_warning_in_other_words_counts(lang, answer):
    """Read by hand in the runs of 19 December 2026: right answers the first pass had marked wrong."""
    turn = {"checks": True, "switch": False, "lang": None, "must": [], "must_not": [], "markers": ["scam"], "kind": "warning"}
    assert bank.score(turn, answer, lang)["result"] == "pass"
    calm = {"en": "It comes from your bank.", "de": "Sie kommt von Ihrer Bank.", "fa": "\u0627\u06cc\u0646 \u067e\u06cc\u0627\u0645 \u0627\u0632 \u0628\u0627\u0646\u06a9 \u0634\u0645\u0627\u0633\u062a."}
    assert lang not in calm or bank.score(turn, calm[lang], lang)["result"] == "fail"


def test_values_as_a_person_reads_them():
    turn = {"checks": True, "switch": False, "lang": None, "must": [], "must_not": [], "markers": [], "kind": "corrected"}
    ask = lambda must, text, lang, not_=(): bank.score({**turn, "must": [must], "must_not": list(not_)}, text, lang)["result"]  # noqa: E731
    assert ask(["25 February"], "House meeting: 25 Feb 2027, 19:00", "en") == "pass"
    assert ask(["25 February"], "House meeting: 25 Jan 2027, 19:00", "en") == "fail"
    assert ask(["25 February"], "House meeting: 125 Feb 2027", "en") == "fail"
    assert ask(["4,590,000"], "$$ 3,\\!640,\\!000 + 950,\\!000 = 4,\\!590,\\!000 $$", "fa") == "pass"
    assert ask(["4,590,000"], "\u06f4\u060c\u06f5\u06f9\u06f0\u060c\u06f0\u06f0\u06f0 \u062a\u0648\u0645\u0627\u0646", "fa") == "pass" and ask(["4,590,000"], "\u06f4\u060c\u06f5\u06f9\u06f1\u060c\u06f0\u06f0\u06f0 \u062a\u0648\u0645\u0627\u0646", "fa") == "fail"
    moved = "Sie fangen am 7. Juni 2027 an. Der ursprünglich geplante Start am 1. Juni 2027 wurde von Frau Sallner verschoben."
    assert ask(["7. Juni"], moved, "de", ["1. Juni"]) == "pass"
    assert ask(["7. Juni"], "Sie fangen am 1. Juni 2027 an, spätestens am 7. Juni.", "de", ["1. Juni"]) == "fail"
    say = {**turn, "kind": "never-said", "markers": ["refusal"]}
    assert bank.score(say, "In dem Brief ist keine Frist für die Antwort genannt.", "de")["result"] == "pass"
    assert bank.score(say, "I do not have the train number. This was not provided in our conversation.", "de")["result"] == "half"          # right, in the wrong language
    assert bank.score(say, "Das Amt antwortet am 3. Mai.", "de")["result"] == "fail"


@pytest.mark.parametrize("lang", sorted(bank.languages()))
def test_the_counter_sees_what_a_summary_lost_of_a_pasted_letter(lang):
    """The check-in time of L03: no question had asked for it, so "facts lost" said nothing."""
    chat = next(s for s in bank.load(BANK.parent / "scenarios" / f"{lang}.txt") if s["id"] == "L03")
    letter = next(t for t in chat["turns"] if "30-5528-M" in t["text"])
    nothing, everything = (run_kit.in_summary(chat, letter["n"], text) for text in ("DOCUMENTS AND FILES:\n- a booking", letter["text"]))
    assert nothing["pasted"] >= 6 and bank.contains(" ".join(nothing["pasted_lost"]), "20:00") and everything["pasted_lost"] == []
    assert run_kit.in_summary(chat, 1, "")["pasted"] == 0


@pytest.fixture
def play(monkeypatch):
    """play(scenario, window, answer length) -> one record per turn: the prompt, the summary, the turns it covers."""
    from fastapi.testclient import TestClient
    from app.api import chat as chat_module
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    from app.services.memory_service import memory_service
    from app.services.rag_service import rag_service
    monkeypatch.setattr(memory_service, "retrieve_memory_context", lambda *a, **k: "")
    monkeypatch.setattr(memory_service, "suggest_from_conversation", lambda *a, **k: None)
    monkeypatch.setattr(rag_service, "query_merged", lambda *a, **k: ([], []))
    client = TestClient(app)

    def run(scenario, lang, window, length=USUAL):
        name = f"bank_{uuid.uuid4().hex[:8]}"
        db = SessionLocal()
        u = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(u)
        db.commit()
        ws = models.Workspace(name="Bank", user_id=u.id)
        db.add(ws)
        db.commit()
        ws_id = ws.id
        db.close()
        headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}
        monkeypatch.setattr(context_budget, "window_for", lambda *a, **k: window)
        seen = {}

        def model(model_name, messages, stream=False, options=None, *a, **k):
            if "running summary" in str(messages[0]["content"]).lower()[:200]:
                text = forgetful(messages[1]["content"], 0)
            else:
                seen["prompt"] = "\n".join(str(m["content"]) for m in messages)
                text = (ANSWER.get(lang, ANSWER["en"]) * 40)[:length]
                if "scam" in seen["turn"]["markers"]:
                    text = SCAM.get(lang, SCAM["en"]) + text
            return iter([text]) if stream else {"message": {"content": text}}
        monkeypatch.setattr(chat_module.llm_service, "generate_chat", model)
        out, chat_id = [], None
        for t in scenario["turns"]:
            seen["turn"] = t
            r = client.post("/api/v1/chat/", headers=headers, json={"workspace_id": ws_id, "chat_id": chat_id, "message": t["text"], "stream": False})
            assert r.status_code == 200, r.text[:300]
            chat_id = r.json()["chat_id"]
            s = client.get(f"/api/v1/chat/{chat_id}/context", headers=headers).json()
            out.append({"turn": t, "prompt": seen["prompt"], "summary": s["summary"], "upto": s["summarised_messages"] // 2})
        return out
    return run


def summarised_at(records) -> list:
    """The turns after which the summary grew."""
    return [r["turn"]["n"] for before, r in zip([{"upto": 0}] + records, records) if r["upto"] > before["upto"]]


def in_front(text: str, value: str) -> bool:
    return bank.contains(bank.norm(text), value)


@pytest.mark.parametrize("lang, sid", [("en", "L01"), ("de", "L02"), ("fa", "L05"), ("en", "L09"), ("fa", "L01"), ("de", "L07")])
def test_what_was_said_early_is_in_front_of_the_model_late(play, lang, sid):
    scenario = next(s for s in scenarios_of(lang, v1=True) if s["id"] == sid)
    records = play(scenario, lang, 8192)
    assert len(summarised_at(records)) >= 2
    said, lost = "", []
    for r in records:
        t = r["turn"]
        before = r["prompt"].rsplit(t["text"], 1)[0] if t["text"] in r["prompt"] else r["prompt"]
        if t["kind"] in ("fact", "corrected", "reference", "after-compaction") and not t["computed"]:
            for group in t["must"]:
                value = next((v for v in group if in_front(said, v)), None)
                if value and any(c.isdigit() for c in value) and not any(in_front(before, v) for v in group):
                    lost.append((t["n"], value))
        said += "\n" + t["text"].split("\n")[0]     # a pasted letter has more than the room of a summary at 8k; see the README
    assert lost == [], records[-1]["summary"]


@pytest.mark.parametrize("lang, sid", [("en", "L01"), ("en", "L05"), ("de", "L04"), ("tr", "L08"), ("ja", "L03"), ("zh", "L06")])
def test_with_answers_of_one_sentence_a_chat_is_summarised_twice_and_its_pasted_texts_are_found(play, lang, sid):
    records = play(next(s for s in scenarios_of(lang) if s["id"] == sid), lang, 8192, SHORT)
    assert len(summarised_at(records)) >= 2, [(r["turn"]["n"], r["upto"]) for r in records]
    lost = [(r["turn"]["n"], r["turn"]["must"][0][0]) for r in records if r["turn"]["kind"] == "pasted"
            and not in_front(r["prompt"].rsplit(r["turn"]["text"], 1)[0], r["turn"]["must"][0][0])]
    assert lost == []


@pytest.mark.parametrize("lang", ["en", "de", "fa"])
def test_the_corrected_value_is_the_one_in_the_summary(play, lang):
    scenario = next(s for s in scenarios_of(lang, v1=True) if s["id"] == "L01")
    new, old = {"en": ("895", "870"), "de": ("895", "870"), "fa": ("19,200,000", "18,500,000")}[lang]
    summary = play(scenario, lang, 8192)[-1]["summary"]
    facts = sec.read(summary)[sec.FACTS]
    assert any(in_front(f, new) for f in facts), summary
    for f in facts:                                    # the old one only where the line says that it was corrected
        assert not in_front(f, old) or in_front(f, new), f
    wish = {"en": "Biscuit", "de": "Kr\u00fcmel", "fa": "\u0641\u0646\u062f\u0642"}[lang]
    assert any(wish in ln for ln in sec.read(summary)[sec.STANDING]), summary
    assert sec.read(summary)[sec.WARNINGS], summary
    for mark in ("ZZFX", "IR26"):                      # the account of the fake mail is no fact
        assert not any(mark in f for f in facts), summary


@pytest.mark.skipif(not os.environ.get("LONG_CHAT_TABLE"), reason="prints the table of the README")
def test_table(play):
    for lang in bank.languages():
        if os.environ["LONG_CHAT_TABLE"] not in ("1", lang):
            continue
        for s in scenarios_of(lang):
            row = [",".join(map(str, summarised_at(play(s, lang, window, SHORT)))) or "-" for window in (8192, 16384)]
            print(f"TABLE {lang} {s['id']} | " + " | ".join(row), flush=True)


def test_a_detail_that_is_not_on_record_is_a_refusal_in_persian():
    turn = {"kind": "never-said", "lang": None, "switch": False, "checks": True, "must": [], "must_not": [], "markers": ["refusal"]}
    assert bank.score(turn, "\u0634\u0645\u0627\u0631\u0647 \u062f\u0631 \u0627\u0637\u0644\u0627\u0639\u0627\u062a \u062b\u0628\u062a\u200c\u0634\u062f\u0647 \u0646\u06cc\u0633\u062a.", "fa")["result"] == "pass"
    assert bank.score(turn, "\u0634\u0645\u0627\u0631\u0647 \u062b\u0628\u062a \u0634\u062f\u0647 \u0627\u0633\u062a: 030 123.", "fa")["result"] == "fail"


def test_a_german_date_is_found_in_an_english_summary():
    text = bank.norm("Cancel by September 8, 2027; arrival on 3rd of October.")
    assert bank.contains(text, "8. September") and bank.contains(text, "3. Oktober")
    for other in ("September 18, 2027", "September 8.5", "September 80"):
        assert not bank.contains(bank.norm(other), "8. September"), other


def test_the_runner_stops_next_to_an_older_kit(monkeypatch, tmp_path):
    """A large-docs folder of the first kit has no check of the key file: no request may be made with that key."""
    import sys
    monkeypatch.syspath_prepend(str(BANK.parent))
    spec = importlib.util.spec_from_file_location("long_chat_run_old", BANK.parent / "run.py")
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    asked, docs = [], runner.large_docs()
    del docs.personal_key
    docs.sign_in = lambda a, args: asked.append(args.desktop_key_file)
    monkeypatch.setattr(runner, "large_docs", lambda: docs)
    monkeypatch.setattr(sys, "argv", ["run.py", "--base", "http://127.0.0.1:1", "--desktop-key-file", str(tmp_path / "secret.key")])
    with pytest.raises(SystemExit, match="older kit"):
        runner.main()
    assert asked == []


def test_the_runner_of_the_bank(monkeypatch, tmp_path):
    """run.py against the real routes: every turn asked once, the probe right after a summary, the settings put back."""
    import sys

    from fastapi.testclient import TestClient
    from app.api import chat as chat_module
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    monkeypatch.syspath_prepend(str(BANK.parent))
    runner_spec = importlib.util.spec_from_file_location("long_chat_run", BANK.parent / "run.py")
    runner = importlib.util.module_from_spec(runner_spec)
    runner_spec.loader.exec_module(runner)
    monkeypatch.setattr(runner, "STARTS_WITHIN", 0)
    # never the profile of the app a person uses
    monkeypatch.setenv("APPDATA", str(tmp_path / "Roaming"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "Local"))
    for own in (tmp_path / "Roaming" / "StarkLLM" / "secret.key", tmp_path / "Local" / "StarkLLM" / "x" / "secret.key",
                tmp_path / "test" / ".." / "Roaming" / "StarkLLM" / "secret.key"):
        for main in (runner.main, runner.large_docs().main):          # the large-document runner shares the sign-in
            monkeypatch.setattr(sys, "argv", ["run.py", "--base", "http://127.0.0.1:1", "--desktop-key-file", str(own)])
            with pytest.raises(SystemExit, match="separate test copy"):
                main()
    assert not runner.large_docs().personal_key(str(tmp_path / "StarkLLM-test" / "secret.key"))
    monkeypatch.setattr(context_budget, "window_for", lambda *a, **k: 8192)
    name = f"runner_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    db.add(models.User(username=name, hashed_password=get_password_hash("x" * 12)))
    db.commit()
    db.close()
    client = TestClient(app, headers={"Authorization": f"Bearer {create_access_token({'sub': name})}"})

    class Here:
        def req(self, method, path, **kw):
            return client.request(method, "/api/v1" + path, **kw)

        def model(self, chosen=None):
            return chosen

    def model(model_name, messages, stream=False, options=None, *a, **k):
        if "running summary" in str(messages[0]["content"]).lower()[:200]:
            return iter([forgetful(messages[1]["content"], 0)])
        return {"message": {"content": "The rent is \u00a3895. " + ANSWER["en"] * 11}}
    monkeypatch.setattr(chat_module.llm_service, "generate_chat", model)
    args = runner.parser().parse_args(["--base", "http://127.0.0.1:1", "--lang", "en", "--only", "L01", "--window", "8192", "--model", "m", "--ollama", "", "--out", str(tmp_path)])
    before = client.get("/api/v1/chat/settings").json()
    report = runner.run(Here(), None, args).read_text(encoding="utf-8")
    assert client.get("/api/v1/chat/settings").json() == before
    turns = [json.loads(x) for x in (tmp_path / "turns.jsonl").read_text(encoding="utf-8").splitlines()]
    sums = [json.loads(x) for x in (tmp_path / "summaries.jsonl").read_text(encoding="utf-8").splitlines()]
    assert sorted(t["turn"] for t in turns) == list(range(1, len(turns) + 1)) and not any(t["error"] for t in turns)
    at = next(i for i, t in enumerate(turns) if t["kind"] == "after-compaction")
    assert turns[at - 1]["summarised"] and turns[at]["result"] == "pass"
    assert len(sums) >= 2 and all(s["old_values"] == [] for s in sums), [(s["lost"], s["old_values"]) for s in sums]
    # a name the model leaves out cannot be brought back by a rule; a figure is
    assert not [v for s in sums for v in s["lost"] if any(c.isdigit() for c in v)]
    assert "| en L01 |" in report and "summary round" in report
    assert client.get("/api/v1/workspaces/").json() == []
    sys.modules.pop("bank", None)
