"""A letter to write is not a question about the user's documents: "in my" in "the heating in my flat" was a keyword
(chat_pipeline/intent.py). Eight sentences of each kind in each of the ten languages of the app."""
import pytest

from app.services.chat_pipeline.intent import DOCUMENT_WORDS, names_documents

# things to write or ask that are NOT about the user's documents
LETTERS = {
    "en": ["Write a letter to my landlord about the heating in my flat.",
           "Please write an email to my neighbour about the noise in my building.",
           "Help me write a complaint to my landlord about the mould in my bathroom.",
           "Write a short thank-you note to my teacher, she helped me in my first year.",
           "Draft a message to my boss: I am ill and stay in my bed today.",
           "What can I cook with the vegetables in my fridge?",
           "Write a letter to the city about the broken light in my street.",
           "Tell my landlord politely that the window in my kitchen does not close."],
    "de": ["Schreibe einen Brief an meinen Vermieter wegen der Heizung in meiner Wohnung.",
           "Bitte schreibe eine E-Mail an meinen Nachbarn wegen des Lärms in meinem Haus.",
           "Hilf mir, eine Beschwerde an meinen Vermieter über den Schimmel in meinem Bad zu schreiben.",
           "Schreibe meiner Lehrerin einen kurzen Dank, sie hat mir in meinem ersten Jahr geholfen.",
           "Formuliere eine Nachricht an meinen Chef: Ich bin krank und bleibe heute in meinem Bett.",
           "Was kann ich mit dem Gemüse in meinem Kühlschrank kochen?",
           "Schreibe an die Stadt wegen der kaputten Lampe in meiner Straße.",
           "Sag meinem Vermieter höflich, dass das Fenster in meiner Küche nicht schließt."],
    "es": ["Escribe una carta a mi casero sobre la calefacción de mi piso.",
           "Por favor, escribe un correo a mi vecino sobre el ruido en mi edificio.",
           "Ayúdame a redactar una queja a mi casero por el moho en mi baño.",
           "Escribe una breve nota de agradecimiento a mi profesora, me ayudó en mi primer año.",
           "Redacta un mensaje para mi jefe: estoy enfermo y me quedo en mi cama hoy.",
           "¿Qué puedo cocinar con las verduras que hay en mi nevera?",
           "Escribe al ayuntamiento sobre la farola rota en mi calle.",
           "Dile a mi casero con educación que la ventana de mi cocina no cierra."],
    "fr": ["Écris une lettre à mon propriétaire au sujet du chauffage dans mon appartement.",
           "Écris un e-mail à mon voisin au sujet du bruit dans mon immeuble, s'il te plaît.",
           "Aide-moi à rédiger une plainte à mon propriétaire pour la moisissure dans ma salle de bain.",
           "Écris un petit mot de remerciement à ma professeure, elle m'a aidé dans ma première année.",
           "Rédige un message pour mon chef : je suis malade et je reste dans mon lit aujourd'hui.",
           "Que puis-je cuisiner avec les légumes de mon frigo ?",
           "Écris à la mairie à propos du lampadaire cassé dans ma rue.",
           "Dis poliment à mon propriétaire que la fenêtre de ma cuisine ne ferme pas."],
    "it": ["Scrivi una lettera al mio padrone di casa sul riscaldamento nel mio appartamento.",
           "Per favore scrivi un'e-mail al mio vicino sul rumore nel mio palazzo.",
           "Aiutami a scrivere un reclamo al mio padrone di casa per la muffa nel mio bagno.",
           "Scrivi un breve biglietto di ringraziamento alla mia insegnante, mi ha aiutato nel mio primo anno.",
           "Prepara un messaggio per il mio capo: sono malato e oggi resto nel mio letto.",
           "Cosa posso cucinare con le verdure nel mio frigorifero?",
           "Scrivi al comune per il lampione rotto nella mia strada.",
           "Di' con gentilezza al mio padrone di casa che la finestra della mia cucina non si chiude."],
    "tr": ["Ev sahibime dairenin ısıtması hakkında bir mektup yazar mısınız?",
           "Lütfen komşuma binamızdaki gürültü hakkında bir e-posta yazın.",
           "Banyomdaki küf için ev sahibime bir şikâyet yazmama yardım eder misiniz?",
           "Öğretmenime kısa bir teşekkür notu yazar mısınız? İlk yılımda bana yardım etti.",
           "Patronuma bir mesaj hazırlayın: hastayım ve bugün yatağımda kalıyorum.",
           "Buzdolabımdaki sebzelerle ne pişirebilirim?",
           "Belediyeye sokağımdaki bozuk lamba hakkında yazar mısınız?",
           "Ev sahibime mutfağımdaki pencerenin kapanmadığını nazikçe söyler misiniz?"],
    "zh": ["请给我的房东写一封信，说一下我公寓里的暖气问题。",
           "请给我的邻居写一封电子邮件，说一下楼里的噪音。",
           "请帮我给房东写一份投诉，关于我浴室里的霉斑。",
           "请给我的老师写一张简短的感谢便条，她在我的第一年帮助了我。",
           "请给我的老板写一条消息：我生病了，今天待在床上。",
           "我冰箱里的蔬菜可以做什么菜？",
           "请给市政府写信，说一下我街上坏掉的路灯。",
           "请礼貌地告诉我的房东，我厨房的窗户关不上。"],
    "ja": ["大家さんに、私の部屋の暖房について手紙を書いてください。",
           "隣人に、建物の騒音について電子メールを書いてください。",
           "浴室のカビについて、大家さんへの苦情を書くのを手伝ってください。",
           "先生に短いお礼のメモを書いてください。一年目に助けてもらいました。",
           "上司にメッセージを作ってください。病気で今日は寝ています。",
           "冷蔵庫にある野菜で何が作れますか。",
           "私の通りの壊れた街灯について、市に手紙を書いてください。",
           "台所の窓が閉まらないことを、大家さんに丁寧に伝えてください。"],
    "ar": ["اكتب رسالة إلى صاحب البيت عن التدفئة في شقتي.",
           "من فضلك اكتب بريدًا إلكترونيًا إلى جاري عن الضجيج في مبنانا.",
           "ساعدني في كتابة شكوى إلى صاحب البيت عن العفن في حمّامي.",
           "اكتب ملاحظة شكر قصيرة لمعلمتي، فقد ساعدتني في سنتي الأولى.",
           "صغ رسالة إلى مديري: أنا مريض وسأبقى في سريري اليوم.",
           "ماذا أستطيع أن أطبخ بالخضار الموجودة في ثلاجتي؟",
           "اكتب إلى البلدية عن المصباح المكسور في شارعي.",
           "قل لصاحب البيت بلطف إن نافذة مطبخي لا تُغلق."],
    "fa": ["یک نامه به صاحبخانه‌ام درباره‌ی گرمایش آپارتمانم بنویس.",
           "لطفاً یک ایمیل به همسایه‌ام درباره‌ی سروصدا در ساختمانمان بنویس.",
           "کمکم کن یک شکایت به صاحبخانه درباره‌ی کپک حمامم بنویسم.",
           "یک یادداشت کوتاه تشکر برای معلمم بنویس، او در سال اول به من کمک کرد.",
           "یک پیام برای رئیسم بنویس: من بیمارم و امروز در رختخواب می‌مانم.",
           "با سبزی‌های یخچالم چه چیزی می‌توانم بپزم؟",
           "به شهرداری درباره‌ی چراغ خراب خیابانم بنویس.",
           "مؤدبانه به صاحبخانه‌ام بگو پنجره‌ی آشپزخانه‌ام بسته نمی‌شود."],
}

# real questions about the user's documents
QUESTIONS = {
    "en": ["What is in my contract about the notice period?",
           "How much is in my letter from the tax office?",
           "What does my insurance policy say about water damage?",
           "Which date is in my invoice from March?",
           "Summarize my lease agreement.",
           "Is there a deadline in my letter from the bank?",
           "What was written in my last electricity bill?",
           "Find the amount in my bank statement from May."],
    "de": ["Was steht in meinem Vertrag zur Kündigungsfrist?",
           "Wie viel steht in meinem Brief vom Finanzamt?",
           "Was sagt meine Versicherungspolice zu Wasserschäden?",
           "Welches Datum steht in meiner Rechnung vom März?",
           "Fasse meinen Mietvertrag zusammen.",
           "Gibt es in meinem Brief von der Bank eine Frist?",
           "Was stand in meiner letzten Stromrechnung?",
           "Finde den Betrag in meinem Kontoauszug vom Mai."],
    "es": ["¿Qué dice mi contrato sobre el plazo de preaviso?",
           "¿Cuánto figura en mi carta de Hacienda?",
           "¿Qué dice mi póliza de seguro sobre los daños por agua?",
           "¿Qué fecha aparece en mi factura de marzo?",
           "Resume mi contrato de alquiler.",
           "¿Hay un plazo en mi carta del banco?",
           "¿Qué ponía en mi última factura de la luz?",
           "Busca el importe en mi extracto bancario de mayo."],
    "fr": ["Que dit mon contrat sur le délai de préavis ?",
           "Quel montant figure dans ma lettre des impôts ?",
           "Que dit ma police d'assurance sur les dégâts des eaux ?",
           "Quelle date figure dans ma facture de mars ?",
           "Résume mon contrat de location.",
           "Y a-t-il un délai dans ma lettre de la banque ?",
           "Qu'y avait-il dans ma dernière facture d'électricité ?",
           "Trouve le montant dans mon relevé de compte de mai."],
    "it": ["Cosa dice il mio contratto sul termine di preavviso?",
           "Quanto c'è scritto nella mia lettera dell'ufficio delle imposte?",
           "Cosa dice la mia polizza assicurativa sui danni causati dall'acqua?",
           "Quale data c'è nella mia fattura di marzo?",
           "Riassumi il mio contratto di affitto.",
           "C'è una scadenza nella mia lettera della banca?",
           "Cosa c'era scritto nella mia ultima bolletta della luce?",
           "Trova l'importo nel mio estratto conto di maggio."],
    "tr": ["Sözleşmemde ihbar süresi hakkında ne yazıyor?",
           "Vergi dairesinden gelen mektubumda ne kadar yazıyor?",
           "Sigorta poliçem su hasarı hakkında ne diyor?",
           "Mart ayındaki faturamda hangi tarih var?",
           "Kira sözleşmemi özetler misiniz?",
           "Bankadan gelen mektubumda bir süre var mı?",
           "Son elektrik faturamda ne yazıyordu?",
           "Mayıs ayındaki hesap özetimde tutarı bulur musunuz?"],
    "zh": ["我的合同里关于通知期是怎么写的？",
           "税务局寄给我的信里写了多少钱？",
           "我的保险单对水损坏是怎么规定的？",
           "我三月的发票上是哪一天？",
           "请总结一下我的租赁合同。",
           "银行寄给我的信里有期限吗？",
           "我上一张电费账单上写了什么？",
           "请在我五月的银行对账单里找到这笔金额。"],
    "ja": ["私の契約書には解約の予告期間について何と書いてありますか。",
           "税務署からの手紙にはいくらと書いてありますか。",
           "私の保険証券には水害について何と書いてありますか。",
           "三月の請求書には何日と書いてありますか。",
           "私の賃貸契約書を要約してください。",
           "銀行からの手紙に期限はありますか。",
           "最後の電気料金の請求書には何と書いてありましたか。",
           "五月の口座明細書から金額を探してください。"],
    "ar": ["ماذا يقول عقدي عن مدة الإشعار؟",
           "كم المبلغ المكتوب في رسالتي من مصلحة الضرائب؟",
           "ماذا تقول بوليصة التأمين الخاصة بي عن أضرار المياه؟",
           "ما التاريخ المكتوب في فاتورتي لشهر مارس؟",
           "لخّص عقد الإيجار الخاص بي.",
           "هل هناك موعد نهائي في رسالتي من البنك؟",
           "ماذا كان مكتوبًا في آخر فاتورة كهرباء لي؟",
           "ابحث عن المبلغ في كشف حسابي البنكي لشهر مايو."],
    "fa": ["قرارداد من درباره‌ی مهلت اخطار چه می‌گوید؟",
           "در نامه‌ی اداره‌ی مالیات من چقدر نوشته شده است؟",
           "بیمه‌نامه‌ی من درباره‌ی خسارت آب چه می‌گوید؟",
           "در صورت‌حساب مارس من چه تاریخی آمده است؟",
           "قرارداد اجاره‌ی من را خلاصه کن.",
           "آیا در نامه‌ی بانک من مهلتی هست؟",
           "در آخرین قبض برق من چه نوشته بود؟",
           "مبلغ را در صورت‌حساب بانکی ماه مه من پیدا کن."],
}


def _before_the_fix(message: str) -> bool:
    """The list as it was, with "from my" and "in my" alone as keywords."""
    low = message.lower()
    return any(w in low for w in [*DOCUMENT_WORDS, "from my", "in my"])


def test_every_language_has_eight_sentences_of_each_kind():
    assert set(LETTERS) == set(QUESTIONS) == {"en", "de", "es", "fr", "it", "tr", "zh", "ja", "ar", "fa"}
    assert all(len(v) >= 8 for v in [*LETTERS.values(), *QUESTIONS.values()])


@pytest.mark.parametrize("code", sorted(LETTERS))
def test_a_letter_or_a_general_request_is_not_a_question_about_documents(code):
    for sentence in LETTERS[code]:
        assert not names_documents(sentence), sentence


def test_english_document_questions_stay_document_questions():
    for sentence in QUESTIONS["en"]:
        assert names_documents(sentence), sentence


@pytest.mark.parametrize("code", sorted(QUESTIONS))
def test_other_languages_are_judged_as_before(code):
    """The keyword list is English: a question in another language is a document question for the same sentences as before
    (the documents of the user are searched for it in any case when there are some, chat.py); the fix changes only 'in my'."""
    for sentence in QUESTIONS[code]:
        if names_documents(sentence) != _before_the_fix(sentence):
            pytest.fail(sentence)
