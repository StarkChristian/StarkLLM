"""S18 (MSI, 2.7.1-t1): "Ask for more time" for a Persian or Arabic letter gave an English draft (also Chinese, Japanese)."""
import re

import pytest

from app.services import locale_rules, reply_letters as rl

LETTERS = {
    "fa": "\u0634\u0631\u06a9\u062a \u0628\u0631\u0642 \u0622\u0641\u062a\u0627\u0628 \u0646\u0645\u0648\u0646\u0647\n\u062e\u06cc\u0627\u0628\u0627\u0646 \u0628\u0647\u0627\u0631 \u06f1\u06f2\u060c \u0634\u0647\u0631 \u0646\u0645\u0648\u0646\u0647\n\u062a\u0627\u0631\u06cc\u062e: \u06f7 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5\n\u0645\u0634\u062a\u0631\u06a9 \u06af\u0631\u0627\u0645\u06cc\u060c \u0644\u0637\u0641\u0627\u064b \u0645\u0628\u0644\u063a \u06f1\u06f2\u06f0 \u06cc\u0648\u0631\u0648 \u0631\u0627 \u062a\u0627 \u062a\u0627\u0631\u06cc\u062e \u06f2\u06f4 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5 \u0628\u067e\u0631\u062f\u0627\u0632\u06cc\u062f. \u0627\u06cc\u0646 \u0635\u0648\u0631\u062a\u200c\u062d\u0633\u0627\u0628 \u0628\u0631\u0627\u06cc \u0645\u0635\u0631\u0641 \u0628\u0631\u0642 \u0634\u0645\u0627 \u0627\u0633\u062a.",
    "ar": "\u0634\u0631\u0643\u0629 \u0643\u0647\u0631\u0628\u0627\u0621 \u0627\u0644\u0645\u062b\u0627\u0644\n\u0634\u0627\u0631\u0639 \u0627\u0644\u0631\u0628\u064a\u0639 12\u060c \u0645\u062f\u064a\u0646\u0629 \u0627\u0644\u0645\u062b\u0627\u0644\n\u0627\u0644\u062a\u0627\u0631\u064a\u062e: 28 \u0646\u0648\u0641\u0645\u0628\u0631 2026\n\u0639\u0632\u064a\u0632\u064a \u0627\u0644\u0639\u0645\u064a\u0644\u060c \u064a\u0631\u062c\u0649 \u0633\u062f\u0627\u062f \u0627\u0644\u0645\u0628\u0644\u063a 120 \u064a\u0648\u0631\u0648 \u0641\u064a \u0645\u0648\u0639\u062f \u0623\u0642\u0635\u0627\u0647 15 \u062f\u064a\u0633\u0645\u0628\u0631 2026. \u0647\u0630\u0647 \u0627\u0644\u0641\u0627\u062a\u0648\u0631\u0629 \u0639\u0646 \u0627\u0633\u062a\u0647\u0644\u0627\u0643 \u0627\u0644\u0643\u0647\u0631\u0628\u0627\u0621.",
    "zh": "示例供电公司\n2026年11月28日\n尊敬的客户：请于2026年12月15日前支付电费120欧元。这是您的用电账单。",
    "ja": "例示電力株式会社\n2026年11月28日\nお客様へ。電気料金120ユーロを2026年12月15日までにお支払いください。これは電気のご請求書です。",
}
FACTS = {"type": {"value": "invoice"}, "date": {"value": "2026-11-28", "page": 1, "text": ""},
         "amounts": [{"value": "120,00 EUR", "number": "120.00", "page": 1, "text": ""}],
         "references": [{"kind": "customer_number", "value": "K-4711", "page": 1, "text": ""}, {"kind": "mandate_reference", "value": "M-9", "page": 1, "text": ""}],
         "dates": [], "accounts": [], "sender": None}
SCRIPT = {"fa": "Arabic", "ar": "Arabic", "zh": "Han", "ja": "Kana"}
PROFILE = {"full_name": "A. Muster", "street": "Weg 1", "postal_code": "10115", "city": "Berlin"}


def _draft(kind, lang, **kw):
    return rl.draft(kind, FACTS, {1: LETTERS[lang]}, PROFILE, "2026-12-01", **{"ui_language": "en", **kw})


@pytest.mark.parametrize("lang", list(LETTERS))
@pytest.mark.parametrize("kind", rl.KINDS)
def test_the_draft_is_in_the_language_of_the_letter(lang, kind):
    d = _draft(kind, lang)
    assert d["language"] == lang
    from app.services.language_detect import language_of, script_weights
    body = d["text"]
    assert language_of(body) == locale_rules.language_name(lang)
    assert script_weights(body).get(SCRIPT[lang], 0) > 60
    for word in ("Dear Sir", "Yours faithfully", "I hereby", "Please", "Re:", "dated", "Customer number"):
        assert word not in body, word
    assert not re.search(r"[{}]", body)
    assert "K-4711" in body and "A. Muster" in body
    assert d["ai_note"] != rl.AI_NOTE["en"]


@pytest.mark.parametrize("lang", list(LETTERS))
def test_more_time_names_the_amount_and_leaves_the_rest_to_the_user(lang):
    text = _draft("deferral", lang)["text"]
    assert "120,00 EUR" in text and text.count("[") >= 3
    assert rl.format_date("2026-11-28", lang) in text


def test_dates_as_letters_of_the_country_write_them():
    assert rl.format_date("2026-11-28", "zh") == rl.format_date("2026-11-28", "ja") == "2026\u5e7411\u670828\u65e5"
    assert rl.format_date("2026-11-28", "ar").startswith("28 ") and rl.format_date("2026-11-28", "ar").endswith(" 2026")
    fa = rl.format_date("2026-11-28", "fa")                     # 7 Azar 1405
    assert fa.startswith("\u06f7 ") and " \u06f1\u06f4\u06f0\u06f5 (" in fa
    assert fa.endswith(" \u06f2\u06f0\u06f2\u06f6)") and "(\u06f2\u06f8 " in fa        # 28 November 2026 beside it
    assert not re.search("[0-9]", fa)


@pytest.mark.parametrize("lang", list(LETTERS))
def test_careful_mode_and_the_mandate(lang):
    d = _draft("sepa_revoke", lang, warnings=("ai_instructions",))
    assert d["careful"] and d["caution"]["text"] and "M-9" not in d["text"] and "[" in d["text"]
    assert d["caution"]["label"] != "Please check"
    assert "M-9" in _draft("sepa_revoke", lang)["text"]


@pytest.mark.parametrize("lang", list(LETTERS))
def test_the_model_is_not_asked_where_its_sentences_cannot_be_checked(lang):
    asked = []
    d = _draft("deferral", lang, model="m", generate=lambda **k: asked.append(1))
    assert not asked and d["body_source"] == "template"


def test_every_language_has_every_word():
    for code in rl.LANGS:
        for table in (rl.REFERENCE_WORDS, rl.SUBJECTS, rl.NOUNS, rl.BODIES, rl.CAUTION):
            assert all(code in row for row in table.values()), code
        for table in (rl.PROFILE_PLACEHOLDERS, rl.RECIPIENT_PLACEHOLDER, rl.SEPA_HINT, rl.SEPA_PLACEHOLDERS, rl.CHECK_LABEL, rl.CHANGE_PART,
                      rl.AI_NOTE, rl.AMOUNT_WORD, rl.LAYOUT):
            assert code in table, code
    for kind, row in rl.BODIES.items():
        want = set(re.findall(r"{(\w+)}", row["en"]))
        for code in rl.DATA_LANGS:
            assert set(re.findall(r"{(\w+)}", row[code])) == want, (kind, code)


def test_the_interface_language_when_the_letter_is_unclear():
    assert rl.letter_language({1: "12345"}, "fa") == "fa"
    assert rl.letter_language({1: "12345"}, "xx") == "en"


@pytest.mark.parametrize("lang, word", [("de", "Sehr geehrte"), ("en", "Dear Sir"), ("tr", "Say\u0131n")])
def test_the_other_languages_stay(lang, word):
    assert word in rl.draft("deferral", FACTS, {1: ""}, PROFILE, "2026-12-01", language=lang)["text"]


# ---- the language of the reply
@pytest.mark.parametrize("lang", rl.LANGS)
@pytest.mark.parametrize("kind", rl.KINDS)
def test_the_users_choice_decides(lang, kind):
    d = rl.draft(kind, FACTS, {1: LETTERS["fa"]}, PROFILE, "2026-12-01", language=lang)
    assert d["language"] == lang and d["language_from"] == "choice"
    assert rl.SUBJECTS[kind][lang] in d["text"] or (kind == "objection" and lang == "de")
    assert rl.LAYOUT[lang]["salutation"] in d["text"]
    assert "K-4711" in d["text"] and not re.search(r"[{}]", d["text"])


@pytest.mark.parametrize("ui", rl.LANGS)
def test_an_unclear_letter_is_answered_in_the_interface_language_and_says_so(ui):
    d = rl.draft("cancel", FACTS, {1: "12345"}, PROFILE, "2026-12-01", ui_language=ui)
    assert d["language"] == ui and d["language_from"] == "interface"


def test_a_letter_in_another_language_is_not_silently_answered_in_english():
    dutch = "Het is mijn rekening en ik moet een betaling doen. Wanneer moet ik het betalen? Ik kan niet wat het is."
    d = rl.draft("deferral", FACTS, {1: dutch}, PROFILE, "2026-12-01", ui_language="ja")
    assert d["language"] == "ja" and d["language_from"] == "interface"


@pytest.mark.parametrize("lang", list(LETTERS))
def test_values_stay_as_the_letter_writes_them(lang):
    facts = {**FACTS, "amounts": [{"value": "\u06f1\u06f2\u066c\u06f0\u06f0\u06f0 IRR", "number": "12000", "page": 1, "text": ""}],
             "references": [{"kind": "file_number", "value": "AZ 12/3-B", "page": 1, "text": ""}],
             "sender": {"value": "M\u00fcller & S\u00f6hne GmbH", "page": 1, "text": ""}}
    text = rl.draft("objection", facts, {1: LETTERS[lang]}, PROFILE, "2026-12-01")["text"]
    for value in ("\u06f1\u06f2\u066c\u06f0\u06f0\u06f0 IRR", "AZ 12/3-B", "M\u00fcller & S\u00f6hne GmbH", "A. Muster", "10115 Berlin"):
        assert value in text


@pytest.mark.parametrize("lang", list(LETTERS))
@pytest.mark.parametrize("kind", rl.KINDS)
def test_no_time_limit_no_law_and_no_date_but_the_letters(lang, kind):
    body = rl.template_body(kind, lang, {**FACTS, "dates": [{"kind": "payment", "value": "2026-12-15", "page": 1, "text": ""}]})
    body = body.replace(rl.format_date("2026-11-28", lang), "").replace("120,00 EUR", "").replace("M-9", "")
    assert not re.search(r"[0-9\u06f0-\u06f9\u0660-\u0669]", body), body                  # no other number, so no time limit and no paragraph of a law
    assert "\u00a7" not in body


@pytest.mark.parametrize("lang", list(LETTERS))
def test_without_a_profile_the_places_are_to_be_filled(lang):
    d = rl.draft("cancel", FACTS, {1: LETTERS[lang]}, {}, "2026-12-01")
    assert all(x in d["text"] for x in rl.PROFILE_PLACEHOLDERS[lang]) and d["profile_complete"] is False


@pytest.mark.parametrize("lang", list(LETTERS))
def test_the_recipient_is_the_sender_and_not_the_users_own_address(lang):
    from test_reply_letters import ALL, _draft as from_file
    d, facts = from_file(ALL[lang], "deferral")
    lines = d["recipient"]["lines"]
    assert lines[0] == facts["sender"]["value"] and 2 <= len(lines) <= 4
    assert not any(rl._PHONE_LINE.search(x) and not x.startswith("\u3012") for x in lines)
    if lang == "zh":
        assert not any("\u548c\u5e73\u8def" in x for x in lines)      # the customer's street in that letter


@pytest.mark.parametrize("lang", list(LETTERS))
def test_the_date_stands_alone(lang):
    assert rl.date_line("2026-11-28", lang, "Berlin") == rl.format_date("2026-11-28", lang)


def test_layouts():
    def lines(lang):
        return _draft("cancel", lang)["text"].splitlines()
    assert lines("zh")[-1] == "2026\u5e7412\u67081\u65e5"                                            # the date under the name
    assert lines("ja")[0] == "2026\u5e7412\u67081\u65e5" and "\u5fa1\u4e2d" not in lines("ja")[0]
    assert rl.LAYOUT["ja"]["closing"] in lines("ja") and rl.LAYOUT["ja"]["salutation"] in lines("ja")


def test_the_texts_are_marked_for_a_native_reader():
    assert all(rl.REPLY[c]["_review"] for c in rl.DATA_LANGS)


@pytest.mark.parametrize("lang", ["fa", "ar"])
def test_the_word_file_of_a_right_to_left_letter(lang):
    import io
    from docx import Document
    from docx.oxml.ns import qn
    from app.services.docx_export import chat_to_docx
    d = _draft("deferral", lang)
    doc = Document(io.BytesIO(chat_to_docx(d["subject"], [{"role": "assistant", "content": d["text"]}], labels={"ai_note": d["ai_note"]}, letter=True, lang=lang)))
    body = [p for p in doc.paragraphs if p.text.strip()]
    assert all(p._p.pPr is not None and p._p.pPr.find(qn("w:bidi")) is not None for p in body)
    latin = [r for p in body for r in p.runs if "10115 Berlin" in r.text]
    assert latin and all(r._r.rPr is None or r._r.rPr.find(qn("w:rtl")) is None for r in latin)
    assert d["ai_note"] in doc.sections[0].footer.paragraphs[0].text


def test_the_api_takes_the_choice_and_refuses_another_language():
    from app.api.letters import DraftIn
    from pydantic import ValidationError
    assert DraftIn(scope="ws", document_id=1, kind="cancel", language="fa").language == "fa"
    with pytest.raises(ValidationError):
        DraftIn(scope="ws", document_id=1, kind="cancel", language="nl")


def test_arabic_ends_a_contract_and_does_not_abort_it():
    """The word of the Cancel button (abort) is wrong for giving notice: in the calendar and in the letter itself."""
    from pathlib import Path

    import app.services.deadlines_service as deadlines
    data = Path(deadlines.__file__).parent
    abort, end = "\u0625\u0644\u063a\u0627\u0621", "\u0625\u0646\u0647\u0627\u0621"
    ar = (data / "locale_data" / "ar.json").read_text(encoding="utf-8")
    lines = [x for x in ar.splitlines() if x.strip().startswith('"cancel":')]
    lines += [x for x in (data / "deadlines_service.py").read_text(encoding="utf-8").splitlines()
              if '"notice": "\u0622\u062e\u0631 \u064a\u0648\u0645' in x]
    assert len(lines) == 3
    for line in lines:
        assert end in line and abort not in line, line
