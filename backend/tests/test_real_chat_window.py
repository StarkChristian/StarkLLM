"""The retrieval plan and the chat's real window (Line R, Topol 2.9.0): with a context size chosen in Settings the chat
runs in that window, but the plan was made for the engine's largest one, so a workspace read whole was cut down to fit
afterwards, from its last file by name, and only the engine log said so. Now the plan uses the chosen window, the trim
leaves out the search's lowest ranked passages first, and the user is told which documents were left out."""
import pytest

from app.services import chat_settings, context_budget as cb, left_out_notice, retrieval_plan
from app.services.chat_pipeline.answer_text import APP_LANGUAGES
from app.services.untrusted import BEGIN_DATA, END_DATA

FILES = [f"{c}_letter.txt" for c in "abcdefghijklmnopqrst"]   # a workspace read whole: in document order, by name


def _passage(name: str, chars: int = 2400) -> str:
    return f"[Document: {name} (Chunk 1)]\n" + ("Betrag Frist Konto " * (chars // 19))


def _prompt(question: str = "Bis wann muss ich die Gasrechnung zahlen?"):
    body = "\n\n".join(_passage(f) for f in FILES)
    system = f"RULES before\n<<<{BEGIN_DATA}>>>\n{body}\n<<<{END_DATA}>>>\nRULES after"
    return [{"role": "system", "content": system}, {"role": "user", "content": question}]


def _order(best_first):
    """{label: (place in the search, file)} as chat.py records it: the search's hits first, then the other pieces."""
    rest = [f for f in FILES if f not in best_first]
    return {f"{f} (Chunk 1)": (i, f) for i, f in enumerate(list(best_first) + rest)}


def test_window_8192_a_whole_workspace_keeps_the_best_matches_and_names_what_was_left_out(caplog):
    caplog.set_level("DEBUG", logger="app.services.context_budget")
    order = _order(["t_letter.txt", "m_letter.txt"])   # the best match sorts last by name
    numbers = {}
    out = cb.fit_chat_messages(_prompt(), 8192, numbers=numbers, order=order)
    system = out[0]["content"]
    assert "[Document: t_letter.txt (Chunk 1)]" in system and "[Document: m_letter.txt (Chunk 1)]" in system
    left = numbers["documents_left_out"]
    assert left and "t_letter.txt" not in left and "m_letter.txt" not in left
    assert all(f"[Document: {f} (Chunk 1)]" not in system for f in left)
    assert "could not be given to you in full" in system and ", ".join(left) in system   # the model is told
    assert out[-1]["content"] == "Bis wann muss ich die Gasrechnung zahlen?"
    assert any(r.levelname == "DEBUG" and left[0] in r.getMessage() for r in caplog.records)  # for testers' logs


def test_the_trim_goes_by_the_search_order():
    head = [{"role": "system", "content": f"<<<{BEGIN_DATA}>>>\n" + "\n\n".join(_passage(f, 400) for f in FILES[:4])
             + f"\n<<<{END_DATA}>>>"}]
    left = []
    out, _freed, dropped = cb.trim_documents(head, 10 ** 6, _order(["d_letter.txt", "a_letter.txt"]), left)
    assert dropped == 3 and "d_letter.txt (Chunk 1)" in out[0]["content"]
    # the pieces the search did not find go first (in reverse document order), then its lowest ranked hit
    assert left == ["c_letter.txt (Chunk 1)", "b_letter.txt (Chunk 1)", "a_letter.txt (Chunk 1)"]


def test_without_an_order_the_trim_is_as_before():
    head = [{"role": "system", "content": f"<<<{BEGIN_DATA}>>>\n" + "\n\n".join(_passage(f, 400) for f in FILES[:3])
             + f"\n<<<{END_DATA}>>>"}]
    left = []
    out, _freed, _dropped = cb.trim_documents(head, 10 ** 6, None, left)
    assert left == ["c_letter.txt (Chunk 1)", "b_letter.txt (Chunk 1)"] and "a_letter.txt" in out[0]["content"]


def test_nothing_left_out_no_note_and_no_notice():
    numbers = {}
    messages = [{"role": "system", "content": f"<<<{BEGIN_DATA}>>>\n{_passage('a_letter.txt')}\n<<<{END_DATA}>>>"},
                {"role": "user", "content": "Frage"}]
    out = cb.fit_chat_messages(messages, 8192, numbers=numbers, order=_order(["a_letter.txt"]))
    assert out == messages and numbers["documents_left_out"] == []

    class Chat:
        _left_out = []

    class Turn:
        chat_obj = Chat()
    assert left_out_notice.after_notes(Turn(), "de", lambda a: "")("Antwort") == ""


@pytest.mark.parametrize("lang", list(APP_LANGUAGES) + ["xx"])
def test_the_notice_names_the_files_or_counts_them(lang):
    class Chat:
        _left_out = ["c_letter.txt", "b_letter.txt"]

    class Turn:
        chat_obj = Chat()
    shown = left_out_notice.after_notes(Turn(), lang, lambda a: "")("Antwort")
    assert shown.startswith("\n\n") and "\u2068c_letter.txt\u2069" in shown and "\u2068b_letter.txt\u2069" in shown
    many = [f"{n:02d}_a_rather_long_document_name.pdf" for n in range(8)]
    counted = left_out_notice.text(lang, many)
    assert "8" in counted and many[0] not in counted
    named, number = left_out_notice.TEXTS.get(lang, left_out_notice.TEXTS["en"])
    assert "{names}" in named and "{n}" in number


def test_no_window_chosen_the_plan_uses_the_engine_window(monkeypatch):
    monkeypatch.setattr(cb, "window_for", lambda *a, **k: 24576)
    assert retrieval_plan.window("qwen3:8b", "ollama", None) == 24576
    assert retrieval_plan.window("qwen3:8b", "ollama", None, chat_settings.clean({})) == 24576
    assert retrieval_plan.window("qwen3:8b", "ollama", None, {"context_sizes": {"other:1b": 8192}}) == 24576


def test_a_chosen_window_is_the_plans_window(monkeypatch):
    monkeypatch.setattr(cb, "window_for", lambda *a, **k: 24576)
    prefs = {"context_sizes": {"qwen3:8b": 4096}}
    assert retrieval_plan.window("qwen3:8b", "ollama", None, prefs) == chat_settings.window(prefs, "qwen3:8b", 24576)
    assert retrieval_plan.window("qwen3:8b", "ollama", None, prefs) < 24576
    # the whole workspace is planned for that window: 12,288 tokens for the engine's, far less for the chosen one
    assert retrieval_plan.whole_budget(retrieval_plan.window("qwen3:8b", "ollama", None, prefs)) < retrieval_plan.whole_budget(24576)


def test_every_language_of_the_app_has_the_notice():
    """A language added to the app (its interface files, answer_text.APP_LANGUAGES) needs this notice too."""
    from pathlib import Path
    interface = {p.stem for p in (Path(__file__).resolve().parents[2] / "frontend" / "src" / "i18n").glob("*.json")}
    assert set(left_out_notice.TEXTS) == set(APP_LANGUAGES)
    assert not interface or interface | {"en"} <= set(left_out_notice.TEXTS)
