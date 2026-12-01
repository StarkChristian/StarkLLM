"""The user says not to use the documents ("Do not use documents.", "Antworten Sie ohne meine Unterlagen zu verwenden").

Found on the MSI (2.7.1-t1): such a question still searched the documents (the word "documents" even made it a document
question) and showed five of them as sources under a general answer. Now nothing is searched, the model gets no passage
and no source is shown.

Only a plain instruction about all documents counts: with a file name in the question, or with words that choose some
of the documents ("do not use the documents from 2024"), the question is about documents after all.
Rules only, no model call; the ten languages of the app.
"""
import re

_FILE = re.compile(r"\.(pdf|docx?|odt|rtf|txt|md|csv|xlsx?|pptx?|epub|eml|msg|png|jpe?g|tiff?|webp)\b", re.IGNORECASE)

# nothing comes after the noun that chooses some of the documents
_END = (r"(?=\s*(?:$|[.,;:!?)»”\"\n–-]|(?:for|to|in) (?:this|the|your|my|answer|it)\b|here\b|at all\b|now\b|but\b|and\b|und\b|"
        r"für\b|dafür\b|dabei\b|hier\b|sondern\b|aber\b|pour\b|ici\b|mais\b|et\b|para\b|aquí\b|pero\b|y\b|per\b|qui\b|ma\b|e\b))")
_EN = r"(?:documents|files|letters|uploads|knowledge base|document|file)"
_DE = r"(?:dokumente|dokumenten|unterlagen|dateien|briefe|briefen|wissensdatenbank)"
_FR = r"(?:documents|fichiers|courriers|base de connaissances|document|fichier)"
_ES = r"(?:documentos|archivos|cartas|base de conocimiento|documento|archivo)"
_IT = r"(?:documenti|file|lettere|base di conoscenza|documento)"

_RULES = [re.compile(p, re.IGNORECASE) for p in (
    # English
    r"\b(?:do not|don['’]?t|never|without)\s+(?:use|using|consult(?:ing)?|search(?:ing)?|read(?:ing)?|cit(?:e|ing)|look(?:ing)? (?:at|in|into|through)|refer(?:ring)? to|rely(?:ing)? on)\s+"
    rf"(?:any(?: of (?:my|the))?|my|the|these|those|all)?\s*(?:own |uploaded )?{_EN}{_END}",
    # German
    rf"\b(?:verwende|verwenden|benutze|benutzen|nutze|nutzen|nimm|nehmen|lies|lesen|durchsuche|durchsuchen)(?:\s+sie)?(?:\s+(?:bitte|dafür|dabei|hier))*\s+keine(?:\s+(?:meiner|der))?\s+{_DE}{_END}",
    rf"\b(?:verwende|verwenden|benutze|benutzen|nutze|nutzen|durchsuche|durchsuchen)(?:\s+sie)?(?:\s+(?:bitte|dafür|dabei|hier))*\s+(?:die|meine|diese)\s+{_DE}\s+(?:\w+\s+)?nicht\b",
    rf"\bohne\s+(?:die|meine|irgendwelche)?\s*{_DE}\s+zu\s+(?:verwenden|benutzen|nutzen|durchsuchen|lesen)\b",
    rf"\bantworte(?:n sie)?(?:\s+(?:bitte|mir))*\s+ohne\s+(?:die\s+|meine\s+)?{_DE}{_END}",
    # French
    rf"\bn['’]utilise[rz]?\s+(?:pas|aucun)\s*(?:les|mes|des|de|d['’])?\s*{_FR}{_END}",
    rf"\bne\s+(?:consulte[rz]?|cherche[rz]?|lis|lisez|cite[rz]?)\s+(?:pas|aucun)\s*(?:dans\s+)?(?:les|mes|des|de)?\s*{_FR}{_END}",
    rf"\bsans\s+(?:utiliser|consulter|lire)\s+(?:les|mes|de|des|aucun)?\s*{_FR}{_END}",
    # Spanish
    rf"\bno\s+(?:uses?|usar|utilices?|utilizar|utilice|consultes?|consulte|consultar|leas?|busques?|busque)\s+(?:en\s+)?(?:los|las|mis|la|ning[uú]n|ninguno de (?:los|mis))?\s*{_ES}{_END}",
    rf"\bsin\s+(?:usar|utilizar|consultar|leer)\s+(?:los|las|mis|la|ning[uú]n)?\s*{_ES}{_END}",
    # Italian
    rf"\bnon\s+(?:usare|usi|usa|utilizzare|utilizzi|utilizza|consultare|consulti|leggere|legga)\s+(?:i|le|la|alcun|nessun|(?:i )?miei|(?:le )?mie)?\s*{_IT}{_END}",
    rf"\bsenza\s+(?:usare|utilizzare|consultare|leggere)\s+(?:i|le|la|alcun|(?:i )?miei|(?:le )?mie)?\s*{_IT}{_END}",
    # Turkish: "belgeleri kullanma(yın)", "belgelerimi kullanmadan"
    r"(?:^|[.!?,;:]\s*|\b(?:hiçbir|hiç|lütfen|cevap verirken|yanıtlarken)\s+)(?:belge|doküman|dosya|mektup)\w*\s+kullanma(?:yın|yınız|dan)?\b",
    # Persian
    r"از\s+(?:هیچ\s+)?(?:اسناد|سند|سندها|مدارک|مدرک|فایل[\u200c\s]?ها|پرونده[\u200c\s]?ها|نامه[\u200c\s]?ها)(?:ی)?(?:\s+(?:من|خودم|ی))?\s+استفاده\s+(?:نکن|نکنید|نشود)",
    r"بدون\s+استفاده\s+از\s+(?:هیچ\s+)?(?:اسناد|سند|سندها|مدارک|فایل[\u200c\s]?ها|پرونده[\u200c\s]?ها|نامه[\u200c\s]?ها)(?:ی)?(?:\s+(?:من|خودم))?(?=\s*(?:$|[.،؛!؟,:]|پاسخ|جواب|بگو|بنویس))",
    # Arabic
    r"لا\s+تستخدم(?:وا|ي)?\s+(?:أي\s+)?(?:المستندات|مستنداتي|مستندات|الوثائق|وثائقي|الملفات|ملفاتي|ملفات|الرسائل)(?=\s*(?:$|[.،؛!؟,:]|هنا|في الإجابة|للإجابة))",
    r"(?:دون|بدون)\s+استخدام\s+(?:أي\s+)?(?:المستندات|مستنداتي|مستندات|الوثائق|وثائقي|الملفات|ملفاتي|ملفات)(?=\s*(?:$|[.،؛!؟,:]))",
    # Chinese
    r"(?:不要|请勿|别|不用|无需|请不要)(?:使用|用|参考|查阅|搜索|引用)(?:任何|我的|这些|所有)?(?:文档|文件|资料|信件|知识库)(?=\s*(?:$|[。，,.！!？?；;：:]|来|回答))",
    # Japanese
    r"(?:文書|ドキュメント|書類|ファイル|資料|手紙)(?:は|を|には)?(?:一切|いっさい)?(?:使わないで|使わずに|使用しないで|使用せずに|参照しないで|参照せずに|見ないで|検索しないで)",
)]


def asked_without_documents(message: str) -> bool:
    """The question says that no document is to be used."""
    text = re.sub(r"\s+", " ", message or "").strip()
    if not text or _FILE.search(text):
        return False
    return any(rule.search(text) for rule in _RULES)
