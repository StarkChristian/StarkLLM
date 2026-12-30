"""Deadlines across the inbox (docs/document-inbox-design.md, B5): the list, the reminders and the calendar file.

Every deadline comes from the facts of a letter (facts_service: found by fixed rules in the document text, with page and
line). Nothing here reads a model's output or invents a date. The functions are pure: the API (api/dashboard.py) hands
in the inbox and the stored reminders.
"""
import hashlib
import re
from datetime import date, timedelta
from typing import Dict, Iterable, List, Optional

from app.services.dates_service import amount_value

# the only dates that can be due or overdue: payments, deadlines (including the last day to give notice or to opt out),
# objection and appeal deadlines and appointments. The date of an invoice, a treatment, an offence or a council
# resolution is none of these (dates_service leaves out what happened before the letter; §49: TARI "214 giorni di
# ritardo" for the date of a council resolution).
DEADLINE_KINDS = ("deadline", "payment", "appointment", "objection")
SOON_DAYS = 7                      # "soon" in the list: due within a week
MAX_REMINDER_DAYS = 60             # a reminder can be set up to 60 days before
MAX_REMINDERS = 6                  # offsets per deadline
DEFAULT_ALARM_DAYS = 3             # calendar alarm when the user set no reminder for the deadline
ALARM_HOUR = 9                     # an all-day event's alarm rings at 09:00, not at midnight
MAX_PAST_DAYS = 62                 # the calendar looks back at most two months (docs/design/proactive.md, 3.2)

LABELS = {
    "en": {"deadline": "Deadline", "payment": "Payment", "appointment": "Appointment", "date": "Date",
           "objection": "Objection deadline", "change": "Change", "incoming": "Incoming payment",
           "notice": "Last day to give notice", "source": "Source: {file}, page {page}", "line": ", line {line}"},
    "de": {"deadline": "Frist", "payment": "Zahlung", "appointment": "Termin", "date": "Termin",
           "objection": "Einspruchsfrist", "change": "Änderung", "incoming": "Geldeingang",
           "notice": "Letzter Tag für die Kündigung", "source": "Quelle: {file}, Seite {page}", "line": ", Zeile {line}"},
    "es": {"deadline": "Plazo", "payment": "Pago", "appointment": "Cita", "date": "Fecha",
           "objection": "Plazo de recurso", "change": "Cambio", "incoming": "Ingreso previsto",
           "notice": "Último día para dar el aviso", "source": "Fuente: {file}, página {page}", "line": ", línea {line}"},
    "fr": {"deadline": "Échéance", "payment": "Paiement", "appointment": "Rendez-vous", "date": "Date",
           "objection": "Délai de recours", "change": "Changement", "incoming": "Versement attendu",
           "notice": "Dernier jour pour résilier", "source": "Source : {file}, page {page}", "line": ", ligne {line}"},
    "it": {"deadline": "Scadenza", "payment": "Pagamento", "appointment": "Appuntamento", "date": "Data",
           "objection": "Termine per il ricorso", "change": "Modifica", "incoming": "Accredito previsto",
           "notice": "Ultimo giorno per la disdetta", "source": "Fonte: {file}, pagina {page}", "line": ", riga {line}"},
    "pt": {"deadline": "Prazo", "payment": "Pagamento", "appointment": "Compromisso", "date": "Data",
           "objection": "Prazo para recurso", "change": "Alteração", "incoming": "Entrada prevista",
           "notice": "Último dia para cancelar", "source": "Fonte: {file}, página {page}", "line": ", linha {line}"},
    "ru": {"deadline": "Срок", "payment": "Оплата", "appointment": "Встреча", "date": "Дата",
           "objection": "Срок для возражения", "change": "Изменение", "incoming": "Ожидаемое поступление",
           "notice": "Последний день для расторжения", "source": "Источник: {file}, стр. {page}", "line": ", строка {line}"},
    "uk": {"deadline": "Строк", "payment": "Платіж", "appointment": "Зустріч", "date": "Дата",
           "objection": "Строк для заперечення", "change": "Зміна", "incoming": "Очікуване надходження",
           "notice": "Останній день, щоб повідомити про розірвання", "source": "Джерело: {file}, стор. {page}", "line": ", рядок {line}"},
    "hi": {"deadline": "अंतिम तारीख़", "payment": "भुगतान", "appointment": "अपॉइंटमेंट", "date": "तारीख़",
           "objection": "आपत्ति की अंतिम तारीख़", "change": "बदलाव", "incoming": "आने वाली राशि",
           "notice": "अनुबंध समाप्त करने का आख़िरी दिन", "source": "स्रोत: {file}, पेज {page}", "line": ", पंक्ति {line}"},
    "id": {"deadline": "Tenggat", "payment": "Pembayaran", "appointment": "Janji temu", "date": "Tanggal",
           "objection": "Tenggat keberatan", "change": "Perubahan", "incoming": "Uang masuk",
           "notice": "Hari terakhir untuk mengakhiri kontrak", "source": "Sumber: {file}, halaman {page}", "line": ", baris {line}"},
    "tr": {"deadline": "Son tarih", "payment": "Ödeme", "appointment": "Randevu", "date": "Tarih",
           "objection": "İtiraz süresi", "change": "Değişiklik", "incoming": "Gelecek ödeme",
           "notice": "Fesih bildirimi için son gün", "source": "Kaynak: {file}, sayfa {page}", "line": ", satır {line}"},
    "ar": {"deadline": "موعد نهائي", "payment": "دفعة", "appointment": "موعد", "date": "تاريخ",
           "objection": "موعد الاعتراض", "change": "تغيير", "incoming": "مبلغ وارد",
           "notice": "آخر يوم لتقديم إشعار إنهاء العقد", "source": "المصدر: {file}، الصفحة {page}", "line": "، السطر {line}"},
    "fa": {"deadline": "مهلت", "payment": "پرداخت", "appointment": "قرار ملاقات", "date": "تاریخ",
           "objection": "مهلت اعتراض", "change": "تغییر", "incoming": "واریزی به شما",
           "notice": "آخرین روز برای اعلام فسخ", "source": "منبع: {file}، صفحهٔ {page}", "line": "، خط {line}"},
    "zh": {"deadline": "截止日期", "payment": "付款", "appointment": "预约", "date": "日期",
           "objection": "异议期限", "change": "变更", "incoming": "预计入账",
           "notice": "提出解约的最后一天", "source": "来源：{file}，第 {page} 页", "line": "，第 {line} 行"},
    "ja": {"deadline": "期限", "payment": "支払い", "appointment": "予約", "date": "日付",
           "objection": "不服申立ての期限", "change": "変更", "incoming": "入金予定",
           "notice": "解約を申し出る最終日", "source": "出典：{file}、{page} ページ", "line": "、{line} 行目"},
}


# ---------------------------------------------------------------- identity of a deadline

def deadline_key(scope: str, document_id: int, due: str, kind: str, amount: Optional[str] = None) -> str:
    """"ws:12:2026-12-15:deadline": the document and the date and kind in it. The same text always gives the same key,
    so a reminder survives re-indexing. With an amount ("ws:12:2026-12-15:deadline:45.00EUR") when the document has several
    amounts of that kind due that day; the key without one is then the first amount's (build_deadlines)."""
    return f"{scope}:{document_id}:{due}:{kind}" + (f":{amount}" if amount else "")


def plain_kind(kind: str) -> str:
    """The kind of a stored mark or reminder, whose kind column may hold the amount as well ("payment:45.00EUR")."""
    return (kind or "").split(":")[0]


def parse_key(key: str) -> Optional[Dict]:
    """The parts of a key, or None when it is not one (a bad scope, a document that is not a number, no such day). The
    kind includes the amount of a key that has one ("payment:45.00EUR"): marks and reminders are stored under it."""
    parts = (key or "").split(":", 3)
    if len(parts) != 4:
        return None
    scope, doc, due, kind = parts
    try:
        date.fromisoformat(due)
        document_id = int(doc)
    except ValueError:
        return None
    if scope not in ("ws", "kb") or plain_kind(kind) not in DEADLINE_KINDS:
        return None
    if kind != plain_kind(kind) and not re.fullmatch(r"[\w.,]{1,40}", kind.partition(":")[2]):
        return None
    return {"scope": scope, "document_id": document_id, "due": due, "kind": kind}


def clean_offsets(days: Iterable) -> Optional[List[int]]:
    """Reminder offsets (days before the due date), sorted from the earliest reminder to the latest, or None when
    something is not a whole number between 0 and MAX_REMINDER_DAYS or there are too many."""
    out = set()
    for d in days or []:
        if isinstance(d, bool) or not isinstance(d, int) or not 0 <= d <= MAX_REMINDER_DAYS:
            return None
        out.add(d)
    if len(out) > MAX_REMINDERS:
        return None
    return sorted(out, reverse=True)


# ---------------------------------------------------------------- the list

def _state(days: int) -> str:
    if days < 0:
        return "overdue"
    if days == 0:
        return "today"
    return "soon" if days <= SOON_DAYS else "upcoming"


NOT_LETTER_TYPES = ("log", "csv", "tsv", "json", "jsonl", "xml")  # timestamps in these are data, never deadlines


def _norm_ref(value: str) -> str:
    return "".join(ch for ch in (value or "").lower() if ch.isalnum())


def same_deadline(a: Dict, b: Dict) -> bool:
    """Two readings of one deadline: the same kind, due date and amount, from the same sender (case), and no
    reference number that contradicts the other (a copy or a photo may have lost one). Without a sender nothing is
    merged here; identical copies are merged by their document group instead."""
    return (a["kind"] == b["kind"] and a["date"] == b["date"] and amount_value(a.get("amount")) == amount_value(b.get("amount"))
            and bool(a.get("notice")) == bool(b.get("notice"))
            and bool(a.get("case")) and a.get("case") == b.get("case")
            and (not a["refs"] or not b["refs"] or bool(a["refs"] & b["refs"])))


def counts_as_letter(doc: Dict) -> bool:
    """Only letters have deadlines: not a note, a log file, a spreadsheet or a data file."""
    facts = doc.get("facts") or {}
    return (bool(facts.get("letter")) and (doc.get("file_type") or "").lower().lstrip(".") not in NOT_LETTER_TYPES
            and not doc.get("replaced") and not doc.get("suspicious"))


def _group_of(doc: Dict):
    """The document a copy belongs to: the first one of its duplicate group (same text as PDF, copy or photo)."""
    dup = doc.get("duplicate_of")
    return (dup["scope"], dup["id"]) if dup else (doc["scope"], doc["id"])


def in_workspace(inbox: Dict, workspace_id: Optional[int], kb_folders=None) -> Dict:
    """The inbox limited to one workspace's documents, like the chat of that workspace sees them (§49: the deadlines
    tab listed the car-insurance test letters of another workspace). kb_folders: the knowledge-base documents that
    count too ({document id: folder id} of the documents, and the set of folders the workspace uses, or None for all
    of them); None leaves the knowledge base out, as a chat does unless the knowledge base is switched on.
    workspace_id None: the whole inbox."""
    if workspace_id is None:
        return inbox
    keep = []
    for doc in inbox.get("documents", []):
        if doc.get("scope") == "ws" and doc.get("workspace_id") == workspace_id:
            keep.append(doc)
        elif doc.get("scope") == "kb" and kb_folders is not None:
            folder_of, active = kb_folders
            if active is None or folder_of.get(doc["id"]) in active:
                keep.append(doc)
    return {**inbox, "documents": keep}


def build_deadlines(inbox: Dict, today: str, past_days: int = 0) -> List[Dict]:
    """The deadlines, payments and appointments of the inbox letters, oldest date first. One deadline stands for a
    letter and all its copies: the PDF, a second copy and the photo of it are one entry that lists the documents it
    comes from (`sources`) and all their keys (`keys`). Two amounts due on one day in a letter (income tax 500,00 EUR and
    church tax 45,00 EUR) are two entries, each with its amount in its key; the first also answers to the key without an
    amount, under which marks and reminders were stored before.

    Left out: documents that are not letters (notes, log and data files), letters a newer letter replaced, letters with
    scam signs (a scam's "deadline" is nothing to do), and, for a date that has passed, deadlines whose letters were all
    marked done (that is how a paid bill leaves the overdue list).

    past_days (the calendar view, at most MAX_PAST_DAYS): a passed deadline that would be left out stays when it is at
    most that many days old, marked past=True, so the calendar can show the last weeks with their done marks. Without
    it the list is the same as before."""
    past_days = max(0, min(int(past_days or 0), MAX_PAST_DAYS))
    now = date.fromisoformat(today)
    out = []
    for doc in sorted(inbox.get("documents", []), key=lambda d: (d.get("added") or "", d["scope"], d["id"])):
        if not counts_as_letter(doc):
            continue
        facts = doc.get("facts") or {}
        sender = (facts.get("sender") or {}).get("value")
        kind_of_letter = (facts.get("type") or {}).get("value")
        refs = {_norm_ref(r["value"]) for r in facts.get("references", [])}
        group = _group_of(doc)
        amounts = {}  # the different amounts of a kind due on a day, in the order of the letter
        for f in facts.get("dates", []):
            if f.get("amount") and not f.get("ambiguous"):
                listed = amounts.setdefault((f.get("kind"), f["value"]), [])
                if amount_value(f["amount"]) not in listed:
                    listed.append(amount_value(f["amount"]))
        for f in facts.get("dates", []):
            if f.get("kind") not in DEADLINE_KINDS:
                continue
            if f.get("ambiguous"):
                continue  # "03/04/2026": no deadline, reminder or calendar entry until the user has chosen a reading
            days = (date.fromisoformat(f["value"]) - now).days
            listed = amounts.get((f["kind"], f["value"]), [])
            amount = amount_value(f.get("amount")) or (listed[0] if listed else "")
            plain = deadline_key(doc["scope"], doc["id"], f["value"], f["kind"])
            key = deadline_key(doc["scope"], doc["id"], f["value"], f["kind"], amount) if len(listed) > 1 else plain
            own_keys = [key] if key == plain or amount != listed[0] else [key, plain]
            source = {"key": key, "scope": doc["scope"], "document_id": doc["id"], "workspace_id": doc.get("workspace_id"),
                      "filename": doc["filename"], "page": f.get("page"), "line": f.get("line")}
            reading = {"kind": f["kind"], "date": f["value"], "amount": f.get("amount"), "case": facts.get("case"),
                       "refs": refs,
                       "notice": bool(f.get("notice"))}
            mine = next((d for d in out if d["kind"] == f["kind"] and d["date"] == f["value"]
                         and ((group in d["_groups"] and (not amount or not d["_amount"] or amount == d["_amount"]))
                              or same_deadline(reading, d["_reading"]))), None)
            if mine:
                mine["amount"], mine["_amount"] = mine["amount"] or f.get("amount"), mine["_amount"] or amount
                if key not in mine["keys"]:
                    mine["keys"] += [k for k in own_keys if k not in mine["keys"]]
                    mine["sources"].append(source)
                mine["_groups"].add(group)
                mine["_new"] = mine["_new"] or doc.get("status") == "new"
                continue
            out.append({
                "key": key, "keys": own_keys, "sources": [source],
                "scope": doc["scope"], "document_id": doc["id"], "workspace_id": doc.get("workspace_id"),
                "filename": doc["filename"], "title": doc.get("title"), "sender": sender, "type": kind_of_letter,
                "kind": f["kind"], "date": f["value"], "time": f.get("time"), "amount": f.get("amount"),
                "notice": f.get("notice"), "cancel": bool(f.get("cancel")), "suspicious": bool(doc.get("suspicious")),
                "text": f.get("text"), "page": f.get("page"), "line": f.get("line"),
                "days": days, "state": _state(days), "reminders": [], "reminder_active": False, "done": False,
                "_groups": {group}, "_reading": reading, "_amount": amount, "_new": doc.get("status") == "new",
            })
    kept = []
    for d in out:
        if d["days"] < 0 and not d["_new"]:
            if -d["days"] > past_days:
                continue
            d["past"] = True  # only in the calendar's look back: not counted, no reminder (summary, add_reminders)
        for private in ("_groups", "_reading", "_amount", "_new"):
            d.pop(private)
        kept.append(d)
    kept.sort(key=lambda d: (d["date"], d.get("time") or "", d["filename"]))
    return kept


def add_reminders(deadlines: List[Dict], rows: Iterable, today: str) -> List[Dict]:
    """Put the stored reminders (rows with scope, document_id, due_date, kind, days_before, acknowledged) on the
    deadlines they belong to. A reminder is active from (due date - days before) until the user confirms it."""
    now = date.fromisoformat(today)
    by_key: Dict[str, list] = {}
    for r in rows:
        by_key.setdefault(deadline_key(r.scope, r.document_id, r.due_date, r.kind), []).append(r)
    for d in deadlines:
        mine = [r for k in d.get("keys", [d["key"]]) for r in by_key.get(k, [])]
        d["reminders"] = sorted({r.days_before for r in mine}, reverse=True)
        d["reminder_active"] = not d.get("past") and any(
            not r.acknowledged and date.fromisoformat(r.due_date) - timedelta(days=r.days_before) <= now for r in mine)
    return deadlines


def summary(deadlines: List[Dict]) -> Dict:
    """The counts by state and the number of active reminders, of the list the user sees by default: deadlines marked
    done, and passed ones that are only there for the calendar's look back (past), are not counted as open."""
    shown = [d for d in deadlines if not d.get("past")]
    open_ones = [d for d in shown if not d["done"]]
    counts = {s: sum(1 for d in open_ones if d["state"] == s) for s in ("overdue", "today", "soon", "upcoming")}
    counts["done"] = len(shown) - len(open_ones)
    return {"counts": counts, "reminders_due": sum(1 for d in shown if d["reminder_active"])}


def add_done(deadlines: List[Dict], rows: Iterable, names: Dict = None) -> List[Dict]:
    """Mark the deadlines the user finished (rows with scope, document_id, due_date, kind). A done deadline has no
    active reminder. names: {account id: name} of the accounts that marked a shared letter's deadline done; such a
    deadline gets done_by ("Marked done by Anna")."""
    names = names or {}
    finished = {deadline_key(r.scope, r.document_id, r.due_date, r.kind): getattr(r, "actor_id", None) for r in rows}
    for d in deadlines:
        keys = [k for k in d.get("keys", [d["key"]]) if k in finished]
        d["done"] = bool(keys)
        d["done_by"] = next((names[finished[k]] for k in keys if finished[k] in names), None)
        if d["done"]:
            d["reminder_active"] = False
    return deadlines


# ---------------------------------------------------------------- the calendar file (RFC 5545)

def ics_text(value: str) -> str:
    """Escape a TEXT value: backslash, semicolon, comma and line breaks (RFC 5545, 3.3.11)."""
    return (value or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r\n", "\n") \
        .replace("\r", "\n").replace("\n", "\\n")


def ics_fold(line: str) -> str:
    """Content lines are at most 75 octets; a longer one continues on a line that starts with a space. A character is
    never split in the middle."""
    out, current = [], ""
    for ch in line:
        if len((current + ch).encode()) > 73:
            out.append(current)
            current = " "
        current += ch
    out.append(current)
    return "\r\n".join(out)


def _trigger(days_before: int, timed: bool) -> str:
    """When the alarm rings, relative to the start of the event. An all-day event starts at midnight; its alarm rings at
    ALARM_HOUR, `days_before` days earlier (0: the morning of the day)."""
    if timed:
        return f"-P{days_before}D" if days_before else "-PT1H"
    if days_before == 0:
        return f"PT{ALARM_HOUR}H"
    left = days_before - 1
    return f"-P{left}DT{24 - ALARM_HOUR}H" if left else f"-PT{24 - ALARM_HOUR}H"


def deadlines_calendar(deadlines: List[Dict], stamp: str, lang: str = "en") -> str:
    """The deadlines as an iCalendar file. Deadlines and payments are all-day events; an appointment with a time is a
    one-hour event at that time. Each event has an alarm for every reminder the user set for it, or one
    DEFAULT_ALARM_DAYS days before. The event's UID comes from the deadline's key, so importing the file again updates
    the events instead of doubling them. Made on this PC; nothing is sent anywhere."""
    words = LABELS.get(lang, LABELS["en"])
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//StarkLLM//Deadlines//EN", "CALSCALE:GREGORIAN",
             "METHOD:PUBLISH", "X-WR-CALNAME:StarkLLM"]
    for d in deadlines:
        day = date.fromisoformat(d["date"])
        timed = d["kind"] == "appointment" and bool(d.get("time"))
        who = d.get("title") or d.get("sender") or d["filename"]
        title = (f"{words['notice'] if d.get('notice') or d.get('cancel') else words.get(d['kind'], words['date'])}: {who}"
                 + (f" ({d['amount']})" if d.get("amount") else ""))
        source = words["source"].format(file=d["filename"], page=d.get("page") or 1) \
            + (words["line"].format(line=d["line"]) if d.get("line") else "")
        # the first of several amounts keeps the entry it had in calendars before the amount was part of the key
        plain = ":".join(d["key"].split(":")[:4])
        uid = hashlib.sha256((plain if plain in d.get("keys", []) else d["key"]).encode()).hexdigest()[:24] + "@starkllm.local"
        lines += ["BEGIN:VEVENT", f"UID:{uid}", f"DTSTAMP:{stamp}"]
        if timed:
            hh, mm = d["time"].split(":")
            lines += [f"DTSTART:{day:%Y%m%d}T{hh}{mm}00", "DURATION:PT1H"]
        else:
            lines += [f"DTSTART;VALUE=DATE:{day:%Y%m%d}", f"DTEND;VALUE=DATE:{day + timedelta(days=1):%Y%m%d}",
                      "TRANSP:TRANSPARENT"]
        lines += [ics_fold(f"SUMMARY:{ics_text(title)}"),
                  ics_fold(f"DESCRIPTION:{ics_text((d.get('text') or '') + chr(10) + source)}")]
        for n in (d.get("reminders") or [DEFAULT_ALARM_DAYS]):
            lines += ["BEGIN:VALARM", "ACTION:DISPLAY", f"TRIGGER:{_trigger(n, timed)}",
                      ics_fold(f"DESCRIPTION:{ics_text(title)}"), "END:VALARM"]
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"
