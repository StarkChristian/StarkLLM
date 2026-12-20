"""What a model says in a summary about the user's words, put right by the user's words (services/summary_remarks.py)."""
import pytest

from app.services import summary_check as sc
from app.services import summary_remarks as remarks
from app.services import summary_sections as sec

OPEN, DECISIONS = remarks.OPEN, remarks.DECISIONS

# language, the line with its remark, the line without it, what the user had told long before
NOT_GIVEN = [
    ("en", "End the toast with the «canoe» story (details not yet provided)", "Memory 2, from Ivo: in 2011 the canoe turned over, the lunch swam away and grandma laughed until it got dark."),
    ("de", "Die Rede endet mit der Geschichte vom „Kanu“ (Einzelheiten noch nicht genannt)", "Erinnerung 2, von Ivo: 2011 kippte das Kanu um, das Essen schwamm davon und Oma lachte bis zum Abend."),
    ("fr", "Finir avec l'histoire du « canoë » (détails pas encore fournis)", "Souvenir 2, d'Ivo : en 2011 le canoë s'est retourné, le repas est parti dans l'eau et mamie a ri jusqu'au soir."),
    ("es", "Terminar con la historia de la «canoa» (los detalles no se han proporcionado)", "Recuerdo 2, de Ivo: en 2011 la canoa volcó, la comida se fue nadando y la abuela rio hasta la noche."),
    ("it", "Finire con la storia della «canoa» (dettagli non ancora forniti)", "Ricordo 2, di Ivo: nel 2011 la canoa si rovesciò, il pranzo finì in acqua e la nonna rise fino a sera."),
    ("tr", "Konuşma «kano» hikayesiyle bitsin (ayrıntılar henüz verilmedi)", "Anı 2, Ivo'dan: 2011 yılında kano devrildi, yemekler suya gitti ve babaannem akşama kadar güldü."),
    ("zh", "讲话以“独木舟”的故事结尾（详情尚未提供）", "回忆二，来自伊沃：2011年独木舟翻了，午饭漂走了，奶奶一直笑到天黑，大家全身都湿了。"),
    ("ja", "スピーチは「カヌー」の話で終える（詳細はまだ提供されていない）", "思い出その二、イヴォから：2011年にカヌーがひっくり返り、お弁当が流れて、祖母は暗くなるまで笑っていました。"),
    ("ar", "\u062a\u0646\u062a\u0647\u064a \u0627\u0644\u0643\u0644\u0645\u0629 \u0628\u0642\u0635\u0629 «\u0627\u0644\u0642\u0627\u0631\u0628» (\u0627\u0644\u062a\u0641\u0627\u0635\u064a\u0644 \u0644\u0645 \u062a\u0630\u0643\u0631 \u0628\u0639\u062f)", "\u0627\u0644\u0630\u0643\u0631\u0649 \u0662\u060c \u0645\u0646 \u0625\u064a\u0641\u0648: \u0641\u064a \u0631\u062d\u0644\u0629 \u0633\u0646\u0629 2011 \u0627\u0646\u0642\u0644\u0628 \u0627\u0644\u0642\u0627\u0631\u0628 \u0648\u0630\u0647\u0628 \u0627\u0644\u0637\u0639\u0627\u0645 \u0645\u0639 \u0627\u0644\u0645\u0627\u0621 \u0648\u0636\u062d\u0643\u062a \u062c\u062f\u062a\u064a \u062d\u062a\u0649 \u0627\u0644\u0645\u0633\u0627\u0621."),
    ("fa", "\u067e\u0627\u06cc\u0627\u0646 \u0633\u062e\u0646\u0631\u0627\u0646\u06cc \u0628\u0627 «\u0645\u0627\u062c\u0631\u0627\u06cc \u0642\u0627\u06cc\u0642» (\u062c\u0632\u0626\u06cc\u0627\u062a \u0647\u0646\u0648\u0632 \u0627\u0631\u0627\u0626\u0647 \u0646\u0634\u062f\u0647 \u0627\u0633\u062a)", "\u062e\u0627\u0637\u0631\u0647\u200c\u06cc \u06f2\u060c \u0627\u0632 \u0627\u06cc\u0648\u0648: \u062f\u0631 \u0633\u0627\u0644 \u06f1\u06f3\u06f9\u06f0 \u0642\u0627\u06cc\u0642 \u0628\u0631\u06af\u0634\u062a\u060c \u0646\u0627\u0647\u0627\u0631 \u0631\u0627 \u0622\u0628 \u0628\u0631\u062f \u0648 \u0645\u0627\u062f\u0631\u0628\u0632\u0631\u06af \u062a\u0627 \u063a\u0631\u0648\u0628 \u0645\u06cc\u200c\u062e\u0646\u062f\u06cc\u062f."),
]
# language, a question that only asks for advice, the advice as the model stored it, what the user says next
ADVICE = [
    ("en", "Is it better to give the toast before the cake or after it?", "The toast is given before the cake", "Add a sentence about her garden."),
    ("de", "Soll ich die Rede vor dem Kuchen halten oder danach?", "Die Rede wird vor dem Kuchen gehalten", "Schreib noch einen Satz über ihren Garten."),
    ("fr", "Vaut-il mieux faire le discours avant le gâteau ou après ?", "Le discours se fait avant le gâteau", "Ajoute une phrase sur son jardin."),
    ("es", "¿Es mejor dar el discurso antes de la tarta o después?", "El discurso se da antes de la tarta", "Añade una frase sobre su jardín."),
    ("it", "È meglio fare il discorso prima della torta oppure dopo?", "Il discorso si fa prima della torta", "Aggiungi una frase sul suo giardino."),
    ("tr", "Konuşmayı pastadan önce mi yapmalıyım yoksa sonra mı?", "Konuşma pastadan önce yapılacak", "Bahçesi hakkında bir cümle ekle."),
    ("zh", "我应该在切蛋糕之前讲话，还是之后？", "在切蛋糕之前讲话", "再加一句关于她花园的话。"),
    ("ja", "スピーチはケーキの前がいいですか、それとも後がいいですか？", "スピーチはケーキの前に行う", "彼女の庭について一文を加えてください。"),
    ("ar", "\u0647\u0644 \u0623\u0644\u0642\u064a \u0627\u0644\u0643\u0644\u0645\u0629 \u0642\u0628\u0644 \u0627\u0644\u0643\u0639\u0643\u0629 \u0623\u0645 \u0628\u0639\u062f\u0647\u0627\u061f", "\u062a\u0644\u0642\u0649 \u0627\u0644\u0643\u0644\u0645\u0629 \u0642\u0628\u0644 \u0627\u0644\u0643\u0639\u0643\u0629", "\u0623\u0636\u0641 \u062c\u0645\u0644\u0629 \u0639\u0646 \u062d\u062f\u064a\u0642\u062a\u0647\u0627."),
    ("fa", "\u0628\u0647\u062a\u0631 \u0627\u0633\u062a \u0633\u062e\u0646\u0631\u0627\u0646\u06cc \u0642\u0628\u0644 \u0627\u0632 \u06a9\u06cc\u06a9 \u0628\u0627\u0634\u062f \u06cc\u0627 \u0628\u0639\u062f \u0627\u0632 \u0622\u0646\u061f", "\u0633\u062e\u0646\u0631\u0627\u0646\u06cc \u0642\u0628\u0644 \u0627\u0632 \u06a9\u06cc\u06a9 \u0627\u0646\u062c\u0627\u0645 \u0645\u06cc\u200c\u0634\u0648\u062f", "\u06cc\u06a9 \u062c\u0645\u0644\u0647 \u0647\u0645 \u062f\u0631\u0628\u0627\u0631\u0647\u200c\u06cc \u0628\u0627\u063a\u0686\u0647\u200c\u0627\u0634 \u0627\u0636\u0627\u0641\u0647 \u06a9\u0646."),
]
# language, the user's sentence, the label in the summary, what has to stand there
LABELS = [
    ("en", "My customer is Ms Orla Finch, customer number 20714.", "Orla Finch, phone number: 20714", "Orla Finch, customer number 20714"),
    ("de", "Meine Kundin ist Orla Finch, Kundennummer 20714.", "Orla Finch, Telefonnummer: 20714", "Orla Finch, Kundennummer 20714"),
    ("fr", "Ma cliente est Orla Finch, numéro de client 20714.", "Orla Finch, téléphone : 20714", "Orla Finch, numéro de client 20714"),
    ("es", "Mi clienta es Orla Finch, número de cliente 20714.", "Orla Finch, teléfono: 20714", "Orla Finch, número de cliente 20714"),
    ("it", "La mia cliente è Orla Finch, numero cliente 20714.", "Orla Finch, telefono: 20714", "Orla Finch, numero cliente 20714"),
    ("tr", "Müşterim Orla Finch, müşteri numarası 20714.", "Orla Finch, telefon: 20714", "Orla Finch, müşteri numarası 20714"),
    ("zh", "我的客户是芬奇女士，客户编号 20714。", "芬奇女士，电话：20714", "芬奇女士，客户编号 20714"),
    ("ja", "お客様はフィンチさん、顧客番号 20714 です。", "フィンチさん、電話番号：20714", "フィンチさん、顧客番号 20714"),
    ("ar", "\u0639\u0645\u064a\u0644\u062a\u064a \u0647\u064a \u0627\u0644\u0633\u064a\u062f\u0629 \u0641\u064a\u0646\u0634\u060c \u0631\u0642\u0645 \u0627\u0644\u0639\u0645\u064a\u0644 20714.", "\u0627\u0644\u0633\u064a\u062f\u0629 \u0641\u064a\u0646\u0634\u060c \u0631\u0642\u0645 \u0627\u0644\u0647\u0627\u062a\u0641: 20714", "\u0627\u0644\u0633\u064a\u062f\u0629 \u0641\u064a\u0646\u0634\u060c \u0631\u0642\u0645 \u0627\u0644\u0639\u0645\u064a\u0644 20714"),
    ("fa", "\u0645\u0634\u062a\u0631\u06cc\u200c\u0627\u0645 \u062e\u0627\u0646\u0645 \u0641\u06cc\u0646\u0686 \u0627\u0633\u062a\u060c \u0634\u0645\u0627\u0631\u0647\u200c\u06cc \u0645\u0634\u062a\u0631\u06cc \u06f2\u06f0\u06f7\u06f1\u06f4.", "\u062e\u0627\u0646\u0645 \u0641\u06cc\u0646\u0686\u060c \u0634\u0645\u0627\u0631\u0647 \u062a\u0645\u0627\u0633 (\u0645\u0634\u062a\u0631\u06cc): \u06f2\u06f0\u06f7\u06f1\u06f4", "\u062e\u0627\u0646\u0645 \u0641\u06cc\u0646\u0686\u060c \u0634\u0645\u0627\u0631\u0647\u200c\u06cc \u0645\u0634\u062a\u0631\u06cc \u06f2\u06f0\u06f7\u06f1\u06f4"),
]


def mended(section, line, told):
    sections = {section: [line]}
    remarks.mend(sections, told)
    return sections


@pytest.mark.parametrize("code, line, told", NOT_GIVEN)
def test_not_yet_given_goes_when_the_user_told_it_and_the_words_come_back(code, line, told):
    out = mended(sec.STANDING, line, ["Hello.", told, "Make it warm."])
    kept = out[sec.STANDING][0]
    assert line.startswith(kept) and not kept.endswith((")", "）")) and out[sec.FACTS] == [told]


@pytest.mark.parametrize("code, line, told", NOT_GIVEN)
def test_not_yet_given_stays_when_nothing_tells_of_it(code, line, told):
    wish = line.split("(")[0].split("（")[0]      # it names the thing too, and tells nothing of it
    assert mended(sec.STANDING, line, ["Hello.", wish, "Make it warm."]) == {sec.STANDING: [line]}


def test_what_the_remark_itself_names_must_be_in_the_users_words():
    line = "Invite the «Harbour Choir» (phone number not yet given)"
    assert mended(sec.FACTS, line, ["The Harbour Choir sang at our wedding, eleven people in yellow raincoats and one very old dog."]) == {sec.FACTS: [line]}


@pytest.mark.parametrize("code, question, advice, following", ADVICE)
def test_an_advice_the_user_never_answered_is_no_decision(code, question, advice, following):
    out = mended(DECISIONS, advice, ["Hello.", question, following])
    assert out == {DECISIONS: [], OPEN: [f"{question} \u2192 {advice} (?)"]}


@pytest.mark.parametrize("answer", ["Good, before the cake then.", "Before the cake is better, I will give the toast there.", "Good, thanks.", "Yes, let's do that. And add a sentence about her garden.", "That helps.", None])
def test_a_decision_the_user_made_or_may_have_made_stays(answer):
    question, advice = ADVICE[0][1:3]
    assert mended(DECISIONS, advice, ["Hello.", question] + ([answer] if answer else [])) == {DECISIONS: [advice]}


def test_a_new_time_told_with_the_question_stays_a_decision():
    told = ["The party starts later: not at 17:00, at 18:30. Is it better to give the toast before the cake or after it?", "Add a sentence about her garden."]
    line = "The party starts at 18:30, not at 17:00"
    assert mended(DECISIONS, line, told) == {DECISIONS: [line]}


@pytest.mark.parametrize("code, told, line, right", LABELS)
def test_a_number_has_the_label_the_user_gave_it(code, told, line, right):
    assert mended(sec.FACTS, line, [told]) == {sec.FACTS: [right]}


@pytest.mark.parametrize("told", ["Her phone number is 20714.", "Customer number 20714. Her phone is 20714 too.", "Orla Finch, 20714.", "Nothing about it."])
def test_a_phone_number_stays_one_and_so_does_what_is_not_clear(told):
    line = "Orla Finch, phone number: 20714"
    assert mended(sec.FACTS, line, [told]) == {sec.FACTS: [line]}


def test_in_the_check_of_a_summary():
    told = [LABELS[0][1], NOT_GIVEN[0][2], ADVICE[0][1], ADVICE[0][3]]
    turns = [sc.Turn(t, user) for text in told for t, user in ((text, True), ("Noted.", False))]
    out = sec.read(sc.checked(f"{sec.STANDING}:\n- {NOT_GIVEN[0][1]}\n{sec.FACTS}:\n- {LABELS[0][2]}\n{DECISIONS}:\n- {ADVICE[0][2]}\n", "", turns, 8192, told=told))
    assert LABELS[0][3] in out[sec.FACTS] and NOT_GIVEN[0][2] in out[sec.FACTS] and "not yet" not in str(out)
    assert not out.get(DECISIONS) and any(ADVICE[0][2] in line and line.endswith("(?)") for line in out[OPEN])


def test_the_newest_wish_comes_before_an_older_one():
    """MSI, 20 December 2026: "end with the tent story" was refused, because the chat had "agreed" on another end before."""
    from app.services import chat_compaction as cc
    line, = cc._style_reminder(f"{sec.STANDING}:\n- End with a birthday wish\n")
    assert "End with a birthday wish" in line and "except where the newest message asks for something else" in line


@pytest.mark.parametrize("answer", ["Sounds good, let's go with that.", "I'll do exactly that.", "Makes sense, I will take your advice then.", "Dann machen wir das so."])
def test_a_longer_yes_is_a_yes(answer):
    question, advice = ADVICE[0][1:3]
    assert mended(DECISIONS, advice, ["Hello.", question, answer]) == {DECISIONS: [advice]}
