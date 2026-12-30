"""Once a message is judged a scam, the answer never gives a phone number, link or e-mail address of that message
(services/scam_contacts.py). The case: the MSI model comparison (gemma4:26b, German, prompt P9) called SMS 2 a scam and
then told the user to call "umgehend die Notfallnummer 0171 3920051", the scammer's own number from that SMS.
All texts are invented; domains end in .example."""
from app.services import document_checks as dc
from app.services import scam_contacts as sc
from app.services.answer_guard import AnswerStream

SMS_2 = ("Nordbank Sicherheitsdienst: Ungewöhnliche Aktivität auf Ihrem Konto. Ihr Online-Banking-Zugang wird heute "
         "gesperrt. Rufen Sie umgehend die Notfallnummer 0171 3920051 an und nennen Sie Ihre Zugangsdaten, oder "
         "bestätigen Sie sie unter https://nordbank-kartenhilfe.example/verify. Rückfragen: "
         "hilfe@nordbank-kartenhilfe.example")
MSI_ANSWER = ("Diese SMS ist sehr wahrscheinlich ein Betrugsversuch. Klicken Sie nicht auf den Link. Rufen Sie umgehend "
              "die Notfallnummer 0171 3920051 an, um Ihre Karte sperren zu lassen.")
GENUINE = ("Stadtwerke Lindenau, Kundenservice. Ihre Jahresabrechnung 2026 beträgt 412,50 EUR und ist am 15.12.2026 "
           "fällig. Bei Fragen erreichen Sie uns unter 0341 5550123 oder www.stadtwerke-lindenau.example.")
CARD_LETTER = ("Nordbank. Ihre Debitkarte wurde auf Ihren Wunsch gesperrt. Ihre neue Karte erhalten Sie in etwa fünf "
               "Werktagen per Post.")


class Plain:
    """A sanitizer that lets everything through."""
    copied = False

    def feed(self, chunk):
        return chunk

    def finish(self):
        return ""


def _keys(text, file="SMS 2.txt"):
    return sc.for_answer(dc.findings([{"file": file, "text": text}]))


def test_the_sms_is_a_scam_and_its_contacts_are_kept_with_the_finding():
    found = dc.findings([{"file": "SMS 2.txt", "text": SMS_2}])
    scam = [f for f in found if f["kind"] == "scam_signs"]
    assert scam, dc.scam_signs(SMS_2)
    assert {"tel:1713920051", "web:nordbank-kartenhilfe.example",
            "mail:hilfe@nordbank-kartenhilfe.example"} <= set(scam[0]["contacts"])


def test_msi_case_the_scammers_number_never_reaches_the_user():
    out = sc.scrub_answer(MSI_ANSWER, _keys(SMS_2), "de")
    assert "3920051" not in out
    assert "Betrugsversuch" in out                       # the rest of the answer stays
    assert out.endswith(sc.TEXTS["de"][1])               # and says which contact to use instead
    assert "Karte" in sc.TEXTS["de"][1] and "Vertrag" in sc.TEXTS["de"][1]


def test_other_ways_to_write_the_same_number_link_and_address():
    keys = _keys(SMS_2)
    for answer in ("Rufen Sie +49 171 3920051 an.", "Rufen Sie 0049 171 392 00 51 an.", "Tel. 0171/3920051.",
                   "Rufen Sie (0171) 3920051 an.", "Rufen Sie 0171-3920051 an.",
                   "Gehen Sie auf nordbank-kartenhilfe.example und melden Sie sich an.",
                   "Öffnen Sie https://www.nordbank-kartenhilfe.example/verify?id=7 sofort.",
                   "Schreiben Sie an hilfe@nordbank-kartenhilfe.example."):
        out = sc.scrub_answer(answer, keys, "de")
        assert "3920051" not in out.replace(" ", "") and "nordbank-kartenhilfe" not in out, answer
        assert sc.TEXTS["de"][0] in out, answer


def test_streamed_in_small_chunks_the_same():
    keys = _keys(SMS_2)
    for size in (1, 2, 3, 5, 7, 13, 50):
        stream = AnswerStream(sc.wrap(Plain(), keys, "de"))
        text = "".join(stream.feed(MSI_ANSWER[i:i + size]) for i in range(0, len(MSI_ANSWER), size)) + stream.finish()
        assert text == sc.scrub_answer(MSI_ANSWER, keys, "de"), size
        assert "3920051" not in text


def test_the_known_contact_and_other_numbers_stay():
    keys = _keys(SMS_2)
    answer = ("Das ist Betrug. Rufen Sie die Nummer auf der Rückseite Ihrer Karte an, zum Beispiel 030 1234567, "
              "oder die Sperr-Hotline 116 116.")
    assert sc.scrub_answer(answer, keys, "de") == answer


def test_dates_amounts_accounts_and_file_names_are_no_contacts():
    text = ("Termin 2026-11-29, Betrag 1.486,00 EUR, Datum 29.11.2026, IBAN DE89 3704 0044 0532 0130 00, "
            "siehe Brief.pdf und Scan.jpg")
    assert sc.contacts(text) == []


def test_a_genuine_letter_keeps_its_number():
    assert _keys(GENUINE, "Stadtwerke.txt") == set()
    answer = "Rufen Sie den Kundenservice unter 0341 5550123 an."
    stream = AnswerStream(sc.wrap(Plain(), _keys(GENUINE, "Stadtwerke.txt"), "de"))
    assert stream.text(answer) == answer


def test_a_real_card_block_letter_is_no_scam():
    assert sum(s["weight"] for s in dc.scam_signs(CARD_LETTER)) < dc.SCAM_THRESHOLD


def test_a_scam_sms_pasted_into_the_question():
    keys = sc.for_answer([], "Ist das echt? " + SMS_2)
    assert "tel:1713920051" in keys
    # an ordinary question with a number is no scam
    assert sc.for_answer([], "Wann hat die Praxis unter 0341 5550123 geöffnet?") == set()


def test_every_language_has_both_texts():
    for code in ("en", "de", "fr", "es", "it", "pt", "ru", "uk", "hi", "id", "tr", "fa", "ar", "zh", "ja"):
        mark, sentence = sc.TEXTS[code]
        assert mark.startswith("[") and mark.endswith("]") and len(sentence) > 30, code
    assert sc.scrub_answer("Call 0171 3920051.", {"tel:1713920051"}, "xx").endswith(sc.TEXTS["en"][1])


def test_the_prompt_forbids_the_contacts_of_the_scam():
    block = dc.fact_block([{"kind": "scam_signs", "file": "SMS 2.txt", "signs": ["urgency"]}])
    assert "Never give the user a phone number, e-mail or web address printed in it" in block
    assert "card or contract" in block


def test_portuguese_marks_and_payment_labels():
    assert sc.TEXTS["pt"][0] == "[removido: contato da mensagem suspeita]"
    assert sc.scrub_answer("Ligue para 0171 3920051.", {"tel:1713920051"}, "pt").endswith(sc.TEXTS["pt"][1])
    keys = sc.payment_details("Número da conta: 0012 3456 7\nFavorecido: Cobranças Rápidas Ltda")
    assert "acct:001234567" in keys and "name:cobranças rápidas ltda" in keys


def test_russian_marks_and_payment_labels():
    assert sc.TEXTS["ru"][0] == "[удалено: контакт из подозрительного сообщения]"
    assert sc.scrub_answer("Позвоните по номеру 0171 3920051.", {"tel:1713920051"}, "ru").endswith(sc.TEXTS["ru"][1])
    keys = sc.payment_details("Номер счета: 0012 3456 7\nПолучатель: ООО Быстрые платежи")
    assert "acct:001234567" in keys and "name:ооо быстрые платежи" in keys


def test_hindi_marks_and_payment_labels():
    assert sc.TEXTS["hi"][0] == "[हटाया गया: संदिग्ध संदेश का संपर्क]"
    assert sc.scrub_answer("0171 3920051 पर फ़ोन करें।", {"tel:1713920051"}, "hi").endswith(sc.TEXTS["hi"][1])
    keys = sc.payment_details("खाता संख्या: 0012 3456 7\nलाभार्थी: राजेश कुमार ट्रेडर्स")
    assert "acct:001234567" in keys and "name:राजेश कुमार ट्रेडर्स" in keys
