"""Filling in a PDF form (docs/design/pdf-forms.md, part 2): values only from the user's memories or typed by the
user, personal numbers only to be checked, written by PDFium into a copy; the original stays as it was."""
import uuid

import pytest

from app.services import pdf_form, pdf_form_fill, pdf_form_write
from pdf_form_samples import form, parent_form, radio_form


def _file(tmp_path, data: bytes, name="form.pdf") -> str:
    path = tmp_path / name
    path.write_bytes(data)
    return str(path)


def _ids(path):
    return {f["name"]: f["id"] for f in pdf_form.read(path)["fields"]}


def _values(path):
    return {f["name"]: f["value"] for f in pdf_form.read(path)["fields"]}


def test_the_values_go_into_a_copy_and_the_original_stays_as_it_was(tmp_path):
    path = _file(tmp_path, form())
    original = open(path, "rb").read()
    ids = _ids(path)
    data, skipped = pdf_form_write.fill(path, {ids["street"]: "Lindenweg 7", ids["tax_no"]: "12/345/67890",
                                               ids["married"]: True, ids["status"]: "married"})
    assert skipped == []
    assert open(path, "rb").read() == original, "the original file is only read"
    assert data.startswith(original), "saved as an addition: the original bytes (and a signature in them) stay"
    copy = _file(tmp_path, data, "copy.pdf")
    values = _values(copy)
    assert (values["street"], values["tax_no"], values["status"]) == ("Lindenweg 7", "12/345/67890", "married")
    assert b"/AS/Yes" in data or b"/AS /Yes" in data, "the box is ticked in the copy"
    assert b"Lindenweg 7" in data or b"/AP" in data[len(original):], "the box got the look of its value"


def test_signature_read_only_wrong_choices_long_text_and_undrawable_letters_are_left_out(tmp_path):
    path = _file(tmp_path, form())
    ids = _ids(path)
    data, skipped = pdf_form_write.fill(path, {
        ids["sign"]: "Christian", ids["fixed"]: "999", ids["status"]: "divorced",
        ids["street"]: "x" * 41, ids["tax_no"]: "\u062e\u06cc\u0627\u0628\u0627\u0646", "p9-f9": "?"})
    reasons = {s["id"]: s["reason"] for s in skipped}
    assert reasons == {ids["sign"]: "never", ids["fixed"]: "read_only", ids["status"]: "not_an_option",
                       ids["street"]: "too_long", ids["tax_no"]: "letters", "p9-f9": "unknown"}
    values = _values(_file(tmp_path, data, "copy.pdf"))
    assert (values["street"], values["fixed"], values["tax_no"]) == ("Hauptstr. 1", "12345", "")


@pytest.mark.parametrize("options", ["( ) (single) (married) (widowed)", "[(x) ( )] (single) (married)",
                                     "(single) (married) (widowed)"])
def test_the_choice_picked_is_the_one_written_even_after_a_blank_option(tmp_path, options):
    path = _file(tmp_path, form([f"/FT /Ch /T (status) /Ff 131072 /Opt [{options}] /Rect [200 580 400 598]"]))
    field = pdf_form.read(path)["fields"][0]
    assert "married" in field["options"] and "" not in field["options"]
    data, skipped = pdf_form_write.fill(path, {field["id"]: "married"})
    assert skipped == []
    assert _values(_file(tmp_path, data, "copy.pdf"))["status"] == "married"


def test_one_choice_of_a_radio_group_is_set_by_its_option(tmp_path):
    path = _file(tmp_path, radio_form())
    first = pdf_form.read(path)["fields"][0]["id"]
    data, skipped = pdf_form_write.fill(path, {first: "bank"})
    assert skipped == []
    read = pdf_form.read(_file(tmp_path, data, "copy.pdf"))["fields"]
    assert [(f["option"], f["value"]) for f in read] == [("cash", ""), ("bank", "bank")]
    _, skipped = pdf_form_write.fill(path, {first: "card"})
    assert skipped == [{"id": first, "reason": "not_an_option"}]


def test_what_a_box_asks_for_in_several_languages():
    k = pdf_form_fill.kind_of
    assert k({"kind": "text", "label": "Vorname"}) == "first_name"
    assert k({"kind": "text", "label": "Familienname, Vorname"}) == "last_name"
    assert k({"kind": "text", "tooltip": "Straße und Hausnummer"}) == "street"
    assert k({"kind": "text", "label": "Date of birth"}) == "birth_date"
    assert k({"kind": "text", "label": "IBAN"}) == "iban"
    assert k({"kind": "text", "label": "\u0646\u0627\u0645 \u062e\u0627\u0646\u0648\u0627\u062f\u06af\u06cc"}) == "last_name"
    assert k({"kind": "text", "label": "Doğum tarihi"}) == "birth_date"
    assert k({"kind": "text", "label": "Bemerkungen"}) is None, "an unknown box gets no proposal"
    assert k({"kind": "check", "label": "Vorname"}) is None
    assert k({"kind": "text", "label": "Postanschrift", "name": "plz"}) == "postcode", "the name as last resort"


def test_proposals_come_only_from_memories_and_personal_numbers_are_to_be_checked():
    fields = [{"id": "a", "kind": "text", "label": "Straße"},
              {"id": "b", "kind": "text", "label": "IBAN"},
              {"id": "c", "kind": "text", "label": "E-Mail"},
              {"id": "d", "kind": "text", "label": "Vorname"},
              {"id": "e", "kind": "text", "label": "Bemerkungen"},
              {"id": "f", "kind": "signature", "label": "Unterschrift"},
              {"id": "g", "kind": "text", "label": "Postleitzahl", "max_len": 5}]
    memories = [{"id": "m1", "content": "Meine Straße: Lindenweg 7, 48143 Münster"},
                {"id": "m2", "content": "My IBAN is DE89 3704 0044 0532 0130 00"},
                {"id": "m3", "content": "I write from lea@example.org"},
                {"id": "m4", "content": "Postleitzahl: 481430"}]
    lines = {p["id"]: p for p in pdf_form_fill.proposals(fields, memories)}
    assert "f" not in lines, "a signature is never proposed"
    assert (lines["a"]["value"], lines["a"]["source"]["id"], lines["a"]["check"]) == ("Lindenweg 7", "m1", False)
    assert (lines["b"]["value"], lines["b"]["check"]) == ("DE89 3704 0044 0532 0130 00", True)
    assert lines["c"]["value"] == "lea@example.org"
    assert lines["d"]["value"] is None and lines["d"]["source"] is None, "no memory names it: nothing is guessed"
    assert lines["e"]["kind"] is None and lines["e"]["value"] is None
    assert lines["g"]["value"] is None, "a value longer than the box is not proposed"


def test_a_birth_date_or_a_tax_number_is_never_proposed_as_a_phone_number():
    phone = [{"id": "p", "kind": "text", "label": "Telefon"}]
    memories = [{"id": "m1", "content": "Mein Geburtsdatum: 12.08.1964"},
                {"id": "m2", "content": "Meine Steuer-ID: 12345678995"},
                {"id": "m3", "content": "Erreichbar unter +49 221 1234567"}]
    line = pdf_form_fill.proposals(phone, memories)[0]
    assert (line["value"], line["source"]["id"]) == ("+49 221 1234567", "m3")
    assert pdf_form_fill.proposals(phone, memories[:2])[0]["value"] is None
    assert pdf_form_fill.proposals(phone, [{"id": "m", "content": "Telefon: 2024-03-01"}])[0]["value"] is None
    assert pdf_form_fill.proposals(phone, [{"id": "m", "content": "Telefon: 0221 98765"}])[0]["value"] == "0221 98765"


MINE = [{"id": "m1", "content": "Mein Vorname: Erika"}, {"id": "m2", "content": "Mein Familienname: Mustermann"},
        {"id": "m3", "content": "Mein Geburtsdatum: 12.08.1964"}, {"id": "m4", "content": "Meine Straße: Heidestraße 17"}]


def _proposed(fields):
    return {p["id"]: p["value"] for p in pdf_form_fill.proposals(fields, MINE)}


def test_boxes_about_a_child_a_partner_or_other_people_get_none_of_the_users_own_data():
    fields = [{"id": "me", "kind": "text", "tooltip": "Vorname der antragstellenden Person"},
              {"id": "child", "kind": "text", "tooltip": "Vorname des Kindes"},
              {"id": "partner", "kind": "text", "tooltip": "Geburtsdatum des Partners, der Partnerin"},
              {"id": "away", "kind": "text", "tooltip": "Anschrift, wenn abweichend von antragstellender Person"},
              {"id": "row1", "kind": "text", "printed": "Familienname (1)"},
              {"id": "row3", "kind": "text", "printed": "Familienname (3)"},
              {"id": "p2", "kind": "text", "tooltip": "Familienname, Vorname - Person 2"},
              {"id": "hhm", "kind": "text", "tooltip": "Vorname(n)", "name": "MZ1.3-ET_HaushaltHHM2Vorname"},
              {"id": "and", "kind": "text", "printed": "Vorname", "name": "Frage-1[0].Vorname-and-Person[0]"},
              {"id": "kids", "kind": "text", "printed": "Vorname", "near": "Angaben zu den Kindern / Vorname"}]
    values = _proposed(fields)
    assert values["me"] == "Erika" and values["row1"] == "Mustermann"
    assert all(values[k] is None for k in ("child", "partner", "away", "row3", "p2", "hhm", "and", "kids"))
    lines = {p["id"]: p for p in pdf_form_fill.proposals(fields, MINE)}
    assert lines["child"]["other_person"] and not lines["me"]["other_person"]


def test_the_users_name_is_asked_once_and_a_plain_name_box_later_is_someone_elses():
    # as a housing form: the applicant's boxes first, later tables of the household's income or of a member who died
    # ask "Familienname" / "Vorname(n)" again, with nothing printed that says whose
    fields = [{"id": "last", "kind": "text", "printed": "Familienname", "name": "PersAngFamilienname"},
              {"id": "first", "kind": "text", "printed": "Vorname(n)", "name": "PersAngVornamen"},
              {"id": "born", "kind": "text", "printed": "Geburtsdatum", "name": "PersAngGeburtsdatum"},
              {"id": "income", "kind": "text", "printed": "Familienname", "name": "EinnahmeHHM1Familienname"},
              {"id": "died", "kind": "text", "printed": "Vorname(n)", "name": "VerändHHMTodVorname"},
              {"id": "keep", "kind": "text", "printed": "Geburtsdatum", "name": "UnterhHHM1FürGeburtsdatum"},
              {"id": "signed", "kind": "text", "printed": "Familienname der antragstellenden Person"},
              {"id": "home", "kind": "text", "printed": "Straße", "name": "WohnungAnschriftStraße"},
              {"id": "payer", "kind": "text", "printed": "Anschrift (Straße, Hausnummer, Postleitzahl, Ort)",
               "name": "DrittStaatKostentragenWerAnschrift"}]
    lines = {line["id"]: line for line in pdf_form_fill.proposals(fields, MINE)}
    assert lines["home"]["value"] == "Heidestraße 17"
    assert lines["payer"]["value"] is None and lines["payer"]["asked_again"]   # a third person's address
    assert [lines[i]["value"] is not None for i in ("last", "first", "born")] == [True, True, True]
    assert [lines[i]["other_person"] for i in ("income", "died", "keep")] == [True, True, True]
    assert [lines[i]["value"] for i in ("income", "died", "keep")] == [None, None, None]
    assert lines["income"]["asked_again"] and not lines["last"]["asked_again"]   # the app says "Not known" there
    assert lines["signed"]["value"] is not None and not lines["signed"]["other_person"]   # it says whose


def _row_of_boxes(prefix, count, left, y, page=12, label="IBAN Ziffer"):
    return [{"id": f"{prefix}{n}", "kind": "text", "page": page, "printed": f"{label} {n + 1}", "name": f"AN_IBAN{n + 1}",
             "rect": (left + 11 * n, y, left + 11 * n + 12, y + 17)} for n in range(count)]


def test_an_iban_in_one_box_per_character_goes_one_character_to_a_box():
    # as a housing form: 22 boxes for a German IBAN, then 11 more for a longer foreign one, without a length limit
    fields = _row_of_boxes("i", 22, 112, 393) + _row_of_boxes("x", 11, 112 + 11 * 22 + 20, 393, label="IBAN Zusatzfeld")
    mine = [{"id": "m", "content": "Meine IBAN: DE02 1203 0000 0000 2020 51"}]
    lines = pdf_form_fill.proposals(fields, mine)
    assert "".join(line["value"] or "" for line in lines[:22]) == "DE02120300000000202051"
    assert all(line["check"] for line in lines) and [line["value"] for line in lines[22:]] == [None] * 11
    assert all(line["source"]["type"] == "memory" for line in lines[:22])
    # a row whose number of boxes is not the number of characters: nothing, the user types it
    short = pdf_form_fill.proposals(_row_of_boxes("s", 20, 112, 393), mine)
    assert [line["value"] for line in short] == [None] * 20 and all(line["check"] for line in short)


def test_an_iban_box_next_to_the_account_holder_choice_gets_the_iban_and_fits_its_length():
    mine = [{"id": "m", "content": "Meine IBAN: DE02 1203 0000 0000 2020 51"}]
    # a housing form: 22 characters at most, and the choice of who holds the account printed next to it
    short = {"id": "s", "kind": "text", "printed": "IBAN", "max_len": 22,
             "near": "IBAN / BIC / Die Bankverbindung lautet: / Haushaltsmitglied / Kontoinhaber: / Antragsteller/in"}
    # a benefit form: the account holder's box right above
    plain = {"id": "p", "kind": "text", "printed": "18 IBAN (22-stellig)",
             "near": "18 IBAN (22-stellig) / 17 Kontoinhaberin/Kontoinhaber / Geben Sie bitte Ihre Bankverbindung an."}
    landlord = {"id": "l", "kind": "text", "printed": "IBAN des Vermieters"}
    lines = {line["id"]: line for line in pdf_form_fill.proposals([short, plain, landlord], mine)}
    assert lines["s"]["value"] == "DE02120300000000202051" and lines["s"]["check"]
    assert lines["p"]["value"] == "DE02 1203 0000 0000 2020 51" and lines["p"]["check"]
    assert lines["l"]["value"] is None and lines["l"]["other_person"]   # the box's own words still decide


def test_a_row_of_a_household_table_named_by_the_tables_key_is_about_that_member():
    fields = [{"id": "me", "kind": "text", "printed": "Antragsteller/in: Familienname"},
              {"id": "member", "kind": "text", "printed": "2. Haushaltsmitglied: Familienname"},
              {"id": "born", "kind": "text", "printed": "3. Haushaltsmitglied: Geburtsdatum/Geburtsort"}]
    values = _proposed(fields)
    assert values["me"] == "Mustermann" and values["member"] is None and values["born"] is None


def test_on_a_form_about_a_child_only_the_boxes_of_the_applicant_get_the_users_data():
    near = "KG 1 Anlage Kind - 01.25"
    fields = [{"id": "head", "kind": "text", "tooltip": "Familienname und Vorname der antragstellenden Person",
               "near": near},
              {"id": "name", "kind": "text", "printed": "Vorname", "near": near},
              {"id": "birth", "kind": "text", "printed": "Geburtsdatum", "near": near}]
    values = _proposed(fields)
    assert values == {"head": "Mustermann", "name": None, "birth": None}
    assert _proposed([dict(f, near="") for f in fields[1:]]) == {"name": "Erika", "birth": "12.08.1964"}, \
        "on a form about the user the same boxes are the user's"


def test_the_forms_own_help_text_says_what_a_box_asks_for_not_the_printed_text_near_it():
    k = pdf_form_fill.kind_of
    assert k({"kind": "text", "tooltip": "Geschlecht", "printed": "ggf. abweichender Familienname"}) is None
    assert k({"kind": "text", "tooltip": "monatlicher Betrag in Euro", "printed": "Geburtsdatum"}) is None
    assert k({"kind": "text", "tooltip": "Hausnummer", "name": "strasse_nr"}) == "street", "the name still counts"


def test_a_box_labelled_fax_gets_no_email_even_when_its_name_says_email():
    k = pdf_form_fill.kind_of
    assert k({"kind": "text", "printed": "Fax:", "name": "EMail"}) is None
    assert k({"kind": "text", "tooltip": "Telefax", "name": "email_1"}) is None
    assert k({"kind": "text", "printed": "Telefon/Fax:", "name": "EMail"}) is None, "label and name disagree: none"
    assert k({"kind": "text", "printed": "", "name": "EMail"}) == "email", "without a label the name counts"


def test_what_the_user_typed_is_offered_for_the_next_form_in_the_words_of_the_form():
    fields = [{"id": "a", "kind": "text", "printed": "Straße und Hausnummer"},
              {"id": "b", "kind": "text", "tooltip": "Geburtsdatum der antragstellenden Person"},
              {"id": "c", "kind": "text", "printed": "IBAN"},
              {"id": "d", "kind": "text", "tooltip": "Vorname des Kindes"},
              {"id": "e", "kind": "text", "printed": "Familienname"},
              {"id": "f", "kind": "check", "printed": "ledig"},
              {"id": "g", "kind": "text", "printed": "Bemerkungen"},
              {"id": "h", "kind": "text", "printed": "Wohnort"}]
    memories = [{"id": "m1", "content": "Mein Familienname: Mustermann"}]
    values = {"a": "Lindenweg  7", "b": "12.08.1964", "c": "DE02120300000000202051", "d": "Lena",
              "e": "Mustermann", "f": True, "g": "nichts", "h": "Köln, Ehrenfeld"}
    lines = pdf_form_fill.proposals(fields, memories)
    offered = pdf_form_fill.remember_lines(fields, values, lines)
    assert [o["text"] for o in offered] == ["Straße: Lindenweg 7", "Geburtsdatum: 12.08.1964"]
    # the next form finds them again
    again = {p["id"]: p["value"] for p in pdf_form_fill.proposals(
        fields, [{"id": "n1", "content": offered[0]["text"]}, {"id": "n2", "content": offered[1]["text"]}])}
    assert again["a"] == "Lindenweg 7" and again["b"] == "12.08.1964"


def _one(field, memory):
    return pdf_form_fill.proposals([dict({"id": "x", "kind": "text"}, **field)], [{"id": "m", "content": memory}])[0]


def test_no_phone_number_out_of_an_iban_or_another_personal_number():
    for memory in ("Meine IBAN ist DE89 3704 0044 0532 0130 00", "My IBAN is GB82 WEST 1234 5698 7654 32",
                   "Meine Steuernummer: 12/345/67890", "Meine Rentenversicherungsnummer: 12 150464 M 012"):
        assert _one({"printed": "Telefon"}, memory)["value"] is None, memory
    assert _one({"printed": "Telefon"}, "Meine IBAN: DE89370400440532013000, Telefon: 0221 123456")["value"] == "0221 123456"
    assert _one({"printed": "Telefon"}, "Ruf mich an: +49 221 123456")["value"] == "+49 221 123456"


def test_a_value_ends_with_its_sentence():
    memory = "Mein Vorname: Erika. Mein Familienname: Mustermann. Mein Geburtsdatum: 12.08.1964"
    assert [_one({"printed": w}, memory)["value"] for w in ("Vorname", "Familienname", "Geburtsdatum")] == \
        ["Erika", "Mustermann", "12.08.1964"]
    assert _one({"printed": "Name"}, "Mein Name: Dr. Erika Mustermann")["value"] == "Dr. Erika Mustermann"


def test_a_heading_near_the_box_about_another_person_in_any_language():
    me = "Mein Vorname: Erika; Mein Familienname: Mustermann; Mein Geburtsdatum: 12.08.1964"
    for near in ("Ehe- oder Lebenspartner/in", "Partner or spouse", "About the child", "\u0647\u0645\u0633\u0631",
                 "\u0645\u0634\u062e\u0635\u0627\u062a \u0641\u0631\u0632\u0646\u062f"):
        for word in ("Vorname", "Familienname", "Geburtsdatum"):
            line = _one({"printed": word, "near": near}, me)
            assert line["other_person"] and line["value"] is None, (near, word)
    # on a form about a child, "Parent or carer" is the user who fills it in
    assert _one({"printed": "Surname", "near": "Parent or carer"}, "Surname: Dunmore")["value"] == "Dunmore"
    landlord = _one({"printed": "IBAN \u0645\u0648\u062c\u0631"}, "Meine IBAN: DE89370400440532013000")
    assert landlord["other_person"] and landlord["value"] is None
    # a long sentence near the box, or a question with choices, is not a heading
    kg = "Telefonische Rückfrage / Bitte fügen Sie für jedes Kind, für das Kindergeld beantragt wird, eine Anlage bei."
    assert _one({"printed": "Telefon", "near": kg}, "Mein Telefon: 0221 123456")["value"] == "0221 123456"
    assert _one({"printed": "IBAN", "near": "IBAN / Kontoinhaber(in) ist"},
                "Meine IBAN: DE89370400440532013000")["value"] == "DE89370400440532013000"


def test_a_label_of_two_words_is_offered_and_read_back():
    fields = [{"id": "a", "kind": "text", "printed": "First name"},
              {"id": "b", "kind": "text", "printed": "\u06a9\u062f \u067e\u0633\u062a\u06cc"}]
    offered = pdf_form_fill.remember_lines(fields, {"a": "Clara", "b": "7194600000"}, pdf_form_fill.proposals(fields, []))
    assert [o["text"] for o in offered] == ["First name: Clara", "\u06a9\u062f \u067e\u0633\u062a\u06cc: 7194600000"]


_ME = ["Meine Straße: Heidestraße 17", "Meine Postleitzahl: 51147", "Mein Vorname: Erika",
       "Mein Geburtsdatum: 12.08.1964", "Meine Telefonnummer: +49 221 1234567"]


def _mine(field):
    memories = [{"id": f"m{i}", "content": c} for i, c in enumerate(_ME)]
    return pdf_form_fill.proposals([dict({"id": "x", "kind": "text"}, **field)], memories)[0]


def test_boxes_of_an_office_a_deceased_or_an_added_household_member_get_none_of_the_users_data():
    # the five boxes of a real housing-benefit form (Saxony) that got the user's data
    boxes = [
        {"tooltip": "Anschrift der Behörde", "label": "Anschrift der Behörde", "name": "Behoerde.strasse_hnr"},
        {"tooltip": "PLZ und Ort der Behörde", "label": "PLZ und Ort der Behörde", "name": "Behoerde.plz_wohnort"},
        {"printed": "Wenn ja, wer ist verstorben?", "name": "f4_33_tot_geburtsdatum",
         "near": "männlich / weiblich / Wenn ja, wer ist verstorben? / Geburtsdatum / Geschlecht"},
        {"printed": "Gebäude aufgenommen?", "name": "f4_33_aufna_vorname_name",
         "near": "Gebäude aufgenommen? / Wenn ja, wen haben Sie in die Wohnung/das / Name, Vorname (Rufname)"},
    ]
    for box in boxes:
        line = _mine(box)
        assert line["kind"] and line["other_person"] and line["value"] is None, box
    for words in ("Address of the authority", "Adresse de l'autorité", "Date of birth of the deceased",
                  "Fecha de nacimiento del fallecido"):
        assert _mine({"printed": words})["value"] is None, words
    # the user's own boxes stay as they were
    assert _mine({"printed": "Straße", "near": "Nur vom Amt auszufüllen / Straße"})["value"] == "Heidestraße 17"


def test_the_technical_name_counts_when_the_help_text_belongs_to_the_box_next_to_it():
    email = {"tooltip": "Telefon", "printed": "E-mail - freiwillige Angabe", "name": "f1_03_email"}
    line = _mine(email)
    assert line["kind"] == "email" and line["value"] is None, "no phone number in the e-mail box"
    # label and name disagree and nothing settles it: nothing is proposed, and the model is not asked either
    doubt = {"printed": "Familienname(n):", "name": "Vornamen"}
    assert _one(doubt, "Mein Familienname: Mustermann. Mein Vorname: Erika")["value"] is None
    assert pdf_form_fill.in_doubt(dict(doubt, kind="text"))
    # not a disagreement: a general name, or the label's word in the name too
    assert _one({"printed": "Nachname", "name": "f1_01_name"}, "Mein Nachname: Mustermann")["value"] == "Mustermann"
    assert _one({"printed": "Ort", "name": "f1_03_antrag_plz_ort"}, "Mein Wohnort: Köln")["value"] == "Köln"


_ANNA = ["Vorname: Anna", "Familienname: Sommer", "My name: Anna Sommer", "Straße: Lindenweg 7",
         "Geburtsdatum: 03.04.1985", "Ort: Berlin", "Telefon: +49 30 1234567"]


def _anna(field, memories=None):
    mems = [{"id": f"m{i}", "content": c} for i, c in enumerate(memories or _ANNA)]
    return pdf_form_fill.proposals([dict({"id": "x", "kind": "text"}, **field)], mems)[0]


def test_review_another_person_named_in_the_box_or_around_it_gets_nothing():
    labels = ["Vorname der Tochter", "Name des Sohnes", "Name der Schwester", "Vorname des Mieters",
              "Mitantragsteller: Vorname", "Vorname des 2. Antragstellers", "Name des Zeugen",
              "Name des behandelnden Arztes", "Telefon des Notfallkontakts", "Co-applicant first name",
              "Sibling's date of birth", "Name of emergency contact", "Name of referee", "Next of kin: name",
              "Nom du bailleur", "Prénom du fils", "Familienname 2", "Vorname Person B", "Second person: first name"]
    for label in labels:
        assert _anna({"printed": label})["value"] is None, label
    for name in ("child_first_name", "spouse_first_name", "applicant2_first_name", "applicant_2_first_name",
                 "second_applicant_first_name", "partner_first_name"):
        assert _anna({"printed": "First name", "name": name})["value"] is None, name
    for heading in ("Weitere Personen im Haushalt", "Unterhaltsberechtigte Personen", "Zahlungsempfänger",
                    "Name der versicherten Person, falls abweichend"):
        assert _anna({"printed": "Name, Vorname", "near": f"{heading} / Name, Vorname"})["value"] is None, heading
    assert _anna({"printed": "Familienname und Vorname des Antragstellers"})["value"] == "Sommer"


def test_review_boxes_that_ask_for_a_kind_but_not_the_users_own_get_nothing():
    labels = ["Name der Bank", "Name der Krankenkasse", "Name des Kreditinstituts", "Name der Schule", "Name of school",
              "Company name", "Name der Hausverwaltung", "Name des Fahrzeughalters", "Name des Haustiers",
              "Name on card", "Ort, Datum", "Datum, Ort", "Date and place",
              "Ort der Betriebsstätte", "Ort der Eheschließung", "Ortsteil",
              "City of destination", "Straße des Arbeitsortes", "Bisherige Wohnung: Straße", "Telefon (Fax)",
              "Telefon dienstlich"]
    for label in labels:
        assert _anna({"printed": label})["value"] is None, label
    assert _anna({"printed": "Straße"})["value"] == "Lindenweg 7" and _anna({"printed": "Telefon"})["value"]


def test_review_persian_and_arabic_second_applicant_and_added_household_member_get_nothing():
    for label in ("\u062a\u0627\u0631\u06cc\u062e \u062a\u0648\u0644\u062f \u0634\u062e\u0635 \u0627\u0641\u0632\u0648\u062f\u0647 \u0628\u0647 \u062e\u0627\u0646\u0648\u0627\u0631", "\u062a\u0627\u0631\u06cc\u062e \u062a\u0648\u0644\u062f \u0645\u062a\u0642\u0627\u0636\u06cc \u062f\u0648\u0645", "\u062a\u0644\u0641\u0646 \u0645\u062a\u0642\u0627\u0636\u06cc \u062f\u0648\u0645",
                  "\u062a\u0627\u0631\u064a\u062e \u0645\u064a\u0644\u0627\u062f \u0645\u0642\u062f\u0645 \u0627\u0644\u0637\u0644\u0628 \u0627\u0644\u062b\u0627\u0646\u064a", "\u0647\u0627\u062a\u0641 \u0627\u0644\u0634\u062e\u0635 \u0627\u0644\u062b\u0627\u0646\u064a",
                  "\u0646\u0627\u0645 \u0634\u0631\u06cc\u06a9 \u0632\u0646\u062f\u06af\u06cc", "\u062a\u0627\u0631\u06cc\u062e \u062a\u0648\u0644\u062f \u0639\u0636\u0648 \u062e\u0627\u0646\u0648\u0627\u0631", "\u0627\u0633\u0645 \u0627\u0644\u0634\u0631\u064a\u0643", "\u062a\u0627\u0631\u064a\u062e \u0645\u064a\u0644\u0627\u062f \u0641\u0631\u062f \u0627\u0644\u0623\u0633\u0631\u0629"):
        assert _anna({"printed": label})["value"] is None, label
    assert _anna({"printed": "\u062a\u0627\u0631\u06cc\u062e \u062a\u0648\u0644\u062f \u0645\u062a\u0642\u0627\u0636\u06cc"}, ["\u062a\u0627\u0631\u06cc\u062e \u062a\u0648\u0644\u062f: 03.04.1985"])["value"] == "03.04.1985"


def test_a_street_memory_that_names_the_house_number_too_is_read():
    assert _anna({"printed": "Straße"}, ["Straße und Hausnummer: Lindenweg 7"])["value"] == "Lindenweg 7"


def test_review_a_corrected_value_replaces_the_old_one():
    mems = [{"id": "old", "content": "Straße: Lindenweg 7", "created_at": "2026-12-01T10:00:00"},
            {"id": "new", "content": "Straße: Lindenweg 9", "created_at": "2026-12-20T10:00:00"}]
    line = pdf_form_fill.proposals([{"id": "x", "kind": "text", "printed": "Straße"}], mems)[0]
    assert line["value"] == "Lindenweg 9"


def _offered(boxes, typed):
    fields = [dict({"id": f"b{i}", "kind": "text"}, **b) for i, b in enumerate(boxes)]
    values = {f"b{i}": v for i, v in enumerate(typed)}
    return [o["text"] for o in pdf_form_fill.remember_lines(fields, values, pdf_form_fill.proposals(fields, []))]


def test_review_remember_offers_no_personal_number_and_no_other_persons_value():
    pairs = [("Telefon / Steuernummer", "12/345/67890"), ("Telefon", "12345678901"),
             ("Name, Versicherungsnummer", "65 170839 J 008"), ("Ort / Ausweisnummer", "L01X00T47"),
             ("Name on card", "4111 1111 1111 1111"), ("Name / Kundennummer", "DE89370400440532013000"),
             ("Benutzer Name", "anna85 / Geheim!23"), ("Vorname der Tochter", "Lena"),
             ("Telefon des Notfallkontakts", "+49 30 7654321"), ("Name der Bank", "Sparkasse Köln")]
    for label, value in pairs:
        assert _offered([{"printed": label}], [value]) == [], label
    # two first names typed (a household member's and the user's): which is the user's is not clear
    assert _offered([{"printed": "Vorname", "near": "Angaben zu Tom / Vorname"}, {"printed": "Vorname"}],
                    ["Tom", "Anna"]) == []
    assert _offered([{"printed": "Vorname"}, {"printed": "Telefon"}], ["Anna", "+49 30 1234567"]) == \
        ["Vorname: Anna", "Telefon: +49 30 1234567"]


def test_review_a_memory_that_labels_a_number_as_something_else_gives_no_phone():
    for memory in ("Name: 65 170839 J 008", "Name: 4111 1111 1111 1111"):
        assert _anna({"printed": "Telefon"}, [memory])["value"] is None, memory


def test_an_iban_with_wrong_check_digits_is_not_proposed():
    field = {"id": "b", "kind": "text", "label": "IBAN"}
    assert pdf_form_fill.iban_ok("DE89 3704 0044 0532 0130 00")
    assert not pdf_form_fill.iban_ok("DE88 3704 0044 0532 0130 00")
    lines = pdf_form_fill.proposals([field], [{"id": "m", "content": "IBAN: DE88 3704 0044 0532 0130 00"}])
    assert lines[0]["value"] is None


def test_the_name_of_the_filled_copy():
    from app.services.pdf_form_write import filled_name
    assert filled_name("Antrag Kindergeld.pdf") == "Antrag Kindergeld (filled).pdf"
    assert filled_name("..\\x/Form.PDF") == "Form (filled).pdf"


# ---------------------------------------------------------------------------------------------------- endpoints

@pytest.fixture
def env(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from app.api import documents
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    from app.services.memory_service import memory_service
    name = f"fill_{uuid.uuid4().hex[:8]}"
    path = _file(tmp_path, form())
    db = SessionLocal()
    try:
        u = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(u)
        db.commit()
        # a workspace from before memory was off by default (#1018), so "Use memory" is on, as these tests need
        ws = models.Workspace(name="Forms", user_id=u.id, memory_on_by_default=1)
        db.add(ws)
        db.commit()
        doc = models.Document(workspace_id=ws.id, filename="form.pdf", filepath=path, file_type="pdf")
        db.add(doc)
        db.commit()
        ids = (ws.id, doc.id)
    finally:
        db.close()
    monkeypatch.setattr(documents, "_index_document_background", lambda *a, **k: None)
    monkeypatch.setattr(memory_service, "get_memories", lambda ws: [{"id": "m1", "content": "Meine Straße: Lindenweg 7"}])
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}
    return client, headers, ids, path


def test_proposals_and_the_filled_copy_as_a_new_document(env):
    from app.db import models
    from app.db.session import SessionLocal
    client, headers, (ws_id, doc_id), path = env
    original = open(path, "rb").read()
    url = f"/api/v1/documents/{ws_id}/documents/{doc_id}/form"
    r = client.get(url + "/proposals", headers=headers)
    assert r.status_code == 200, r.text
    street = next(p for p in r.json()["proposals"] if p["kind"] == "street")
    assert street["value"] == "Lindenweg 7" and street["source"]["type"] == "memory"
    r = client.post(url + "/fill", headers=headers, json={"values": {street["id"]: "Lindenweg 7", "p1-f5": "me"}})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["filename"] == "form (filled).pdf" and body["document_id"] != doc_id
    assert body["skipped"] == [{"id": "p1-f5", "reason": "never"}]
    assert open(path, "rb").read() == original
    db = SessionLocal()
    try:
        copy = db.get(models.Document, body["document_id"])
        assert copy.workspace_id == ws_id
    finally:
        db.close()


def test_the_filled_copy_offers_typed_values_to_remember_and_saves_none_of_them(env, monkeypatch):
    from app.services import chat_recall
    from app.services.memory_service import memory_service
    client, headers, (ws_id, doc_id), path = env
    added = []
    monkeypatch.setattr(memory_service, "add_memory", lambda *a, **k: added.append(a))
    url = f"/api/v1/documents/{ws_id}/documents/{doc_id}/form"
    ids = _ids(path)
    r = client.post(url + "/fill", headers=headers,
                    json={"values": {ids["street"]: "Hauptstr. 9", ids["tax_no"]: "12/345/67890"}})
    assert r.status_code == 200, r.text
    assert [o["text"] for o in r.json()["remember"]] == ["Street: Hauptstr. 9"], "never a personal number"
    assert added == [], "nothing is saved without the user's click"
    on = chat_recall.settings_for
    monkeypatch.setattr(chat_recall, "settings_for", lambda *a, **k: {**on(*a, **k), "memory": False})
    r = client.post(url + "/fill", headers=headers, json={"values": {ids["street"]: "Hauptstr. 9"}})
    assert r.json()["remember"] == [], "memory off: nothing to remember"
    assert client.get(url + "/proposals", headers=headers).json()["memory"] is False


def test_proposals_read_the_users_own_memories_in_a_shared_workspace(env, monkeypatch):
    from app.db import models
    from app.db.session import SessionLocal
    from app.services.memory_service import memory_service
    client, headers, (ws_id, doc_id), path = env
    db = SessionLocal()
    try:
        ws = db.get(models.Workspace, ws_id)
        ws.shared = 1
        db.commit()
        user_id = ws.user_id
    finally:
        db.close()
    scopes = []
    monkeypatch.setattr(memory_service, "get_memories", lambda scope: scopes.append(scope) or [])
    r = client.get(f"/api/v1/documents/{ws_id}/documents/{doc_id}/form/proposals", headers=headers)
    assert r.status_code == 200, r.text
    assert f"shared-{ws_id}-user-{user_id}" in scopes and ws_id not in scopes, "not the memories of other members"


def test_fill_is_not_for_another_user_or_when_forms_are_off(env, monkeypatch):
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    client, headers, (ws_id, doc_id), path = env
    url = f"/api/v1/documents/{ws_id}/documents/{doc_id}/form"
    other = f"other_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        db.add(models.User(username=other, hashed_password=get_password_hash("y" * 12)))
        db.commit()
    finally:
        db.close()
    stranger = {"Authorization": f"Bearer {create_access_token({'sub': other})}"}
    assert client.get(url + "/proposals", headers=stranger).status_code == 404
    assert client.post(url + "/fill", headers=stranger, json={"values": {}}).status_code == 404
    monkeypatch.setenv("STARKLLM_PDF_FORMS", "off")
    assert client.post(url + "/fill", headers=headers, json={"values": {}}).status_code == 404


def test_the_filled_copy_is_read_in_the_background_not_before_the_answer(env, monkeypatch):
    """The answer with the copy's document id comes at once; the reading of the copy (text, OCR, facts) runs on its
    own thread, as for an upload or a scan. Read in the request, a slow PC let the window or the phone give up first."""
    from app.api import documents
    client, headers, (ws_id, doc_id), path = env
    inline, started = [], []
    monkeypatch.setattr(documents, "_index_document_background", lambda *a, **k: inline.append(a))
    monkeypatch.setattr(documents.netguard, "start_thread", lambda fn, *a, **k: started.append((fn, a)))
    r = client.post(f"/api/v1/documents/{ws_id}/documents/{doc_id}/form/fill", headers=headers,
                    json={"values": {_ids(path)["street"]: "Hauptstr. 9"}})
    assert r.status_code == 200, r.text
    assert inline == [], "not read inside the request"
    assert [(fn is documents._index_document_background, a[0]) for fn, a in started] == [(True, r.json()["document_id"])]


def test_a_date_with_dots_in_a_box_of_single_cells_keeps_all_of_its_year(tmp_path):
    """Anmeldung München: "Tag des Einzugs" is one box of 8 cells (comb, MaxLen 8) printed as Tag | Monat | Jahr.
    "01.02.2027" has 10 characters; cut to 8 it became 01.02.20 and the year showed "20"."""
    path = _file(tmp_path, form(fields=[
        "/FT /Tx /T (einzug) /TU (Einzugsdatum: Reihenfolge: Tag - Monat - Jahr) /Ff 16777216 /MaxLen 8 "
        "/Rect [118 673 249 687]",
        "/FT /Tx /T (kurz) /TU (Datum: Tag - Monat - Jahr) /Ff 16777216 /MaxLen 6 /Rect [118 640 220 654]",
        "/FT /Tx /T (Datum1) /TU (Datum der Ausstellung) /MaxLen 10 /Rect [240 35 300 57]",
    ], lines=[]))
    fields = {f["name"]: f for f in pdf_form.read(path)["fields"]}
    assert (fields["einzug"]["comb"], fields["kurz"]["comb"], fields["Datum1"]["comb"]) == (True, True, False)
    ids = {name: f["id"] for name, f in fields.items()}
    data, skipped = pdf_form_write.fill(path, {ids["einzug"]: "01.02.2027", ids["kurz"]: "1.2.2027",
                                               ids["Datum1"]: "01.02.2027"})
    assert skipped == []
    values = _values(_file(tmp_path, data, "copy.pdf"))
    assert values["einzug"] == "01022027", "Tag 01, Monat 02, Jahr 2027: all four digits of the year"
    assert values["kurz"] == "010227", "a form with 6 cells asks for a two-digit year"
    assert values["Datum1"] == "01.02.2027", "a box without cells keeps the date as typed"
    # never cut silently: what is not a date, or does not fit, is left out with the reason
    _, skipped = pdf_form_write.fill(path, {ids["einzug"]: "01.02.2027 ab 8 Uhr", ids["kurz"]: "01.02.2027x"})
    assert {s["reason"] for s in skipped} == {"too_long"} and len(skipped) == 2
    assert pdf_form_write.for_box({**fields["Datum1"], "max_len": 8}, "01.02.2027") == "01.02.2027"
    assert pdf_form_write.for_box(fields["einzug"], "1.2.2027") == "01022027", "8 characters, but not 8 digits"
    assert pdf_form_write.for_box(fields["einzug"], "01022027") == "01022027"


def test_the_cells_of_a_date_box_set_on_the_field_above_it_still_get_all_of_the_year(tmp_path):
    """Anmeldung München as it is: "einzug" keeps /Ff (comb) and /MaxLen 8 on the field, and its box (the widget) has
    only its place. PDFium does not show that MaxLen on the box, but its own typing keeps to it: "01.02.2027" became
    "01.02.20" on paper (the #1225 print check). The box now shows what it took, and nothing is cut silently."""
    path = _file(tmp_path, parent_form([
        ("/T (einzug) /TU (Einzugsdatum: Reihenfolge: Tag - Monat - Jahr) /Ff 29360130 /MaxLen 8",
         (118, 673, 249, 687)),
        ("/T (kurz) /TU (Datum: Tag - Monat - Jahr) /Ff 16777216 /MaxLen 6", (118, 640, 220, 654)),
        ("/T (ort) /TU (Ort) /MaxLen 10", (118, 600, 260, 614)),
        ("/T (frei) /TU (Bemerkung)", (118, 560, 400, 574)),
    ]))
    fields = {f["name"]: f for f in pdf_form.read(path)["fields"]}
    assert (fields["einzug"]["comb"], fields["kurz"]["comb"], fields["ort"]["comb"]) == (True, True, False)
    ids = {name: f["id"] for name, f in fields.items()}
    data, skipped = pdf_form_write.fill(path, {ids["einzug"]: "01.02.2027", ids["kurz"]: "1.2.2027",
                                               ids["frei"]: "ab 8 Uhr "})
    assert skipped == []
    values = _values(_file(tmp_path, data, "copy.pdf"))
    assert values["einzug"] == "01022027", "Tag 01, Monat 02, Jahr 2027: not 01.02.20"
    assert values["kurz"] == "010227", "6 cells: the two-digit year"
    assert values["frei"].rstrip() == "ab 8 Uhr", "a box without a limit keeps what was typed"
    # longer than the field allows: left out with the reason, the box keeps what it held, never "Munchen-Sc"
    data, skipped = pdf_form_write.fill(path, {ids["ort"]: "München-Schwabing", ids["einzug"]: "01.02.2027 ab 8"})
    assert sorted(s["reason"] for s in skipped) == ["too_long", "too_long"]
    values = _values(_file(tmp_path, data, "copy2.pdf"))
    assert not values.get("ort") and not values.get("einzug")
    assert pdf_form_write.for_box_choices(fields["einzug"], "01.02.2027")[0] == "01022027"
