"""A sum of figures the user gave in the chat is no use of a document that holds the same figures (answer_sources.py).

German 32-turn chat, 20 Dec 2026: a plain sum got "Dokumente: en1__control.png · Foto" and the warning "aus einem Bild
gelesen", because a picture of a price list shared two figures with the answer. The figures were the user's own, told earlier.
No model, no network."""
import json

import pytest

from app.services import answer_sources
from app.services.chat_pipeline.citations import _sources_used

PICTURE = "en1__control.png (Image (Vision))"
LETTER = "Angebot.pdf (Page 1)"
EVIDENCE = [
    {"label": PICTURE, "ui": PICTURE, "file": "en1__control.png", "scope": "ws", "document_id": 7, "read_by_model": True,
     "passages": ["Preisliste Arbeitsplatte 1200 Euro Rabatt 10 Prozent Montage 350 Euro"]},
    {"label": LETTER, "ui": LETTER, "file": "Angebot.pdf", "scope": "ws", "document_id": 8,
     "passages": ["Küche Modell Berlin: Lieferung 480 Euro bis 15.01.2027"]},
]
TOLD = "Die Arbeitsplatte kostet 1200 Euro, der Rabatt beträgt 10 Prozent und die Montage 350 Euro."


def saved(answer, told="", mode="maybe", evidence=EVIDENCE):
    labels = [e["ui"] for e in evidence]
    src = json.dumps({"mode": mode, "ws": labels, "kb": [], "evidence": evidence, "warnings": []})
    return json.loads(_sources_used(src, answer, None, (), (), told))


def test_without_the_chat_the_overlap_listed_the_picture_and_asked_to_check_it():
    out = saved("Die Arbeitsplatte kostet 1200 Euro, die Montage 350 Euro: zusammen 1550 Euro.")
    assert out["ws"] == [PICTURE] and out["photo_check"]


@pytest.mark.parametrize("mode", ["maybe", "documents"])
def test_a_sum_of_the_users_own_figures_lists_no_source_and_no_picture_warning(mode):
    out = saved("Die Arbeitsplatte kostet 1200 Euro, die Montage 350 Euro: zusammen 1550 Euro.", TOLD, mode)
    assert out["ws"] == [] and not out.get("photo_check")


def test_figures_only_the_document_has_still_count():
    answer = "Die Lieferung kostet 480 Euro und kommt bis 15.01.2027; die Montage kostet 350 Euro."
    assert saved(answer, TOLD)["ws"] == [LETTER]
    assert saved(answer, TOLD, "documents")["ws"] == [LETTER]


def test_a_named_file_stays_a_source():
    out = saved("Laut en1__control.png kostet die Arbeitsplatte 1200 Euro.", TOLD)
    assert out["ws"] == [PICTURE]


def test_used_labels_and_best_guess_take_told():
    answer = "Zusammen 1550 Euro: 1200 Euro und 350 Euro."
    assert answer_sources.used_labels(answer, EVIDENCE) == [PICTURE]
    assert answer_sources.used_labels(answer, EVIDENCE, TOLD) == []
    assert answer_sources.best_guess(answer, EVIDENCE, TOLD) == []


def test_persian_chat_sum():
    picture = {"label": PICTURE, "ui": PICTURE, "file": "en1__control.png", "scope": "ws", "document_id": 7,
               "passages": ["\u0642\u06cc\u0645\u062a 1200 \u06cc\u0648\u0631\u0648 \u062a\u062e\u0641\u06cc\u0641 10 \u062f\u0631\u0635\u062f \u0646\u0635\u0628 350 \u06cc\u0648\u0631\u0648"]}
    told = "\u0642\u06cc\u0645\u062a 1200 \u06cc\u0648\u0631\u0648 \u0648 \u0646\u0635\u0628 350 \u06cc\u0648\u0631\u0648 \u0627\u0633\u062a."
    answer = "\u062c\u0645\u0639: 1550 \u06cc\u0648\u0631\u0648 (1200 + 350)."
    assert saved(answer, "", evidence=[picture])["ws"] == [PICTURE]
    assert saved(answer, told, evidence=[picture])["ws"] == []
