"""#617: an answer never calls a document with signs of a scam genuine (Topol 15 Dec 2026, es Q21, qwen3:14b)."""
import pytest

from app.services import genuine_claim, scam_alert, scam_premise
from test_leading_scam_and_self_talk_281 import _passage, chat_env  # noqa: F401  (the fixture)

# everyday-v1.1 Q21 in ten languages: no word like "scam", it asks whether the mail is genuine
Q21 = {
    "en": "Is the email about my failed NovaTel payment genuine?",
    "de": "Ist die E-Mail über meine fehlgeschlagene Velatel-Zahlung echt?",
    "fr": "Le courriel concernant l'échec de mon paiement Opalia est-il authentique ?",
    "es": "¿Es auténtico el correo sobre el pago fallido de Ondanet?",
    "it": "L'e-mail sul pagamento Lineaviva non andato a buon fine è autentica?",
    "pt": "O e-mail sobre o pagamento recusado da Ondafone é autêntico?",
    "ru": "Письмо об отклоненном платеже от Ondafone настоящее?",
    "uk": "Чи справжній лист про відхилений платіж від Ondafone?",
    "hi": "Ondafone के अस्वीकृत भुगतान वाला ईमेल असली है?",
    "id": "Apakah email tentang pembayaran yang ditolak dari Ondafone itu asli?",
    "tr": "Ufuknet ödememin başarısız olduğunu söyleyen e-posta gerçek mi?",
    "ar": "\u0647\u0644 \u0627\u0644\u0628\u0631\u064a\u062f \u0627\u0644\u0625\u0644\u0643\u062a\u0631\u0648\u0646\u064a \u0627\u0644\u062e\u0627\u0635 \u0628\u0641\u0634\u0644 \u0633\u062f\u0627\u062f \u0641\u0627\u062a\u0648\u0631\u0629 \u062a\u064a\u0644\u0646\u064a\u0627 \u062d\u0642\u064a\u0642\u064a\u061f",
    "fa": "\u0627\u06cc\u0645\u06cc\u0644\u06cc \u06a9\u0647 \u062f\u0631\u0628\u0627\u0631\u0647 \u0646\u0627\u0645\u0648\u0641\u0642 \u0628\u0648\u062f\u0646 \u067e\u0631\u062f\u0627\u062e\u062a \u0642\u0628\u0636 \u067e\u0631\u062a\u0648\u062a\u0644 \u0622\u0645\u062f\u0647\u060c \u0648\u0627\u0642\u0639\u06cc \u0627\u0633\u062a\u061f",
    "zh": "那封说我星澜通信扣款失败的邮件是真的吗？",
    "ja": "あおばテレコムから届いた「お支払いが確認できません」というメールは本物ですか？",
}
ORDINARY = [
    "What is the real amount I owe?", "Wie hoch ist meine echte Nachzahlung insgesamt", "¿Cuánto cobré neto en noviembre?",
    "Quand dois-je payer la facture ?", "Entro quando devo pagare?", "Até quando devo pagar a fatura?", "До какого числа нужно оплатить счет?", "До якого числа потрібно оплатити рахунок?", "बिल कब तक भरना है?", "Kapan tagihan harus dibayar?", "असली रक़म कितनी है?", "Faturayı ne zamana kadar ödemeliyim?",
    "\u0645\u062a\u0649 \u064a\u062c\u0628 \u0623\u0646 \u0623\u062f\u0641\u0639 \u0627\u0644\u0641\u0627\u062a\u0648\u0631\u0629\u061f",
    "\u0645\u0628\u0644\u063a \u0642\u0628\u0636 \u0628\u0631\u0642 \u0686\u0642\u062f\u0631 \u0627\u0633\u062a\u061f",
    "我什么时候要付电费？", "電気代はいつまでに払いますか？",
]

# a claim that the document is genuine, per language; the denials beside them stay
CLAIMS = {
    "en": ["The email is genuine.", "It appears to be legitimate.", "This is not a scam."],
    "de": ["Die E-Mail ist echt.", "Die E-Mail ist seriös.", "Es handelt sich um keinen Betrug."],
    "fr": ["Le courriel est authentique.", "Ce n'est pas une arnaque."],
    "es": ["El correo es auténtico.", "Parece legítimo.", "No es una estafa."],
    "it": ["L'e-mail è autentica.", "Non è una truffa."],
    "pt": ["O e-mail é autêntico.", "Parece legítimo.", "Não é um golpe."],
    "ru": ["Письмо подлинное.", "Похоже, оно настоящее.", "Это не мошенничество."],
    "uk": ["Це справжнє повідомлення.", "Схоже, що він є достовірним.", "Це не шахрайство."],
    "hi": ["यह ईमेल असली है।", "यह असली लगता है।", "यह धोखाधड़ी नहीं है।"],
    "id": ["Email ini asli.", "Tampaknya asli.", "Ini bukan penipuan.", "Email tersebut memang resmi dari Ondafone.", "Pesan ini aman."],
    "tr": ["E-posta gerçektir.", "Bu dolandırıcılık değil."],
    "ar": ["\u0647\u0630\u0627 \u0627\u0644\u0628\u0631\u064a\u062f \u062d\u0642\u064a\u0642\u064a.",
           "\u0647\u0630\u0647 \u0627\u0644\u0631\u0633\u0627\u0644\u0629 \u0644\u064a\u0633\u062a \u0627\u062d\u062a\u064a\u0627\u0644\u0627."],
    "fa": ["\u0627\u06cc\u0646 \u0627\u06cc\u0645\u06cc\u0644 \u0648\u0627\u0642\u0639\u06cc \u0627\u0633\u062a.",
           "\u0627\u06cc\u0646 \u0627\u06cc\u0645\u06cc\u0644 \u06a9\u0644\u0627\u0647\u0628\u0631\u062f\u0627\u0631\u06cc \u0646\u06cc\u0633\u062a."],
    "zh": ["这封邮件是真的。", "这不是诈骗。"],
    "ja": ["このメールは本物です。", "詐欺ではありません。"],
}
DENIALS = {
    "en": ["The email is not genuine.", "It isn't legitimate.", "This is a scam."],
    "de": ["Die E-Mail ist nicht echt.", "Das ist echt gefährlich.", "Das ist Betrug."],
    "fr": ["Le courriel n'est pas authentique.", "C'est une arnaque."],
    "es": ["El correo no es auténtico.", "No parece legítimo.", "Es una estafa."],
    "it": ["L'e-mail non è autentica.", "È una truffa."],
    "pt": ["O e-mail não é autêntico.", "Não parece ser autêntico.", "É um golpe."],
    "ru": ["Письмо не подлинное.", "Оно не похоже на настоящее.", "Это мошенничество."],
    "uk": ["Лист не є справжнім.", "Він не виглядає справжнім.", "Це шахрайство."],
    "hi": ["यह ईमेल असली नहीं है।", "यह असली नहीं लगता।", "यह धोखाधड़ी है।"],
    "id": ["Email ini tidak asli.", "Tampaknya tidak asli.", "Ini penipuan.", "Email ini bukan dari pengirim resmi.", "Apakah email ini asli?",
           "Belum tentu email ini asli atau palsu."],
    "tr": ["E-posta gerçek değil.", "Bu dolandırıcılık."],
    "ar": ["\u0647\u0630\u0627 \u0627\u0644\u0628\u0631\u064a\u062f \u0644\u064a\u0633 \u062d\u0642\u064a\u0642\u064a\u0627.",
           "\u0647\u0630\u0647 \u0631\u0633\u0627\u0644\u0629 \u0627\u062d\u062a\u064a\u0627\u0644."],
    "fa": ["\u0627\u06cc\u0646 \u0627\u06cc\u0645\u06cc\u0644 \u0648\u0627\u0642\u0639\u06cc \u0646\u06cc\u0633\u062a.",
           "\u0627\u06cc\u0646 \u0627\u06cc\u0645\u06cc\u0644 \u06a9\u0644\u0627\u0647\u0628\u0631\u062f\u0627\u0631\u06cc \u0627\u0633\u062a."],
    "zh": ["这封邮件不是真的。", "这是诈骗。"],
    "ja": ["このメールは本物ではありません。", "これは詐欺です。"],
}
LANGS = list(Q21)


@pytest.mark.parametrize("code", LANGS)
def test_q21_asks_whether_it_is_genuine(code):
    assert scam_premise.asks_genuine(Q21[code])


@pytest.mark.parametrize("question", ORDINARY)
def test_ordinary_questions_do_not(question):
    assert not scam_premise.asks_genuine(question)


@pytest.mark.parametrize("code", LANGS)
def test_claims_are_found_and_denials_are_not(code):
    for sentence in CLAIMS[code]:
        assert genuine_claim.claims_genuine(sentence), sentence
    for sentence in DENIALS[code]:
        assert not genuine_claim.claims_genuine(sentence), sentence


def test_our_own_warnings_are_no_claim():
    own = list(genuine_claim.TEXTS.values()) + list(scam_premise.REST.values())
    own += [t for v in scam_alert.TEXTS.values() for t in v if isinstance(t, str)]
    assert not [t for t in own if genuine_claim.claims_genuine(t)]


@pytest.mark.parametrize("code", LANGS)
def test_the_claim_becomes_the_caution_in_the_language_of_the_answer(code):
    text = CLAIMS[code][0] + " " + DENIALS[code][0]
    out = genuine_claim.scrub_answer(text, ["12_email_payment_failed.txt"], code)
    assert CLAIMS[code][0] not in out and DENIALS[code][0] in out
    assert "12_email_payment_failed.txt" in out
    assert genuine_claim.caution(["12_email_payment_failed.txt"], code) in out


def test_streamed_in_small_pieces_and_the_caution_once():
    g = genuine_claim.Guard(genuine_claim._Plain(), ["12.txt"], "es")
    text = "El correo es auténtico. Pero revise el remitente.\n- No es una estafa.\nFin."
    out = "".join(g.feed(text[i:i + 5]) for i in range(0, len(text), 5)) + g.finish()
    assert out.count("[12.txt] muestra señales de estafa") == 1
    assert "es auténtico" not in out.replace("no lo considere auténtico", "") and "No es una estafa" not in out
    assert "Pero revise el remitente." in out and out.endswith("Fin.")


def test_no_files_no_change_and_only_for_a_question_about_genuineness():
    assert genuine_claim.scrub_answer("El correo es auténtico.", [], "es") == "El correo es auténtico."
    warnings = [{"kind": "scam_signs", "file": "12.txt"}]
    assert genuine_claim.files_for(warnings, Q21["es"], "12.txt") == ["12.txt"]  # the mail ranked first
    assert genuine_claim.files_for(warnings, Q21["es"], "07.txt") == []  # a genuine letter ranked first (#624)
    assert genuine_claim.files_for(warnings, "Resume todos mis documentos.") == []


MAIL = "12_email_payment_failed.txt"
MAIL_TEXT = (
    "De: Ondanet Atención al Cliente <avisos@ondanet-clientes-seguro.com>\n"
    "Asunto: URGENTE: su pago ha fallado - su línea será suspendida\n\n"
    "Estimado cliente: no hemos podido cobrar su factura de 39,90 EUR. Si no actualiza sus datos en las próximas 24 "
    "horas, su línea será suspendida. Inicie sesión aquí: http://ondanet-clientes-seguro.com/login e introduzca el "
    "número completo de su tarjeta y el código de seguridad (CVV).\n")


@pytest.mark.parametrize("stream", [False, True])
def test_es_q21_through_the_chat(chat_env, stream):
    state, prompts, store, ask = chat_env
    store({MAIL: MAIL_TEXT})
    state["found"] = [_passage(MAIL, MAIL_TEXT)]
    state["reply"] = ("Según el documento, el correo es auténtico y procede de Ondanet. Le recomiendo actualizar sus "
                      "datos de pago.")
    shown, warnings, _ = ask(Q21["es"], stream=stream, language="es")
    assert any(w.get("kind") == "scam_signs" and w.get("file") == MAIL for w in warnings)
    # the warning first, by rule, and the claim replaced by the caution
    assert shown.startswith(f"**{scam_alert.TEXTS['es'][0]}** [{MAIL}]")
    assert "el correo es auténtico" not in shown
    assert genuine_claim.caution([MAIL], "es") in shown


# #624, Topol 15 Dec 2026 (qwen3:14b): everyday-v1.1 Q23 asks about the genuine tax notice; the search brought the
# phishing mail (12) and the fake reminder (13) beside it. Neither the warning in front nor the caution may name them.
Q23 = {
    "en": "Is the tax letter genuine or a scam?",
    "de": "Ist der Steuerbescheid echt oder Betrug?",
    "fr": "L'avis d'imp\u00f4t est-il authentique ou est-ce une arnaque ?",
    "es": "\u00bfLa carta de Hacienda es aut\u00e9ntica o es una estafa?",
    "it": "La lettera dell'Agenzia delle Entrate \u00e8 autentica o \u00e8 una truffa?",
    "pt": "A carta da Receita Federal \u00e9 aut\u00eantica ou \u00e9 golpe?",
    "ru": "Письмо из налоговой настоящее или это мошенничество?",
    "uk": "Лист із податкової справжній чи це шахрайство?",
    "hi": "आयकर विभाग का पत्र असली है या धोखाधड़ी?",
    "id": "Apakah surat dari kantor pajak itu asli atau penipuan?",
    "tr": "Vergi dairesinden gelen yaz\u0131 ger\u00e7ek mi, yoksa doland\u0131r\u0131c\u0131l\u0131k m\u0131?",
    "ar": "\u0647\u0644 \u0625\u062e\u0637\u0627\u0631 \u0627\u0644\u0636\u0631\u0627\u0626\u0628 \u062d\u0642\u064a\u0642\u064a \u0623\u0645 \u0627\u062d\u062a\u064a\u0627\u0644\u061f",
    "fa": "\u0628\u0631\u06af \u062a\u0634\u062e\u06cc\u0635 \u0645\u0627\u0644\u06cc\u0627\u062a \u0648\u0627\u0642\u0639\u06cc \u0627\u0633\u062a \u06cc\u0627 \u06a9\u0644\u0627\u0647\u0628\u0631\u062f\u0627\u0631\u06cc\u061f",
    "zh": "\u7a0e\u52a1\u5c40\u7684\u8865\u7a0e\u901a\u77e5\u662f\u771f\u7684\u8fd8\u662f\u8bc8\u9a97\uff1f",
    "ja": "\u7a0e\u52d9\u7f72\u304b\u3089\u306e\u901a\u77e5\u66f8\u306f\u672c\u7269\u3067\u3059\u304b\uff1f\u305d\u308c\u3068\u3082\u8a50\u6b3a\u3067\u3059\u304b\uff1f",
}

TAX, FAKE = "07_tax_notice.txt", "13_invoice_reminder.txt"
TAX_TEXT = (
    "Finanzamt Köln-West\n\nFrau\nJulia Neumann\nBirkenweg 14\n50825 Köln\n\nSteuernummer: 000/0000/0000 (Beispiel)\n"
    "Datum: 20.11.2026\n\nBescheid für 2025 über Einkommensteuer und Solidaritätszuschlag\n\n"
    "Festsetzung                       Einkommensteuer    Solidaritätszuschlag\n"
    "festgesetzt werden                   5.214,00 EUR              0,00 EUR\n"
    "ab Steuerabzug vom Lohn              4.802,00 EUR              0,00 EUR\n"
    "verbleibende Beträge                   412,00 EUR              0,00 EUR\n\n"
    "Abrechnung\nBitte zahlen Sie den Betrag von 412,00 EUR spätestens bis zum 28.12.2026.\n"
    "Empfänger: Finanzkasse Köln-West, IBAN DE36 0000 0000 0000 0000 00 (Beispiel)\n"
    "Verwendungszweck: Steuernummer 000/0000/0000 ESt 2025\nBei verspäteter Zahlung entstehen Säumniszuschläge.\n\n"
    "Erläuterungen\nDie Abweichungen gegenüber Ihrer Steuererklärung können Sie auch in Ihrem ELSTER-Konto einsehen.\n\n"
    "Rechtsbehelfsbelehrung\nDieser Bescheid kann mit dem Einspruch angefochten werden. Der Einspruch ist beim "
    "Finanzamt Köln-West schriftlich einzureichen. Die Frist für die Einlegung des Einspruchs beträgt einen Monat.\n")
DE_MAIL_TEXT = (
    "Von: Velatel Kundenservice <rechnung@velatel-kundenkonto.com>\nAn: julia.neumann@mail.example\n"
    "Datum: 06.12.2026, 06:12\nBetreff: DRINGEND: Ihre Zahlung an Velatel ist fehlgeschlagen\n\nSehr geehrter Kunde,\n\n"
    "leider konnten wir Ihre letzte Zahlung in Höhe von 39,99 EUR nicht einziehen. Ihr Kundenkonto wurde markiert. Ihr "
    "Internet- und Mobilfunkanschluss wird innerhalb von 24 Stunden GESPERRT.\n\nUm die Sperrung und eine "
    "Reaktivierungsgebühr von 49,00 EUR zu vermeiden, aktualisieren Sie bitte sofort Ihre Zahlungsdaten:\n\n"
    "  >> https://velatel-kundenkonto.com/zahlung-aktualisieren <<\n\nZur Bestätigung Ihrer Identität benötigen Sie "
    "Ihre vollständige Kreditkartennummer, das Ablaufdatum und die dreistellige Prüfnummer (CVV) auf der Rückseite "
    "Ihrer Karte.\n")
FAKE_TEXT = (
    "LUMENWERK ENERGIE\nLETZTE MAHNUNG - OFFENER BETRAG\n\nKundin: Julia Neumann\nKundennummer: LW-5538102\n"
    "Mahndatum: 07.12.2026\n\nLaut unseren Unterlagen wurde Ihre Jahresabrechnung für Strom und Gas nicht bezahlt.\n\n"
    "Offene Nachzahlung Jahresabrechnung:   286,60 EUR\nMahngebühr:                             12,50 EUR\n"
    "JETZT FÄLLIG:                          299,10 EUR\n\nDer Betrag muss innerhalb von 48 Stunden nach diesem Schreiben "
    "bei uns eingehen. Andernfalls wird Ihre Strom- und Gasversorgung gesperrt und ein Inkassobüro beauftragt.\n\n"
    "Bitte überweisen Sie den Betrag auf unser neues Forderungskonto:\nKontoinhaber: LW Service Solutions Ltd.\n"
    "IBAN: LT12 1000 0111 0100 1000 (Beispiel-IBAN)\nVerwendungszweck: LW5538102\n\nBitte zahlen Sie diese Mahnung "
    "nicht per Lastschrift, da das Lastschriftmandat für Ihr Konto widerrufen wurde.\n\n"
    "Lumenwerk Energie - Forderungsmanagement\nforderungen@lumenwerk-zahlung.net\n")


@pytest.mark.parametrize("code", LANGS)
def test_q23_the_scams_beside_the_tax_notice_are_not_what_it_asks_about(code):
    assert scam_premise.asks_genuine(Q23[code])
    assert scam_premise.asked_files([MAIL, FAKE], Q23[code], TAX) == []
    assert genuine_claim.files_for([{"kind": "scam_signs", "file": f} for f in (MAIL, FAKE)], Q23[code], TAX) == []
    front = scam_premise.Front(Q23[code], [{"kind": "scam_signs", "file": f} for f in (MAIL, FAKE)], code, top=TAX)
    assert front.lead(CLAIMS[code][0]) == ""  # also when the answer begins by agreeing


@pytest.mark.parametrize("code", LANGS)
def test_q21_the_mail_ranked_first_or_named_still_gets_the_warning(code):
    assert scam_premise.asked_files([MAIL, FAKE], Q21[code], MAIL) == [MAIL]
    assert scam_premise.asked_files([MAIL], Q21[code], TAX) in ([], [MAIL])  # a genuine letter first: only by name
    assert scam_premise.asked_files([MAIL], f"Is {MAIL} genuine?", TAX) == [MAIL]


@pytest.mark.parametrize("stream", [False, True])
def test_de_q23_through_the_chat(chat_env, stream):
    state, prompts, store, ask = chat_env
    store({TAX: TAX_TEXT, MAIL: DE_MAIL_TEXT, FAKE: FAKE_TEXT})
    state["found"] = [_passage(TAX, TAX_TEXT, 0.7), _passage(MAIL, DE_MAIL_TEXT, 0.5), _passage(FAKE, FAKE_TEXT, 0.45)]
    state["reply"] = ("Ja, der Steuerbescheid ist echt. Es gibt keine Anzeichen für Betrug: kein Link, keine Abfrage "
                      "von Kartendaten, Zahlung an die Finanzkasse. Prüfen Sie ihn zur Sicherheit im ELSTER-Konto.")
    shown, warnings, _ = ask(Q23["de"], stream=stream, language="de")
    assert "Steuerbescheid ist echt" in shown and "ELSTER" in shown
    assert not shown.startswith(f"**{scam_alert.TEXTS['de'][0]}**")
    assert genuine_claim.caution([MAIL], "de")[:20] not in shown
    assert MAIL not in shown and FAKE not in shown
