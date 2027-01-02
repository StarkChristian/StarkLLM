"""One targeted second try when a check after the answer finds a concrete mistake (harness idea D, 23 Dec 2026).

The checks after the answer (date_check: a wrong result date, a wrong weekday, a day that does not exist;
payment_check: an amount or an account number no letter holds) only wrote a note under the answer. A small model that
is told only "check this" makes the same mistake again. Here the mistake is named exactly ("you wrote 290 EUR; the
letters hold 250,00 EUR") and the model is asked ONCE more for the whole answer. The new answer is taken only when it
has fewer such mistakes and is not much shorter; otherwise the first answer stays with its notes as before.

Limits: one second try per answer, at most REPAIR_SECONDS for it, on only with STARKLLM_ANSWER_REPAIR=on (off until measured) (the eval
turns it on and off). Never raises: any error keeps the first answer.
"""
import asyncio
import logging
import os
import time
from datetime import date
from typing import Callable, Iterable, List, Optional

logger = logging.getLogger(__name__)

WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
MAX_FINDINGS = 4
MIN_KEPT = 0.4  # a second answer shorter than this part of the first one is no repair (an apology, a bare number)

# shown above the second answer in a streamed chat (the first one is already on the screen)
HEADER = {
    "en": "Corrected answer", "de": "Korrigierte Antwort", "es": "Respuesta corregida", "fr": "R\u00e9ponse corrig\u00e9e",
    "it": "Risposta corretta", "tr": "D\u00fczeltilmi\u015f cevap", "zh": "\u66f4\u6b63\u540e\u7684\u56de\u7b54",
    "ja": "\u8a02\u6b63\u3057\u305f\u56de\u7b54",
    "ar": "\u0627\u0644\u0625\u062c\u0627\u0628\u0629 \u0627\u0644\u0645\u0635\u062d\u062d\u0629",
    "fa": "\u067e\u0627\u0633\u062e \u0627\u0635\u0644\u0627\u062d\u200c\u0634\u062f\u0647", "pt": "Resposta corrigida",
}

ASK = ("The app checked your answer against the letters and found a mistake:\n{found}\n"
       "Write the whole answer again with this fixed. Keep everything else that was right, write in the same language "
       "as before, and do not mention this check or apologise.")


def enabled() -> bool:
    return os.environ.get("STARKLLM_ANSWER_REPAIR", "off").strip().lower() in ("on", "1", "true", "yes")  # off until measured


def seconds() -> float:
    try:
        return max(5.0, float(os.environ.get("STARKLLM_REPAIR_SECONDS", "45")))
    except ValueError:
        return 45.0


# ------------------------------------------------------------------------------------------------ findings

def _amount_findings(answer: str, pay_read: str) -> List[str]:
    from app.services import payment_check as pc
    out = []
    plain_read = pc._plain(pay_read)
    held = []  # (cents, as the letter writes it) of the amounts of money in the text read
    for v, currency, _, (s, e) in pc._money(plain_read, spans=True):
        written = pay_read[s:e].strip() if len(plain_read) == len(pay_read) else plain_read[s:e].strip()
        if currency and written and (v, written) not in held:
            held.append((v, written))
    for wrong in pc.doubtful_amounts(answer, pay_read):
        values = [v for v, *_ in pc._money(pc._plain(wrong))]
        near = sorted(held, key=lambda h: min(abs(h[0] - v) for v in values)) if values and held else []
        names = list(dict.fromkeys(w for _, w in near))[:3]
        out.append(f"- You wrote {wrong}, but no letter has this amount and it is not worked out of their amounts."
                   + (f" The nearest amounts in the letters are: {', '.join(names)}." if names else "")
                   + " Give the amount exactly as the letter writes it.")
    kinds = pc.problems(answer, pay_read)
    if "iban_invalid" in kinds or "iban_not_found" in kinds:
        out.append("- The account number (IBAN) you wrote is not the one in the letter. Copy it from the letter digit by "
                   "digit.")
    return out


def _date_findings(answer: str, prompt: str, question: str, read: str, today: date) -> List[str]:
    from app.services import date_check, date_facts
    out = []
    found = date_check.expected(prompt or "", question or "")
    if found:
        wrong = date_check.wrong_date(answer, found[0], read, today, question)
        if wrong:
            out.append(f"- You wrote {WEEKDAYS[wrong.weekday()]}, {wrong.isoformat()} as the result, but the DATE FACTS "
                       f"give {WEEKDAYS[found[0].weekday()]}, {found[0].isoformat()}. Use the date of the DATE FACTS.")
    day = date_facts.stated_today(question or "") or today
    for written, weekday in date_check.wrong_weekdays(answer, day, question):
        out.append(f"- {written} is a {WEEKDAYS[weekday]}, not the weekday you wrote beside it.")
    for written, _, days in date_check.missing_dates(answer, day):
        out.append(f"- {written} does not exist: that month has only {days} days.")
    return out


def findings(answer: str, *, prompt: str = "", question: str = "", read: str = "", pay_read: Optional[str] = None,
             today: Optional[date] = None) -> List[str]:
    """The concrete mistakes of the answer, each one line for the model ("- You wrote ..."). prompt: the DATE FACTS
    part (ct.calendar_rule); read: the text the model was given (its dates are never taken for a result); pay_read: the
    text amounts are compared with, None when the answer is not about documents. Never raises."""
    out = []
    if not (answer or "").strip():
        return out
    for part in (lambda: _date_findings(answer, prompt, question, read, today or date.today()),
                 lambda: _amount_findings(answer, pay_read) if pay_read is not None else []):
        try:
            out += part()
        except Exception as e:  # a check of its own may never cost the answer
            logger.debug(f"answer repair: a check failed: {e}")
    return out[:MAX_FINDINGS]


def ask_messages(messages: list, answer: str, found: Iterable[str]) -> list:
    """The messages of the second try: the first answer, then the mistakes named, as the user's last words."""
    return list(messages) + [{"role": "assistant", "content": answer},
                             {"role": "user", "content": ASK.format(found="\n".join(found))}]


def better(first: str, second: str, first_found: List[str], second_found: List[str]) -> bool:
    """Is the second answer a repair of the first: fewer mistakes, and not just a short scrap of it."""
    second = (second or "").strip()
    return bool(second) and len(second_found) < len(first_found) and len(second) >= MIN_KEPT * len((first or "").strip())


def collect(chunks, until: float, stopped: Callable[[], bool] = lambda: False) -> Optional[str]:
    """The text of the chunks, or None when the time ran out or the user stopped (the stream is closed then)."""
    out = []
    try:
        for chunk in chunks:
            if stopped() or time.monotonic() > until:
                return None
            out.append(chunk if isinstance(chunk, str) else "")
        return "".join(out)
    finally:
        close = getattr(chunks, "close", None)
        if close:
            try:
                close()
            except Exception:
                pass


# ------------------------------------------------------------------------------------------------ the chat turn

def _inputs(ct) -> dict:
    """What the checks after the answer compare with, as api/chat.py _call_prepare hands it to date_check."""
    msgs = getattr(ct, "messages", None) or []
    passages = getattr(ct, "_passages", "") or ""
    texts = [m["content"] for m in msgs if isinstance(m.get("content"), str)]
    return {"prompt": getattr(ct, "calendar_rule", "") or "", "question": ct.req.message or "",
            "read": "\n".join([passages] + [m["content"] for m in msgs if m.get("role") != "system"
                                            and isinstance(m.get("content"), str)]),
            "pay_read": "\n".join(texts) if passages.strip() else None, "today": getattr(ct, "_today", None)}


def _first_try(ct, answer: str):
    """(inputs, mistakes) when a second try is wanted for this answer, else None."""
    if not enabled() or getattr(ct, "_repaired", False) or not (answer or "").strip():
        return None
    inputs = _inputs(ct)
    found = findings(answer, **inputs)
    if not found:
        return None
    ct._repaired = True  # one second try per answer
    return inputs, found


def _plain_messages(ct, msgs) -> list:
    from app.services import prompt_cache
    return prompt_cache.without(msgs, getattr(ct, "_tools_section", "") or "")


async def whole(ct, used: list, answer: str, clean: Callable[[dict], str]) -> str:
    """For an answer given whole (api/chat.py _call_json): the repaired answer, or the first one."""
    try:
        first = _first_try(ct, answer)
        if not first:
            return answer
        inputs, found = first
        req = ct.req
        msgs = ask_messages(_plain_messages(ct, used), answer, found)

        def ask():
            from app.services.llm_service import llm_service
            chunks = llm_service.generate_chat(ct.model_name, msgs, stream=True, options=getattr(ct, "options", None),
                                               provider=req.provider or "ollama", api_key=req.api_key,
                                               base_url=req.base_url)
            return collect(chunks, time.monotonic() + seconds())
        raw = await asyncio.to_thread(ask)
        second = clean({"message": {"content": raw}}) if raw else ""
        again = findings(second, **inputs) if second else found
        logger.info(f"answer repair: {len(found)} mistake(s), second try {'taken' if better(answer, second, found, again) else 'not taken'}")
        return second if better(answer, second, found, again) else answer
    except Exception as e:
        logger.warning(f"answer repair: second try failed, the first answer stays: {e}")
        return answer


def streamed(ct, ask: Callable[[list], Iterable[str]], said: str) -> str:
    """For a streamed answer (api/chat.py _call_streamed), whose first text is already on the screen: what follows it,
    that is the notes after the answer as before, or the repaired answer under a short head with its own notes."""
    notes = ct._after_notes
    try:
        first = _first_try(ct, said)
        if not first:
            return notes(said)
        inputs, found = first
        run = ct.run
        raw = collect(ask(ask_messages(_plain_messages(ct, ct.messages), said, found)), time.monotonic() + seconds(),
                      lambda: run.stopped)
        clean = ct._answer_stream()
        second = (clean.feed(raw) + clean.finish(note=False)).strip() if raw else ""
        again = findings(second, **inputs) if second else found
        taken = better(said, second, found, again) and not run.stopped
        logger.info(f"answer repair (streamed): {len(found)} mistake(s), second try {'taken' if taken else 'not taken'}")
        if not taken:
            return notes(said)
        code = (getattr(ct, "_answer_code", None) or "en").split("-")[0]
        return f"\n\n**{HEADER.get(code, HEADER['en'])}:**\n\n{second}" + notes(second)
    except Exception as e:
        logger.warning(f"answer repair: second try failed, the first answer stays: {e}")
        return notes(said)


def after_break(ct, said: str) -> str:
    """The notes after the answer (ct._after_notes) for the part of a streamed answer that was shown before the model's
    stream broke off (api/chat.py _call_streamed), or "" when nothing was shown. Without them, a partial answer that
    uses a letter with scam signs, or gives a date or a payment, was saved without the line the whole answer gets."""
    if not (said or "").strip():
        return ""
    try:
        return ct._after_notes(said)
    except Exception as e:  # a note may never cost what was shown
        logger.warning(f"notes after a broken answer not added: {e}")
        return ""
