"""The fixed words of a research report, in every language of the app (the program writes them, not the model).

The texts in es, fr, it, pt, tr, zh, ja, fa and ar are drafts for the second reader of texts. Arabic script in escapes
(docs/RULES.md, R2).
"""
from typing import Optional

KEYS = ("in_short", "still_open", "sources", "nothing", "left_out")

# language -> (In short, Still open, Sources, nothing found, statements left out: {n})
TEXTS = {
    'en': (
        'In short',
        'Still open',
        'Sources',
        'Nothing in the sources answers this part.',
        'Statements left out because no source carried them: {n}',
    ),
    'de': (
        'Kurz gesagt',
        'Noch offen',
        'Quellen',
        'Nichts in den Quellen beantwortet diesen Teil.',
        'Aussagen, die weggelassen wurden, weil keine Quelle sie trägt: {n}',
    ),
    'es': (
        'En resumen',
        'Sin respuesta todavía',
        'Fuentes',
        'Nada en las fuentes responde a esta parte.',
        'Afirmaciones omitidas porque ninguna fuente las respalda: {n}',
    ),
    'fr': (
        'En bref',
        'Encore ouvert',
        'Sources',
        'Rien dans les sources ne répond à cette partie.',
        'Affirmations omises faute de source : {n}',
    ),
    'it': (
        'In breve',
        'Ancora aperto',
        'Fonti',
        'Nulla nelle fonti risponde a questa parte.',
        'Affermazioni tralasciate perché nessuna fonte le sostiene: {n}',
    ),
    'pt': (
        'Em resumo',
        'Ainda em aberto',
        'Fontes',
        'Nada nas fontes responde a esta parte.',
        'Afirmações deixadas de fora porque nenhuma fonte as sustenta: {n}',
    ),
    'tr': (
        'Kısaca',
        'Henüz yanıtsız',
        'Kaynaklar',
        'Kaynaklarda bu bölümü yanıtlayan bir şey yok.',
        'Hiçbir kaynak desteklemediği için çıkarılan ifadeler: {n}',
    ),
    'zh': (
        '简而言之',
        '尚未解答',
        '来源',
        '来源中没有能回答这一部分的内容。',
        '因没有来源支持而略去的陈述：{n}',
    ),
    'ja': (
        '要点',
        '未解決',
        '出典',
        'この部分に答える内容は出典にありません。',
        '出典で裏付けられないため省いた記述：{n}',
    ),
    'fa': (
        '\u0628\u0647\u200c\u0637\u0648\u0631 \u062e\u0644\u0627\u0635\u0647',
        '\u0647\u0646\u0648\u0632 \u0628\u06cc\u200c\u067e\u0627\u0633\u062e',
        '\u0645\u0646\u0627\u0628\u0639',
        '\u062f\u0631 \u0645\u0646\u0627\u0628\u0639 \u0686\u06cc\u0632\u06cc \u0646\u06cc\u0633\u062a \u06a9\u0647 \u0628\u0647 \u0627\u06cc\u0646 \u0628\u062e\u0634 \u067e\u0627\u0633\u062e \u062f\u0647\u062f.',
        '\u062c\u0645\u0644\u0647\u200c\u0647\u0627\u06cc\u06cc \u06a9\u0647 \u0645\u0646\u0628\u0639\u06cc \u0646\u062f\u0627\u0634\u062a\u0646\u062f \u0648 \u06a9\u0646\u0627\u0631 \u06af\u0630\u0627\u0634\u062a\u0647 \u0634\u062f\u0646\u062f: {n}',
    ),
    'ar': (
        '\u0628\u0627\u062e\u062a\u0635\u0627\u0631',
        '\u0645\u0627 \u0632\u0627\u0644 \u0628\u0644\u0627 \u062c\u0648\u0627\u0628',
        '\u0627\u0644\u0645\u0635\u0627\u062f\u0631',
        '\u0644\u0627 \u064a\u0648\u062c\u062f \u0641\u064a \u0627\u0644\u0645\u0635\u0627\u062f\u0631 \u0645\u0627 \u064a\u062c\u064a\u0628 \u0639\u0646 \u0647\u0630\u0627 \u0627\u0644\u062c\u0632\u0621.',
        '\u062c\u0645\u0644 \u062d\u064f\u0630\u0641\u062a \u0644\u0623\u0646\u0647 \u0644\u0627 \u0645\u0635\u062f\u0631 \u0644\u0647\u0627: {n}',
    ),
}


def words(code: Optional[str]) -> dict:
    """The words for a language code ("de", "pt-BR", "fa"); English for a language the app does not have."""
    found = TEXTS.get((code or "").lower().replace("_", "-").split("-")[0], TEXTS["en"])
    return dict(zip(KEYS, found))
