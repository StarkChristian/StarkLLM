"""An answer that says a workflow was created (changed, switched on, deleted) in n8n, though no n8n tool did it.

Topol, 16 Dec 2026 (qwen3:14b, German, several turns): the user said yes to a plan; the model answered "Der Workflow
wurde erfolgreich erstellt" with details and offered to switch it on, with no n8n call at all. The page shows a note
under such an answer (frontend/src/utils/n8nClaim.js, the same words); here the model is told on the next turn that
nothing was created, so it does not build on it ("switch it on") but calls the tool or says so.

Only when the n8n tools are on in the chat and the answer speaks of a workflow; a claim is backed by a result of
StarkLLM's n8n tools that read the change back from n8n in that turn or the one before. Arabic and Persian words are
written as escapes (scripts/check-languages.py)."""
import re
from typing import Iterable, Optional, Tuple

WORKFLOW = re.compile(r"workflows?|work flow|\bn8n\b|flujo de trabajo|flux de travail|flusso di lavoro|[iİ]ş akış|工作流|ワークフロー"
                      r"|\u0633\u064a\u0631 \u0627\u0644\u0639\u0645\u0644|\u0645\u0633\u0627\u0631 \u0627\u0644\u0639\u0645\u0644|\u06af\u0631\u062f\u0634[\s\u200c]*\u06a9\u0627\u0631|\u0648\u0631\u06a9[\s\u200c]*\u0641\u0644\u0648", re.I)
# A claim is an action statement of this turn ("I created", "ich habe ... erstellt", "wurde erstellt"), not a state in a
# listing (real n8n, 16 Dec 2026: "StarkLLM 1: ... - Deaktiviert, zuletzt geaendert: 2026-12-08T20:44Z" was flagged). The
# participles of en/de/es/fr/it count only with a word of the action in the same sentence (mark); the finite forms of the
# other languages are actions already. Status words, "last modified/zuletzt geändert" and a date right after never count.
EN_MARK = re.compile(r"\b(?:[Hh]as|[Hh]ave|[Hh]ad|[Ww]as|[Ww]ere|[Bb]een|[Ii]s now|[Aa]re now|[Jj]ust|[Ss]uccessfully|[Ww]e|[Ww]e've)\b"
                     r"|\bI\b|\bI'(?:ve|m)\b")  # I: case matters (the Italian article i)
DE_MARK = re.compile(r"\b(?:habe|hast|hat|haben|hatte|hatten|wurde|wurden|worden|ist (?:jetzt|nun)|sind (?:jetzt|nun)|erfolgreich"
                     r"|soeben|gerade|ich)\b", re.I)
ES_MARK = re.compile(r"(?<!\w)(?:he|ha|han|hemos|has|fue|fueron|sido|correctamente|exitosamente|con éxito)(?!\w)", re.I)
FR_MARK = re.compile(r"(?<!\w)(?:ai|a|as|avons|avez|ont|été|avec succès|bien)(?!\w)", re.I)
IT_MARK = re.compile(r"(?<!\w)(?:ho|ha|hai|abbiamo|hanno|è stat[oaie]|sono stat[oaie]|stat[oaie]|con successo|correttamente)(?!\w)", re.I)
AFTER_MARK = re.compile(r"\s*(?:successfully|erfolgreich|worden|con éxito|correctamente|avec succès|con successo)(?!\w)", re.I)
DONE = [
    (re.compile(r"\b(created|activated|switched on|turned on|deleted)\b", re.I), EN_MARK),
    (re.compile(r"\b(?:has|have|was|were|is now|I've|I have|I)\s+(?:been\s+)?(?:successfully\s+)?"
                r"(?:built|set up|enabled|updated|changed|modified|removed|saved)\b", re.I), None),
    (re.compile(r"\b(erstellt|angelegt|eingerichtet|aktiviert|eingeschaltet|geändert|geaendert|aktualisiert|gelöscht|geloescht"
                r"|gespeichert|gebaut)\b", re.I), DE_MARK),
    (re.compile(r"\b(creé|creó|activé|activó)(?!\w)", re.I), None),
    (re.compile(r"\b(cread[oa]s?|activad[oa]s?|configurad[oa]s?|modificad[oa]s?|actualizad[oa]s?|eliminad[oa]s?|borrad[oa]s?)\b", re.I),
     ES_MARK),
    (re.compile(r"(?<!\w)(créée?s?|activée?s?|configurée?s?|modifiée?s?|mise? à jour|supprimée?s?)(?!\w)", re.I), FR_MARK),
    (re.compile(r"\b(creat[oaie]|attivat[oaie]|configurat[oaie]|modificat[oaie]|aggiornat[oaie]|eliminat[oaie]|cancellat[oaie])\b", re.I),
     IT_MARK),
    (re.compile(r"(oluşturuldu|oluşturdum|oluşturulmuştur|etkinleştirildi|etkinleştirdim|aktifleştirildi|aktif hale getirildi"
                r"|güncellendi|değiştirildi|silindi|sildim)", re.I), None),
    # 已启用 / 已激活 alone is a state ("enabled"): only with 成功, 我, or 了
    (re.compile(r"(已经?(成功)?(创建|建立|更新|修改|删除)|已经?成功(激活|启用)|我已经?(激活|启用)|已经?(激活|启用)了"
                r"|成功(创建|建立|激活|启用|更新|修改|删除)|(创建|激活|启用|更新|删除)(成功|完成|好了))"), None),
    (re.compile(r"(作成しました|作成されました|作成が完了|有効化しました|有効にしました|アクティブにしました|更新しました|変更しました|削除しました)"), None),
    (re.compile(r"((?:^|[\s.,\u060c:])\u062a\u0645\s+(?:\S+\s+)?(?:\u0625\u0646\u0634\u0627\u0621|\u0627\u0646\u0634\u0627\u0621|\u062a\u0641\u0639\u064a\u0644|\u062a\u062d\u062f\u064a\u062b|\u062a\u0639\u062f\u064a\u0644|\u062d\u0630\u0641)|\u0623\u0646\u0634\u0623\u062a|\u0642\u0645\u062a\s+\u0628\u0640?(?:\u0625\u0646\u0634\u0627\u0621|\u062a\u0641\u0639\u064a\u0644|\u062d\u0630\u0641|\u062a\u062d\u062f\u064a\u062b))"), None),
    (re.compile(r"(\u0633\u0627\u062e\u062a\u0647\s+\u0634\u062f|\u0627\u06cc\u062c\u0627\u062f\s+\u0634\u062f|\u0627\u06cc\u062c\u0627\u062f\s+\u06a9\u0631\u062f\u0645|\u0633\u0627\u062e\u062a\u0645|\u0641\u0639\u0627\u0644\s+\u0634\u062f|\u0641\u0639\u0627\u0644\s+\u06a9\u0631\u062f\u0645|\u0628\u0647[\s\u200c]*\u0631\u0648\u0632(?:\u0631\u0633\u0627\u0646\u06cc)?\s+\u0634\u062f"
                r"|\u062a\u063a\u06cc\u06cc\u0631\s+(?:\u062f\u0627\u062f\u0647\s+)?\u0634\u062f|\u062d\u0630\u0641\s+\u0634\u062f|\u062d\u0630\u0641\s+\u06a9\u0631\u062f\u0645)"), None),
]
# a listing: "last modified", "zuletzt geändert" ... right before the word; a date or time right after it
LAST_BEFORE = re.compile(r"(?:last|lastly|zuletzt|letzte[nmrs]?|derni[eè]re?s?|[uú]ltim[oa]s?|最后|最近|最終|\u0622\u062e\u0631\u06cc\u0646|\u0622\u062e\u0631)[\s:]*$", re.I)
DATE_AFTER = re.compile(r"\s*(?::|am|on|at|le|el|il|en|in|vom|du|del)?\s*\d", re.I)
# "now" claims: "wird jetzt erstellt", "ist ab sofort aktiv", "I'm creating it now", "it is now active" (Topol, real n8n, 16 Dec
# 2026: "... ist ab sofort aktiv" with no tool call and no note). Words of a plan (wird, will) do not stop these; a
# negation (nicht, not, 不, the Persian "is not") in the same sentence does.
PROGRESS = [
    re.compile(r"\b(?:I'm|I am|we're|we are)\s+(?:now\s+|right now\s+)?(?:creating|building|setting up|activating|switching on|turning on|updating|deleting)\b", re.I),
    re.compile(r"\b(?:is|it's|are)\s+(?:now|from now on)\s+(?:active|live|running|activated|enabled|switched on|turned on)\b|\b(?:is|are)\s+being\s+(?:created|built|set up|activated)\b|\bactive (?:from now on|starting now|right away|immediately)\b", re.I),
    re.compile(r"\b(?:wird|werden)\s+(?:jetzt|nun|gerade|sofort)\s+(?:\S+\s+){0,3}?(?:erstellt|angelegt|eingerichtet|aktiviert|gebaut|eingeschaltet)\b|\b(?:ist|sind)\s+(?:ab\s+sofort|ab\s+jetzt|jetzt|nun|sofort)\s+(?:\S+\s+)?(?:aktiv|aktiviert|eingeschaltet|live|in Betrieb)\b|\bab sofort aktiv\b", re.I),
    re.compile(r"\bich\s+(?:erstelle|baue|lege|richte|aktiviere|schalte)\b(?=[^.!?\n]{0,60}\b(?:jetzt|nun|gerade|sofort)\b)", re.I),
    re.compile(r"\b(?:estoy|estamos)\s+(?:ahora\s+)?(?:creando|configurando|activando)\b|\bse está[n]? (?:creando|configurando|activando)\b|\b(?:ya )?está[n]? activ[oa]s? (?:desde ahora|a partir de ahora)", re.I),
    re.compile(r"\bje suis en train de (?:créer|configurer|activer)\b|\best (?:maintenant|désormais|dès maintenant) acti(?:f|ve|vé|vée)(?![\w])|\bje (?:crée|configure|active)\b(?=[^.!?\n]{0,60}\bmaintenant\b)", re.I),
    re.compile(r"\bsto (?:creando|configurando|attivando)\b|\bè (?:ora|adesso|da ora) attiv[oa]\b|\bcreo\b(?=[^.!?\n]{0,60}\b(?:ora|adesso|subito)\b)", re.I),
    re.compile(r"(?:oluşturuyorum|kuruyorum|etkinleştiriyorum|oluşturuluyor|etkinleştiriliyor|(?:şimdi|artık) (?:aktif|etkin)\b)", re.I),
    re.compile(r"(?:正在(?:创建|建立|激活|启用|设置)|现在已?(?:激活|启用|生效)|立即生效|即刻生效|我(?:现在|马上|立即)(?:创建|激活|启用))"),
    re.compile(r"(?:作成しています|作成中です|有効化しています|今から有効|今有効|これから作成します|すぐに作成します)"),
    re.compile(r"(?:(?:\u0623\u0642\u0648\u0645|\u0646\u0642\u0648\u0645)\s+(?:\u0627\u0644\u0622\u0646\s+)?\u0628(?:\u0625\u0646\u0634\u0627\u0621|\u062a\u0641\u0639\u064a\u0644)|\u062c\u0627\u0631\u064d?\s+(?:\u0625\u0646\u0634\u0627\u0621|\u062a\u0641\u0639\u064a\u0644)|(?:\u0646\u0634\u0637|\u0645\u0641\u0639\u0644)\s+\u0627\u0644\u0622\u0646|\u0627\u0644\u0622\u0646\s+(?:\u0646\u0634\u0637|\u0645\u0641\u0639\u0644))"),
    re.compile(r"(?:\u062f\u0631 \u062d\u0627\u0644 (?:\u0633\u0627\u062e\u062a\u0646|\u0627\u06cc\u062c\u0627\u062f|\u0641\u0639\u0627\u0644[\s\u200c]*\u0633\u0627\u0632\u06cc)|\u062f\u0627\u0631\u0645 \u0645\u06cc[\s\u200c]*\u0633\u0627\u0632\u0645|(?:\u0627\u0632 \u0627\u06cc\u0646 \u0644\u062d\u0638\u0647|\u0627\u0644\u0627\u0646|\u0627\u06a9\u0646\u0648\u0646) \u0641\u0639\u0627\u0644(?![\s\u200c]*\u0646\u06cc\u0633\u062a))"),
]
NEGATION = re.compile(r"\b(?:not|n't|never|no|nicht|kein\w*|nie|nunca|pas|non|değil|henüz)\b|n't|未|没|不|\u0644\u0645|\u0644\u0627|\u0644\u0646|\u0646\u06cc\u0633\u062a|\u0646\u0645\u06cc|\u0646\u0647\s", re.I)
NOT_DONE = re.compile(r"\b(not|n't|never|no|nothing|will|would|should|could|can|cannot|may|might|to be|nicht|kein\w*|nie|noch nicht"
                      r"|wird|werden|würde|kann|könnte|soll|sollte|nunca|ningún|será|puedo|podría|pas|ne|jamais|aucun|sera|peux"
                      r"|pourrait|non|mai|nessun|sarà|posso|potrei|değil|henüz)\b|n'|未|没有|不|无法|ません|\u0644\u0645|\u0644\u0627|\u0644\u0646|\u0646\u0645\u06cc|\u0646\u0647\s", re.I)
BACKED = re.compile(r"^(Created|Changed|Switched on|Switched off|Deleted|Restored as a new workflow) and read back from n8n"
                    r"|^Restored and read back|^Already restored", re.M)
TOOL_CALL = re.compile(r"```tool_call|<tool_call>")
_END = re.compile(r"[.!?\n。\u061f！？]")

NOTE = ("Your previous answer said a workflow was created or changed in n8n, but no n8n tool ran and confirmed it: nothing "
        "was created or changed. Do not build on it (no switching on, no details of it). Tell the user plainly that it "
        "was not done yet, then either call the n8n tool now or ask what is missing.")


def _before(text: str, i: int, n: int = 40) -> str:
    start = max(max(text.rfind(c, 0, i) for c in ".!?\n。\u061f"), i - n)
    return text[start + 1:i]


def claims_workflow_change(text: str) -> bool:
    s = str(text or "")
    if not s.strip() or TOOL_CALL.search(s) or not WORKFLOW.search(s):
        return False
    for rx, mark in DONE:
        for m in rx.finditer(s):
            at = m.start() + (len(m.group(0)) - len(m.group(0).lstrip()))
            if NOT_DONE.search(_before(s, at)):
                continue
            end = _END.search(s, m.end())
            if end and end.group(0) in "?？\u061f":
                continue
            if LAST_BEFORE.search(_before(s, at)) or DATE_AFTER.match(s, m.end()):
                continue  # a listing: "zuletzt geändert: 2026-12-08"
            if mark and not mark.search(_before(s, at, 120)) and not AFTER_MARK.match(s, m.end()):
                continue  # a state, not an action
            return True
    for rx in PROGRESS:
        for m in rx.finditer(s):
            if NEGATION.search(_before(s, m.start())) or NEGATION.search(m.group(0)):
                continue
            end = _END.search(s, m.end())
            if end and end.group(0) in "?？\u061f":
                continue  # "Soll ich ihn jetzt erstellen?"
            return True
    return False


def _result_body(text: str) -> str:
    nl = text.find("\n")
    return "" if nl < 0 else text[nl:].strip()


def unbacked(messages: Iterable[Tuple[str, str]]) -> bool:
    """messages: the history as (role, text), oldest first. True when its last answer claims a change in n8n that no
    verified n8n result of that turn or the one before backs."""
    msgs = list(messages)
    k = len(msgs) - 1
    while k >= 0 and msgs[k][0] != "assistant":
        k -= 1
    if k < 0 or not claims_workflow_change(msgs[k][1]):
        return False
    turns = 0
    for j in range(k - 1, -1, -1):
        role, text = msgs[j]
        text = str(text or "")
        # a tool result: the user message right after an answer with a tool call (as the page reads it, toolResult.js)
        if role == "user" and j > 0 and msgs[j - 1][0] == "assistant" and TOOL_CALL.search(msgs[j - 1][1] or ""):
            if BACKED.search(_result_body(text)):
                return False
            continue
        if role == "user":
            turns += 1
            if turns >= 2:
                break
    return True


# ── steps an answer tells of that the workflow it created does not have (Topol, real n8n, 16 Dec 2026, S07: two nodes
# were built, the answer told of a field extracted and a file appended). The same words as frontend/src/utils/n8nClaim.js.
STEPS_LINE = re.compile(r"^Steps in n8n \(read back\): (.*)$", re.M)
STEP_PARTS = [
    ("file", re.compile(r"\b(?:files?|csv|txt|datei\w*|archivos?|ficheros?|fichiers?|dosya\w*)\b|文件|ファイル|\u0641\u0627\u06cc\u0644|\u0645\u0644\u0641", re.I),
     re.compile(r"file", re.I)),
    ("mail", re.compile(r"\b(?:e-?mails?|mail(?:s|ed)?|correos?|courriels?|posta elettronica|e-?posta\w*)\b|邮件|メール|\u0627\u06cc\u0645\u06cc\u0644|\u0628\u0631\u064a\u062f", re.I),
     re.compile(r"mail|outlook", re.I)),
    ("filter", re.compile(r"\b(?:filter\w*|filtr\w*|only if|nur wenn|solo si|seulement si|solo se)\b|过滤|筛选|フィルター|\u0641\u06cc\u0644\u062a\u0631|\u062a\u0635\u0641\u064a\u0629"
                          r"|\b(?:condition\w*|only (?:if|when)|check(?:s|ed)? (?:whether|if)|bedingung\w*|nur (?:wenn|falls)|solo (?:si|cuando)|condici\w*|seulement si|condizion\w*|koşul\w*)\b|条件|仅当|\u0634\u0631\u0637|\u0641\u0642\u0637 \u0627\u06af\u0631|\u0641\u0642\u0637 \u0625\u0630\u0627", re.I),
     re.compile(r"^(?:if|filter|switch)$", re.I)),
    ("telegram", re.compile(r"telegram|テレグラム|电报|\u062a\u0644\u06af\u0631\u0627\u0645|\u062a\u064a\u0644\u064a\u062c\u0631\u0627\u0645", re.I),
     re.compile(r"telegram", re.I)),
]
OFFER = re.compile(r"\b(?:if you (?:want|like|wish|prefer)|if needed|wenn (?:du|Sie) (?:willst|möchtest|möchten|wollen)|falls (?:du|Sie) (?:willst|möchtest|möchten|wollen)|bei Bedarf|si (?:quieres|lo deseas|lo desea|vous (?:voulez|le souhaitez))|se (?:vuoi|desideri|lo desideri)|isterseniz|istersen|später|later|optional\w*)\b|如果你|如果您|もしよければ|必要なら|\u0627\u06af\u0631 \u0628\u062e\u0648\u0627\u0647\u06cc\u062f|\u0627\u06af\u0631 \u0645\u0627\u06cc\u0644|\u0625\u0630\u0627 \u0623\u0631\u062f\u062a|\u0625\u0630\u0627 \u0631\u063a\u0628\u062a", re.I)
# a condition told with a comparison (S08: "only if there are more than 5 entries", no IF node)
COMPARE = re.compile(r"[<>]=?\s*\d|≥|≤|\b(?:more than|greater than|less than|fewer than|at least|at most|above|below|mehr als|weniger als|mindestens|höchstens|über|unter|más de|menos de|plus de|moins de|più di|meno di|fazla|az)\b|超过|大于|少于|以上|以下|より多い|未満|\u0628\u06cc\u0634\u062a\u0631 \u0627\u0632|\u06a9\u0645\u062a\u0631 \u0627\u0632|\u0623\u0643\u062b\u0631 \u0645\u0646|\u0623\u0642\u0644 \u0645\u0646", re.I)
IF_WORD = re.compile(r"\b(?:if|when|only|whenever|unless|wenn|falls|nur|sobald|si|cuando|solo|sólo|seulement|quand|se|quando|eğer|sadece|ise)\b|只有|仅当|如果|当|場合|だけ|\u0627\u06af\u0631|\u0641\u0642\u0637|\u0648\u0642\u062a\u06cc|\u0625\u0630\u0627|\u0639\u0646\u062f\u0645\u0627", re.I)
STEP_LABELS = {"file": "writing a file", "mail": "sending a mail", "filter": "a filter", "telegram": "Telegram"}
STEPS_NOTE = ("Your previous answer told of steps the workflow you created does not have: {steps}. n8n read back only these "
              "steps: {built}. Tell the user plainly what the workflow really does and what is missing; add the missing "
              "steps with update_workflow only if the user wants them.")


def steps_not_built(answer: str, steps_line: str) -> list:
    """The steps (STEP_PARTS keys) the answer tells of that the read-back steps have no node for; [] when nothing is known."""
    types = re.findall(r"\[([^\]]+)\]", str(steps_line or ""))
    if not types:
        return []
    told = set()
    for sentence in re.split(r"(?<=[.!?。！？\u061f\n])", str(answer or "")):
        if TOOL_CALL.search(sentence) or re.search(r"[?？\u061f]\s*$", sentence) or NOT_DONE.search(sentence) or OFFER.search(sentence):
            continue
        for key, words, _ in STEP_PARTS:
            if words.search(sentence):
                told.add(key)
        if COMPARE.search(sentence) and IF_WORD.search(sentence):
            told.add("filter")
    return [key for key, _, kind in STEP_PARTS if key in told and not any(kind.search(t) for t in types)]


def unbuilt_steps(messages: Iterable[Tuple[str, str]]):
    """(steps, built) for the last answer: what it tells of that the verified create of its turn did not build."""
    msgs = list(messages)
    k = len(msgs) - 1
    while k >= 0 and msgs[k][0] != "assistant":
        k -= 1
    if k < 0:
        return [], ""
    for j in range(k - 1, -1, -1):
        role, text = msgs[j]
        text = str(text or "")
        if role == "user" and j > 0 and msgs[j - 1][0] == "assistant" and TOOL_CALL.search(msgs[j - 1][1] or ""):
            body = _result_body(text)
            line = STEPS_LINE.search(body)
            if line and BACKED.search(body):
                return steps_not_built(msgs[k][1], line.group(1)), line.group(1)
            continue
        if role == "user":
            break  # this turn only
    return [], ""


def correction(messages: Iterable[Tuple[str, str]], tools) -> Optional[str]:
    """The note for the model, or None: only when the n8n tools are on (tools: the request's extra_tools)."""
    if not any(isinstance(t, dict) and str(t.get("name", "")).startswith("ext__n8n__") for t in (tools or [])):
        return None
    messages = list(messages)
    if unbacked(messages):
        return NOTE
    steps, built = unbuilt_steps(messages)
    return STEPS_NOTE.format(steps=", ".join(STEP_LABELS[x] for x in steps), built=built.strip()) if steps else None


def system_notes(history, texts, tools) -> list:
    """The system messages for the next turn (api/chat.py): the note, or none. history: the stored messages (.role);
    texts: their texts as the prompt has them. A failure here never stops the answer."""
    try:
        note = correction([(getattr(m, "role", ""), t) for m, t in zip(history, texts)], tools)
    except Exception:  # noqa: BLE001 - a check of the answer before, never a reason to fail this one
        return []
    return [{"role": "system", "content": note}] if note else []
