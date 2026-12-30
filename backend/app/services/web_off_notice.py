"""The line in front of an answer when the question arrived with web search on while StarkLLM is Offline or
Confidential (an old client, a race with the switch). The web search is not made, no connection is opened, and the answer
comes from the documents; this line says so, in the language of the question, so the user does not wonder where the
web data is.

The texts in fr, es, it, pt, ru, tr, ar, fa, zh and ja are drafts. Arabic script in escapes (docs/RULES.md, R2).
"""
import re
from typing import Optional

# language -> (Offline, Confidential)
TEXTS = {
    'en': ('Web search is off in Offline mode; answered from your documents only.',
           'Web search is off in Confidential mode; answered from your documents only.'),
    'de': ('Die Websuche ist im Modus Offline aus; beantwortet nur aus Ihren Dokumenten.',
           'Die Websuche ist im Modus Vertraulich aus; beantwortet nur aus Ihren Dokumenten.'),
    'es': ('La búsqueda web está desactivada en el modo Sin conexión; respondido solo con tus documentos.',
           'La búsqueda web está desactivada en el modo Confidencial; respondido solo con tus documentos.'),
    'fr': ('La recherche web est désactivée en mode Hors ligne ; réponse donnée uniquement à partir de vos documents.',
           'La recherche web est désactivée en mode Confidentiel ; réponse donnée uniquement à partir de vos documents.'),
    'it': ('La ricerca web è disattivata in modalità Offline; risposta data solo dai tuoi documenti.',
           'La ricerca web è disattivata in modalità Riservato; risposta data solo dai tuoi documenti.'),
    'pt': ('A pesquisa na web fica desativada no modo Offline; resposta dada só com base nos seus documentos.',
           'A pesquisa na web fica desativada no modo Confidencial; resposta dada só com base nos seus documentos.'),
    'ru': ('Поиск в интернете отключен в режиме «Офлайн»; ответ дан только по вашим документам.',
           'Поиск в интернете отключен в режиме «Конфиденциально»; ответ дан только по вашим документам.'),
    'uk': ('Пошук в інтернеті вимкнено в режимі «Офлайн»; відповідь дано лише за вашими документами.',
           'Пошук в інтернеті вимкнено в режимі «Конфіденційно»; відповідь дано лише за вашими документами.'),
    'hi': ('“ऑफ़लाइन” मोड में वेब खोज बंद है; जवाब सिर्फ़ आपके दस्तावेज़ों के आधार पर दिया गया है।',
           '“गोपनीय” मोड में वेब खोज बंद है; जवाब सिर्फ़ आपके दस्तावेज़ों के आधार पर दिया गया है।'),
    'id': ('Pencarian web nonaktif dalam mode Offline; jawaban hanya berdasarkan dokumen Anda.',
           'Pencarian web nonaktif dalam mode Rahasia; jawaban hanya berdasarkan dokumen Anda.'),
    'tr': ('Web araması Çevrimdışı modunda kapalı; yanıt yalnızca belgelerinizden verildi.',
           'Web araması Gizli modda kapalı; yanıt yalnızca belgelerinizden verildi.'),
    'zh': ('“离线”模式下网页搜索已关闭；仅根据你的文档回答。',
           '“机密”模式下网页搜索已关闭；仅根据你的文档回答。'),
    'ja': ('オフラインモードではウェブ検索はオフです。文書のみから回答しました。',
           '機密モードではウェブ検索はオフです。文書のみから回答しました。'),
    'ar': ("\u0627\u0644\u0628\u062d\u062b \u0639\u0644\u0649 \u0627\u0644\u0648\u064a\u0628 \u0645\u062a\u0648\u0642\u0641 \u0641\u064a \u0648\u0636\u0639 \u00ab\u062f\u0648\u0646 \u0627\u062a\u0635\u0627\u0644\u00bb\u061b \u0627\u0644\u0625\u062c\u0627\u0628\u0629 \u0645\u0646 \u0645\u0633\u062a\u0646\u062f\u0627\u062a\u0643 \u0641\u0642\u0637.",
           "\u0627\u0644\u0628\u062d\u062b \u0639\u0644\u0649 \u0627\u0644\u0648\u064a\u0628 \u0645\u062a\u0648\u0642\u0641 \u0641\u064a \u0627\u0644\u0648\u0636\u0639 \u00ab\u0633\u0631\u0651\u064a\u00bb\u061b \u0627\u0644\u0625\u062c\u0627\u0628\u0629 \u0645\u0646 \u0645\u0633\u062a\u0646\u062f\u0627\u062a\u0643 \u0641\u0642\u0637."),
    'fa': ("\u062c\u0633\u062a\u062c\u0648\u06cc \u0648\u0628 \u062f\u0631 \u062d\u0627\u0644\u062a \u0622\u0641\u0644\u0627\u06cc\u0646 \u062e\u0627\u0645\u0648\u0634 \u0627\u0633\u062a\u061b \u067e\u0627\u0633\u062e \u0641\u0642\u0637 \u0627\u0632 \u0633\u0646\u062f\u0647\u0627\u06cc \u0634\u0645\u0627 \u062f\u0627\u062f\u0647 \u0634\u062f.",
           "\u062c\u0633\u062a\u062c\u0648\u06cc \u0648\u0628 \u062f\u0631 \u062d\u0627\u0644\u062a \u0645\u062d\u0631\u0645\u0627\u0646\u0647 \u062e\u0627\u0645\u0648\u0634 \u0627\u0633\u062a\u061b \u067e\u0627\u0633\u062e \u0641\u0642\u0637 \u0627\u0632 \u0633\u0646\u062f\u0647\u0627\u06cc \u0634\u0645\u0627 \u062f\u0627\u062f\u0647 \u0634\u062f."),
}


def notice(level: str, language: Optional[str]) -> str:
    code = (language or "en").lower().split("-")[0]
    offline, confidential = TEXTS.get(code, TEXTS["en"])
    return (confidential if level == "confidential" else offline) + "\n\n"


_NOTICE = re.compile(r"\A(?:" + "|".join(re.escape(t) for pair in TEXTS.values() for t in pair) + r")\s*(?:\n+|\Z)")


def strip(answer: str) -> str:
    """An earlier answer as a model may read it again: without this line in front of it."""
    return _NOTICE.sub("", answer or "")
