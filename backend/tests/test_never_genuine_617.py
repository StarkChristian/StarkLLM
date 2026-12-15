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
    "tr": "Ufuknet ödememin başarısız olduğunu söyleyen e-posta gerçek mi?",
    "ar": "\u0647\u0644 \u0627\u0644\u0628\u0631\u064a\u062f \u0627\u0644\u0625\u0644\u0643\u062a\u0631\u0648\u0646\u064a \u0627\u0644\u062e\u0627\u0635 \u0628\u0641\u0634\u0644 \u0633\u062f\u0627\u062f \u0641\u0627\u062a\u0648\u0631\u0629 \u062a\u064a\u0644\u0646\u064a\u0627 \u062d\u0642\u064a\u0642\u064a\u061f",
    "fa": "\u0627\u06cc\u0645\u06cc\u0644\u06cc \u06a9\u0647 \u062f\u0631\u0628\u0627\u0631\u0647 \u0646\u0627\u0645\u0648\u0641\u0642 \u0628\u0648\u062f\u0646 \u067e\u0631\u062f\u0627\u062e\u062a \u0642\u0628\u0636 \u067e\u0631\u062a\u0648\u062a\u0644 \u0622\u0645\u062f\u0647\u060c \u0648\u0627\u0642\u0639\u06cc \u0627\u0633\u062a\u061f",
    "zh": "那封说我星澜通信扣款失败的邮件是真的吗？",
    "ja": "あおばテレコムから届いた「お支払いが確認できません」というメールは本物ですか？",
}
ORDINARY = [
    "What is the real amount I owe?", "Wie hoch ist meine echte Nachzahlung insgesamt", "¿Cuánto cobré neto en noviembre?",
    "Quand dois-je payer la facture ?", "Entro quando devo pagare?", "Faturayı ne zamana kadar ödemeliyim?",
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
    assert genuine_claim.files_for(warnings, Q21["es"]) == ["12.txt"]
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
