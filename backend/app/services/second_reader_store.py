"""What the second reader found (services/second_reader.py), kept per document, and what the user decided about it.

One row per document and model (SecondReading): the checked values only, never the model's answer, protected at rest like
other text of a letter, with the fingerprint of the text it was read from. Another text (read again, OCR in another
language) makes it void; another version of the checks too. Rows and decisions go with their document (DOCUMENT_LINKED).

`apply` puts a reading beside the facts of the rules:
  * a value the user confirmed counts like a value of the rules, also for deadlines, reminders and the calendar;
  * a value the user rejected is gone;
  * an undecided value is in facts["second"]["items"], to be checked, and nowhere else: no date, amount or sender of the facts
    comes from it. Where the two readers disagree, the rules' value stays where it was, marked check=True: the lists show
    "please check" and no reminder or calendar entry is made from it (api/dashboard)."""
import hashlib
import json
import logging
from typing import Dict, Iterable, List, Optional, Tuple

from app.db import models
from app.services import household, second_reader
from app.services.facts_service import case_key

logger = logging.getLogger(__name__)

NOTHING = {"fields": None, "decisions": {}}


def fingerprint(pages: Dict[int, str]) -> str:
    return hashlib.sha256(second_reader.letter_text(pages or {}).encode("utf-8", "ignore")).hexdigest()


def save(db, scope: str, document_id: int, model: str, pages: Dict[int, str], result: dict) -> None:
    row = db.query(models.SecondReading).filter_by(scope=scope, document_id=document_id, model=model).first()
    if not row:
        row = models.SecondReading(scope=scope, document_id=document_id, model=model)
        db.add(row)
    row.status, row.seconds, row.version = result["status"], result["seconds"], second_reader.VERSION
    row.result = json.dumps({"text": fingerprint(pages), "fields": result.get("fields")}, ensure_ascii=False)
    row.created_at = models.datetime.utcnow()
    db.commit()


def forget(db, scope: str, document_id: int) -> None:
    """The document was read in again: its second reading is void. The user's decisions stay (they are about values)."""
    db.query(models.SecondReading).filter_by(scope=scope, document_id=document_id).delete()
    db.commit()


def load(db, user_id: int) -> Dict[Tuple[str, int], dict]:
    """{(scope, document id): {"rows": [...], "decisions": {(field, key): correct}}} for the account's documents."""
    out: Dict[Tuple[str, int], dict] = {}
    for row in db.query(models.SecondReading).filter(models.SecondReading.version == second_reader.VERSION).order_by(
            models.SecondReading.created_at.desc(), models.SecondReading.id.desc()).all():
        out.setdefault((row.scope, row.document_id), {"rows": [], "decisions": {}})["rows"].append(row)
    for d in db.query(models.SecondReadingDecision).filter(
            household.decisions_visible(models.SecondReadingDecision, user_id)).all():
        out.setdefault((d.scope, d.document_id), {"rows": [], "decisions": {}})["decisions"][(d.field, d.key)] = bool(d.correct)
    return out


def current(entry: Optional[dict], pages: Dict[int, str]) -> dict:
    """The newest reading of this very text: {"fields", "status", "decisions"}; fields None when there is none."""
    if not entry:
        return {**NOTHING, "status": None}
    mark = None
    for row in entry["rows"]:
        try:
            data = json.loads(row.result or "{}")
        except ValueError:
            continue
        mark = mark or fingerprint(pages)
        if data.get("text") == mark:
            return {"fields": data.get("fields"), "status": row.status, "decisions": entry["decisions"]}
    return {"fields": None, "status": None, "decisions": entry["decisions"]}


# the inbox asks every 20 seconds and letters rarely change: what is to be checked is worked out once per letter
_COMPARED: Dict[str, list] = {}


def _compared(facts: dict, fields: dict, pages: Dict[int, str]) -> list:
    key = hashlib.sha1(repr((facts, fields, sorted(pages.items()))).encode("utf-8", "ignore")).hexdigest()
    if key not in _COMPARED:
        if len(_COMPARED) > 5000:
            _COMPARED.clear()
        _COMPARED[key] = second_reader.compare(facts, fields, pages)
    return [dict(item) for item in _COMPARED[key]]


def _date_entry(item: dict) -> dict:
    """A deadline of the second reader as the facts list dates. No amount and no time: it confirms a day, nothing more."""
    out = {"value": item["value"], "page": item["page"], "text": item["text"], "kind": "deadline", "amount": None, "time": None,
           "line": None, "confirmed": True}
    if item.get("ambiguous"):  # "03/04/2027": the user still says how it is read, as for a date of the rules
        out.update(ambiguous=True, readings=item["readings"], literal=item["literal"])
    return out


def apply(facts: dict, pages: Dict[int, str], reading: dict) -> dict:
    """The facts with the reading beside them (see the module text). The facts given are not changed."""
    fields, decisions = reading.get("fields"), reading.get("decisions") or {}
    if not fields or not facts.get("letter") or facts.get("warnings"):
        return facts
    try:
        items = _compared(facts, fields, pages)
    except Exception as e:  # never in the way of the rules
        logger.warning("The second reading of a letter could not be compared: %s", type(e).__name__)
        return facts
    if not items:
        return facts
    out, open_items = {**facts}, []
    rule_amount = second_reader.rule_amount(facts, pages)
    for item in items:
        field, decided = item["field"], decisions.get((item["field"], item["key"]))
        if decided is None:
            open_items.append(item)
            continue
        if not decided:
            continue
        fact = {"value": item["value"], "page": item["page"], "text": item["text"], "confirmed": True}
        if field == "sender":
            out["sender"] = fact
        elif field == "letter_date":
            out["date"] = fact
        elif field == "amount_due":
            rest = [{**a, "total": False} for a in out["amounts"] if (a.get("number"), a.get("currency")) != (item["number"], item["currency"])]
            out["amounts"] = [{**fact, "number": item["number"], "currency": item["currency"], "role": None, "total": True}, *rest]
        elif field == "deadlines":
            out["dates"] = [*out["dates"], _date_entry(item)]
        else:
            out["references"] = [*out["references"], {**fact, "kind": "reference", "label": None}]
    # where the readers disagree the rules' value is a question too, until the user has decided
    torn = {i["field"] for i in open_items if i["status"] == "conflict"}
    if "sender" in torn and out.get("sender"):
        out["sender"] = {**out["sender"], "check": True}
    if "letter_date" in torn and out.get("date"):
        out["date"] = {**out["date"], "check": True}
    if "amount_due" in torn and rule_amount:
        out["amounts"] = [{**a, "check": True} if (a.get("number"), a.get("currency")) == (rule_amount["number"], rule_amount["currency"])
                          else a for a in out["amounts"]]
    if "deadlines" in torn:
        out["dates"] = mark_dates(out["dates"], open_items)
    if out.get("sender") is not facts.get("sender"):
        out["case"] = case_key(out)
    if open_items:
        out["second"] = {"items": open_items}
    return out


def torn_days(items: Iterable[dict]) -> set:
    """The days of the rules that the second reader contradicts."""
    return {r["value"] for i in items if i["field"] == "deadlines" and i["status"] == "conflict" for r in i["rule"]}


def mark_dates(dates: List[dict], items: Iterable[dict], key: str = "value") -> List[dict]:
    days = torn_days(items)
    return [{**d, "check": True} if d.get(key) in days and not d.get("confirmed") and d.get("kind") in ("deadline", "payment", "objection")
            else d for d in dates]


def decide(db, user_id: int, scope: str, document_id: int, field: str, key: str, correct: Optional[bool]) -> None:
    """The user says whether a value is right (or takes it back with None). Kept like a date reading: a shared document's
    decision is the household's."""
    rows = [d for d in db.query(models.SecondReadingDecision).filter(
        household.decisions_visible(models.SecondReadingDecision, user_id), models.SecondReadingDecision.scope == scope,
        models.SecondReadingDecision.document_id == document_id, models.SecondReadingDecision.field == field).all() if d.key == key]
    if correct is None:
        for d in rows:
            db.delete(d)
    elif rows:
        rows[0].correct, rows[0].actor_id = int(correct), user_id
    else:
        db.add(models.SecondReadingDecision(user_id=household.decision_owner(db, scope, document_id, user_id), scope=scope,
                                            document_id=document_id, field=field, key=key, correct=int(correct), actor_id=user_id))
    household.log_document(db, scope, document_id, user_id, "edited")
    db.commit()
