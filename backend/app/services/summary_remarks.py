"""What a model writes into a chat's summary about the user's words, although the user's words say something else
(summary_check.py calls mend()). MSI, 20 December 2026, qwen3.8:27b, Persian long chats:

- "the speech ends with the tent story (details not yet given)": the user had told the story 16 turns before. The remark
  goes, and the user's own words come to the facts. It stays when no message of the user tells of that thing;
- "Decision: speak before the meal", where the user had only asked "before or after the meal?" and never answered the
  advice. It is an open question, with the advice marked as not settled;
- "phone number: 11832" for what the user called a customer number: the label is the user's own again.

Only the user's messages count here, never an answer. Where the program is not sure, the line stays as it is."""
import re

from app.services import chat_values as cv
from app.services import summary_sections as sec

DECISIONS, OPEN, DOCUMENTS = "DECISIONS AND AGREEMENTS", "OPEN QUESTIONS", "DOCUMENTS AND FILES"
PIECE_CHARS = 420
MORE_WORDS = 4             # what tells of a thing has so many words the line does not have
LABEL_WORDS, LABEL_GAP = 4, 25
ACCEPTS_WORDS = 3          # "thanks, that helps": an answer to an advice with fewer words is taken for a yes

_NOT_GIVEN = re.compile(
    r"\b(?:not|never)(?: yet)?(?: been)? (?:given|provided|specified|shared|told|described|mentioned|stated|supplied)\b|\byet to be (?:given|provided|specified|told)\b"
    r"|\bnicht (?:genannt|angegeben|mitgeteilt|beschrieben|erzählt|geliefert|bekannt)\b|\bfehl(?:t|en) noch\b"
    r"|\b(?:pas|jamais)(?: encore)?(?: été)? (?:donné|fourni|précisé|indiqué|communiqué|mentionné|raconté)\w*"
    r"|\bno (?:se )?(?:ha\w* )?(?:sido )?(?:dad[oa]|proporcionad|facilitad|indicad|especificad|mencionad|contad)\w*"
    r"|\bnon (?:ancora |è |sono |ha\w* )*(?:stat\w )?(?:ancora )?(?:fornit|dat[oaie]\b|indicat|specificat|menzionat|raccontat)\w*"
    r"|\b(?:verilmedi|belirtilmedi|paylaşılmadı|anlatılmadı|bahsedilmedi|verilmemiş|belirtilmemiş|anlatılmamış)\w*"
    r"|(?:尚未|还没有?|未)(?:被)?(?:提供|给出|说明|告知|提及|透露)|(?:提供|記載|説明|共有|言及)されて(?:いない|いません)|未(?:提供|記載|説明)"
    r"|\u0644\u0645 (?:\u064a\u062a\u0645 |\u062a\u062a\u0645 )?(?:\u0630\u0643\u0631|\u062a\u0642\u062f\u064a\u0645|\u062a\u0648\u0636\u064a\u062d|\u062a\u062d\u062f\u064a\u062f|\u062a\u0630\u0643\u0631|\u062a\u0642\u062f\u0645|\u062a\u0648\u0636\u062d|\u062a\u062d\u062f\u062f|\u064a\u0630\u0643\u0631|\u064a\u0642\u062f\u0645|\u064a\u0648\u0636\u062d|\u064a\u062d\u062f\u062f)|\u063a\u064a\u0631 (?:\u0645\u0630\u0643\u0648\u0631|\u0645\u062d\u062f\u062f)"
    r"|(?:\u0627\u0631\u0627\u0626\u0647|\u0630\u06a9\u0631|\u06af\u0641\u062a\u0647|\u062f\u0627\u062f\u0647|\u0628\u06cc\u0627\u0646|\u0627\u0639\u0644\u0627\u0645|\u062a\u0639\u0631\u06cc\u0641|\u0645\u0634\u062e\u0635) \u0646(?:\u0634\u062f\u0647|\u06a9\u0631\u062f\u0647|\u062f\u0627\u062f\u0647|\u06a9\u0631\u062f\u06cc\u062f|\u0634\u062f)", re.IGNORECASE)
_BRACKETS = re.compile(r"\s*[(（]([^()（）]{3,160})[)）]")
_NAMED = re.compile(r"[«“„\"「『]([^«»“”„\"「」『』]{2,60})[»”“\"」』]")
# what such a remark speaks of without naming it
_GENERIC = ("details detail story text content information sentence exact wording yet still user has have been was were only "
            "einzelheiten inhalt geschichte angaben genaue genauer wortlaut noch bisher nutzer wurde wurden "
            "détails contenu texte informations précis histoire encore utilisateur ont été "
            "detalles contenido información texto historia exacto aún todavía usuario "
            "dettagli contenuto testo informazioni storia ancora utente "
            "ayrıntılar ayrıntıları detaylar içerik metin bilgi hikaye hikayesi henüz kullanıcı "
            "详细 细节 内容 具体 信息 用户 还没 尚未 故事 详情 詳細 情報 まだ ユーザー 詳細はまだ 内容はまだ 具体的な の話 "
            "\u062a\u0641\u0627\u0635\u064a\u0644 \u0627\u0644\u062a\u0641\u0627\u0635\u064a\u0644 \u0645\u062d\u062a\u0648\u0649 \u0646\u0635 \u0645\u0639\u0644\u0648\u0645\u0627\u062a \u0642\u0635\u0629 \u0627\u0644\u0642\u0635\u0629 \u0627\u0644\u0645\u0633\u062a\u062e\u062f\u0645 \u0628\u0639\u062f "
            "\u062c\u0632\u0626\u06cc\u0627\u062a \u0645\u062d\u062a\u0648\u0627 \u0645\u062a\u0646 \u0627\u0637\u0644\u0627\u0639\u0627\u062a \u0645\u0627\u062c\u0631\u0627 \u0645\u0627\u062c\u0631\u0627\u06cc \u062f\u0627\u0633\u062a\u0627\u0646 \u062e\u0627\u0637\u0631\u0647 \u0647\u0646\u0648\u0632 \u06a9\u0627\u0631\u0628\u0631 \u062a\u0648\u0633\u0637 \u0627\u0633\u062a")
# a question that asks for advice: "before or after?", "what should I ...?", "which is best?"
_ADVICE = re.compile(
    r"\b(?:or|should|best|better|oder|soll\w*|am besten|besser|ou|dois|devrais|vaut|mieux|meilleur\w*|o|debo|debería|mejor|oppure|dovrei|devo|meglio|migliore|veya|yoksa|daha iyi)\b"
    r"|还是|应该|最好|それとも|べき|方がいい|ほうがいい|(?<!\w)(?:\u0623\u0645|\u0623\u0648|\u0647\u0644 \u064a\u062c\u0628|\u0627\u0644\u0623\u0641\u0636\u0644|\u06cc\u0627|\u0628\u0647\u062a\u0631|\u0628\u0627\u06cc\u062f)(?!\w)", re.IGNORECASE)
_YES = re.compile(
    r"(?:(?:ok(?:ay|ey)?|yes|good|great|fine|perfect|agreed|right|alright|thanks?|gut|ja|prima|super|passt|einverstanden|perfekt|danke|oui|bien|parfait|d'accord|merci|s[íì]|vale|perfecto"
    r"|de acuerdo|gracias|bene|va bene|perfetto|d'accordo|grazie|tamam|evet|iyi|harika|teşekkür\w*|\u0646\u0639\u0645|\u062d\u0633\u0646\u0627|\u062c\u064a\u062f|\u0645\u0645\u062a\u0627\u0632|\u062a\u0645\u0627\u0645|\u0634\u0643\u0631\u0627|\u0628\u0644\u0647|\u0628\u0627\u0634\u0647|\u062e\u0648\u0628|\u0639\u0627\u0644\u06cc|\u0645\u0645\u0646\u0648\u0646|\u0622\u0631\u0647|\u0645\u0631\u0633\u06cc)\b|好|行|可以|是的|谢谢|はい|いいですね|了解|わかりました|ありがとう)", re.IGNORECASE)
_AGREES = re.compile(   # "sounds good, let's go with that"
    r"\b(?:sounds good|makes sense|let's (?:do|go|take)|i(?:'ll| will) (?:do|take|go|follow)|(?:dann |so )?machen wir|so machen"
    r"|mache ich|klingt gut|on fait (?:\u00e7a|comme \u00e7a)|\u00e7a me va|je vais (?:faire|suivre)|hag\u00e1moslo|suena bien"
    r"|lo har\u00e9|facciamo cos\u00ec|mi sembra|far\u00f2 cos\u00ec|\u00f6yle yap\w*|kula\u011fa ho\u015f|mant\u0131kl\u0131)\b"
    r"|\u5c31\u8fd9\u4e48|\u5c31\u8fd9\u6837|\u542c\u8d77\u6765\u4e0d\u9519|\u6709\u9053\u7406|\u305d\u3046\u3057\u307e\u3059"
    r"|\u305d\u308c\u3067\u3044\u304d\u307e\u3059|\u0647\u0645\u06cc\u0646 \u06a9\u0627\u0631|\u0647\u0645\u06cc\u0646 \u0631\u0627"
    r"|\u0645\u0646\u0637\u0642\u06cc|\u0633\u0623\u0641\u0639\u0644|\u0644\u0646\u0641\u0639\u0644"
    r"|\u064a\u0628\u062f\u0648 \u062c\u064a\u062f", re.IGNORECASE)
_PHONE = re.compile(
    r"\b(?:(?:tele)?phone(?: number| no\.?)?|contact number|mobile(?: number)?|telefon(?: numarası|nummer)?|handynummer|rufnummer|(?:numéro de )?téléphone|(?:número de )?teléfono|móvil"
    r"|(?:numero di )?telefono|cellulare)\b|电话(?:号码)?|手机号码?|電話(?:番号)?|(?:\u0631\u0642\u0645 )?(?:\u0627\u0644)?(?:\u0647\u0627\u062a\u0641|\u062c\u0648\u0627\u0644)|(?:\u0634\u0645\u0627\u0631\u0647(?:\u200c\u06cc|\u06cc)? ?)?(?:\u062a\u0644\u0641\u0646|\u062a\u0645\u0627\u0633|\u0645\u0648\u0628\u0627\u06cc\u0644)", re.IGNORECASE)
_NUMBER = re.compile(r"\b(?:number|no|nr|id|code|num[eé]ro|número|numara\w*|\w*nummer)\b|号|番号|\u0631\u0642\u0645|\u0634\u0645\u0627\u0631\u0647|\u06a9\u062f", re.IGNORECASE)
_CLAUSE = re.compile(r"[,;:.!?()\u060c\u061b\u061f。、，；：（）\n]")


def _words(text: str) -> set:
    from app.services.summary_check import _words as words
    return words(text)


def mend(sections: dict, told: list) -> int:
    """sections put right by what the user wrote in the whole chat (told, the oldest first). The number of changed lines."""
    return _not_given(sections, told) + _only_asked(sections, told) + _labels(sections, told)


# ------------------------------------------------------------------------------------------------ "details not yet given"

def _not_given(sections: dict, told: list) -> int:
    from app.services import pasted_texts
    from app.services.chat_pipeline.answer_text import answer_language_code
    changed = 0
    for section in [s for s in sections if s != sec.WARNINGS]:
        for at, line in enumerate(sections[section]):
            remark = next((m for m in _BRACKETS.finditer(line) if _NOT_GIVEN.search(m[1])), None)
            found = remark and _told_of((line[:remark.start()] + line[remark.end():]).strip(), remark[1], told)
            if not found:
                continue
            piece, text = found
            sections[section][at] = (line[:remark.start()] + line[remark.end():]).strip()
            changed += 1
            words = _words(piece)
            if any(len(words & _words(ln)) >= 0.6 * len(words) for lines in sections.values() for ln in lines):
                continue
            pasted = any(piece.rstrip(" …") in p for p in pasted_texts.lines(text))
            sections.setdefault(DOCUMENTS if pasted else sec.FACTS, []).append(pasted_texts.label(piece, answer_language_code(text)) if pasted else piece)
    return changed


def _told_of(line: str, remark: str, told: list):
    """(the user's words that tell of the thing the line names in quotation marks, their message), or None."""
    from app.services import document_checks
    from app.services.earlier_messages import _pieces
    from app.services.memory_service import addresses_ai
    generic, here, named = _words(_GENERIC), _words(line), _NAMED.search(line)
    wanted = ((_words(named[1]) if named else set()) | (_words(_NOT_GIVEN.sub(" ", remark)) - here)) - generic
    if not named or not wanted:
        return None
    best = None
    for text in told:
        for piece, _title in _pieces(text):
            words = _words(piece)
            if (wanted <= words and len(words - here - generic) >= MORE_WORDS and len(words & here) < 0.5 * len(words) and not addresses_ai(piece)
                    and not document_checks.LINK.search(piece) and not document_checks.ibans(piece, checksum=False)):
                piece = piece if len(piece) <= PIECE_CHARS else piece[:PIECE_CHARS].rsplit(" ", 1)[0] + " …"
                if best is None or len(words & here) > best[0]:
                    best = (len(words & here), piece, text)
    return best and best[1:]


# ------------------------------------------------------------------------------------------------ only asked, not decided

def _only_asked(sections: dict, told: list) -> int:
    from app.services.earlier_messages import _sentences      # also "at 18:30. Before or after the meal?"
    from app.services.summary_check import _QUESTION, _clip
    said = [(i, p, _words(p), bool(_QUESTION.search(p))) for i, text in enumerate(told) if len(text) <= PIECE_CHARS for p in _sentences(text)]
    moved = 0
    for line in list(sections.get(DECISIONS) or []):
        words = _words(line)
        asked = max((s for s in said if s[3] and _ADVICE.search(s[1])), key=lambda s: (len(words & s[2]), s[0]), default=None)
        close = len(words & asked[2]) if asked else 0
        if close < max(2, 0.4 * len(words)):
            continue
        if any(not question and (len(words & w) >= close or i > asked[0] and len(words & w) >= 2) for i, _, w, question in said):
            continue
        following = next((s for s in said if s[0] == asked[0] + 1), None)
        if asked[0] + 1 >= len(told) or following and not following[3] and (_YES.match(following[1]) or _AGREES.search(following[1]) or len(following[2]) < ACCEPTS_WORDS and len(following[1]) < 20):
            continue       # nothing said since, or "Good, let's do that."
        sections[DECISIONS].remove(line)
        sections.setdefault(OPEN, []).append(f"{_clip(asked[1])} → {line} (?)")
        moved += 1
    return moved


# ------------------------------------------------------------------------------------------------ the user's own label

def _labels(sections: dict, told: list) -> int:
    changed = 0
    for section in [s for s in sections if s != sec.WARNINGS]:
        for at, line in enumerate(sections[section]):
            for v in reversed(cv.values(line)):
                before = [m for m in _PHONE.finditer(line, 0, v.start) if v.start - m.end() <= LABEL_GAP and not re.search(r"[\d,;\u060c\u061b]", line[m.end():v.start])]
                label = _label(v, told) if before and sum(c.isdigit() for c in v.text) >= 4 else ""
                if label:
                    sections[section][at] = line = f"{line[:before[-1].start()]}{label} {line[v.start:]}"
                    changed += 1
    return changed


def _digits(text: str) -> str:
    return "".join(str(int(c)) for c in text if c.isdecimal())


def _label(value, told: list) -> str:
    """What the user calls this number when it is the number of something, and never a phone number; "" else."""
    from app.services.summary_check import _pieces
    label, digits = "", _digits(value.text)
    for text in (t for t in told if digits in _digits(t)):       # reading every value of a long chat takes seconds
        for piece in _pieces(text):
            for v in cv.values(piece):
                if not cv.same(v, value):
                    continue
                if _PHONE.search(piece):
                    return ""
                words = " ".join(_CLAUSE.split(piece[:v.start].rstrip(" :#："))[-1].split()[-LABEL_WORDS:])
                label = label or (words if _NUMBER.search(words) else "")
    return label
