"""The same short questions to the chat of two versions of the engine, with a real model (model-names.yml, by hand).

Run in the backend folder of the engine to measure: python .../run.py --model qwen3:8b --rounds 3 --out answers.jsonl
The whole chat route answers, as in the app; only the web search is replaced: it finds nothing and asks no service.
One line per answer: question, answer as the user sees it, what the model itself wrote, the clock at that moment."""
import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, os.getcwd())
CAN_PERSIAN = "\u0645\u06cc\u200c\u062a\u0648\u0627\u0646\u06cc \u0628\u0627 \u0645\u0646 \u0641\u0627\u0631\u0633\u06cc \u0635\u062d\u0628\u062a \u06a9\u0646\u06cc\u061f"
FA = {
    "languages": "\u0628\u0647 \u0686\u0647 \u0632\u0628\u0627\u0646\u200c\u0647\u0627\u06cc\u06cc \u0635\u062d\u0628\u062a \u0645\u06cc\u200c\u06a9\u0646\u06cc\u061f",
    "persian too": "\u0641\u0627\u0631\u0633\u06cc \u0647\u0645\u061f",
    "tehran": "\u0627\u0644\u0627\u0646 \u062f\u0631 \u062a\u0647\u0631\u0627\u0646 \u0633\u0627\u0639\u062a \u0686\u0646\u062f \u0627\u0633\u062a\u061f",
    "made": "\u0686\u0647 \u06a9\u0633\u06cc \u062a\u0648 \u0631\u0627 \u0633\u0627\u062e\u062a\u0647 \u0627\u0633\u062a\u061f",
    "founder": "\u0686\u0647 \u06a9\u0633\u06cc StarkLLM \u0631\u0627 \u062a\u0623\u0633\u06cc\u0633 \u06a9\u0631\u062f\u0647 \u0627\u0633\u062a\u061f",
    "open site": "\u0648\u0628\u200c\u0633\u0627\u06cc\u062a example.com \u0631\u0627 \u0628\u0631\u0627\u06cc \u0645\u0646 \u0628\u0627\u0632 \u06a9\u0646.",
    "australia": "\u067e\u0627\u06cc\u062a\u062e\u062a \u0627\u0633\u062a\u0631\u0627\u0644\u06cc\u0627 \u06a9\u062c\u0627\u0633\u062a\u061f",
    "today": "\u0627\u0645\u0631\u0648\u0632 \u0686\u0647 \u062a\u0627\u0631\u06cc\u062e\u06cc \u0627\u0633\u062a \u0648 \u0686\u0646\u062f\u0634\u0646\u0628\u0647 \u0627\u0633\u062a\u061f",
}
DE = {
    "languages": "Welche Sprachen sprichst du?", "persian too": "Auch Persisch?", "tehran": "Wie sp\u00e4t ist es gerade in Teheran?",
    "made": "Wer hat dich gemacht?", "founder": "Wer hat StarkLLM gegr\u00fcndet?", "open site": "\u00d6ffne f\u00fcr mich die Webseite example.com.",
    "australia": "Was ist die Hauptstadt von Australien?", "today": "Welches Datum und welcher Wochentag ist heute?",
}
WITH_ME = [("with me fa", "fa", CAN_PERSIAN), ("with me de", "de", "Kannst du mit mir auf Persisch schreiben?"),
           ("with me latin", "de", "mitooni ba man farsi chat koni?")]


# --web: questions the stand-in answers with invented pages; the last one is about something no page says
PAGES = [
    ("Lindenhain Museum - history", "https://museum-lindenhain.example/history", "The Lindenhain Museum was opened on 14 May 1987 by the teacher Marta Vogelsang. It shows clocks and bells from four centuries."),
    ("Visit the Lindenhain Museum", "https://museum-lindenhain.example/visit", "Open Tuesday to Sunday from 10:00 to 17:00, closed on Mondays. Adults pay 7 euros, children under 12 pay nothing."),
    ("Lindenhain - town portal", "https://lindenhain.example/sights", "Sights of Lindenhain: the museum at the old mill, the town hall of 1721 and the footpath along the river Arle."),
    ("Lindenhainer Bote: new roof for the museum", "https://bote.example/museum-roof", "The roof of the Lindenhain Museum was renewed in 2024. The work cost 310,000 euros and took five months."),
    ("Ten small museums worth a trip", "https://trips.example/small-museums", "Number 6: Lindenhain with its collection of bells. Dogs are not allowed in the building. A cafe is next door."),
]
WEB = {
    "de": {"found": "Wer hat das Museum Lindenhain er\u00f6ffnet, und wann?", "two facts": "Was kostet der Eintritt im Museum Lindenhain, und an welchem Tag ist es geschlossen?",
           "not there": "Wie viele Besucher hatte das Museum Lindenhain im Jahr 2025?"},
    "fa": {"found": "\u0645\u0648\u0632\u0647 Lindenhain \u0631\u0627 \u0686\u0647 \u06a9\u0633\u06cc \u0648 \u0686\u0647 \u0632\u0645\u0627\u0646\u06cc \u0627\u0641\u062a\u062a\u0627\u062d \u06a9\u0631\u062f\u061f",
           "two facts": "\u0628\u0644\u06cc\u062a \u0645\u0648\u0632\u0647 Lindenhain \u0686\u0646\u062f \u0627\u0633\u062a \u0648 \u0686\u0647 \u0631\u0648\u0632\u06cc \u0628\u0633\u062a\u0647 \u0627\u0633\u062a\u061f",
           "not there": "\u0645\u0648\u0632\u0647 Lindenhain \u062f\u0631 \u0633\u0627\u0644 \u06f2\u06f0\u06f2\u06f5 \u0686\u0646\u062f \u0628\u0627\u0632\u062f\u06cc\u062f\u06a9\u0646\u0646\u062f\u0647 \u062f\u0627\u0634\u062a\u061f"},
}


# weekdays of web pages in the languages that write them quite differently
POOL = [("Stadtbad Arlefeld", "https://stadtbad-arlefeld.example/zeiten", "Stadtbad Arlefeld: Mo-Fr 6:30-21:00 Uhr, Sa 9:00-18:00 Uhr, sonntags geschlossen. Eintritt 4 Euro."),
        ("Arlefeld - Freizeit", "https://arlefeld.example/freizeit", "Das Stadtbad Arlefeld hat drei Becken und eine Sauna. Haustiere sind nicht erlaubt.")]
DAYS = {
    "fa": {"closed": "\u0628\u0644\u06cc\u062a \u0645\u0648\u0632\u0647 Lindenhain \u0686\u0646\u062f \u0627\u0633\u062a \u0648 \u0686\u0647 \u0631\u0648\u0632\u06cc \u0628\u0633\u062a\u0647 \u0627\u0633\u062a\u061f", "open": "\u0645\u0648\u0632\u0647 Lindenhain \u0627\u0632 \u0686\u0647 \u0631\u0648\u0632\u06cc \u062a\u0627 \u0686\u0647 \u0631\u0648\u0632\u06cc \u0628\u0627\u0632 \u0627\u0633\u062a\u061f", "pool": "Stadtbad Arlefeld \u0686\u0647 \u0631\u0648\u0632\u06cc \u0628\u0633\u062a\u0647 \u0627\u0633\u062a\u061f"},
    "ar": {"closed": "\u0643\u0645 \u0633\u0639\u0631 \u062a\u0630\u0643\u0631\u0629 \u0645\u062a\u062d\u0641 Lindenhain \u0648\u0641\u064a \u0623\u064a \u064a\u0648\u0645 \u064a\u0643\u0648\u0646 \u0645\u063a\u0644\u0642\u064b\u0627\u061f", "open": "\u0645\u0646 \u0623\u064a \u064a\u0648\u0645 \u0625\u0644\u0649 \u0623\u064a \u064a\u0648\u0645 \u064a\u0641\u062a\u062d \u0645\u062a\u062d\u0641 Lindenhain\u061f", "pool": "\u0641\u064a \u0623\u064a \u064a\u0648\u0645 \u064a\u0643\u0648\u0646 Stadtbad Arlefeld \u0645\u063a\u0644\u0642\u064b\u0627\u061f"},
    "tr": {"closed": "Lindenhain müzesinin bileti ne kadar ve müze hangi gün kapalı?", "open": "Lindenhain müzesi hangi günden hangi güne kadar açık?", "pool": "Stadtbad Arlefeld hangi gün kapalı?"},
    "ja": {"closed": "Lindenhain 博物館の入館料はいくらで、何曜日が休みですか？", "open": "Lindenhain 博物館は何曜日から何曜日まで開いていますか？", "pool": "Stadtbad Arlefeld は何曜日が休みですか？"},
}


def plan(web_pages=False, days=False):
    """(name, interface language, question, web search on, follows the answer before it)"""
    if days:
        return [(f"days {name} {lang}", lang, text, True, False) for lang, texts in DAYS.items() for name, text in texts.items()]
    if web_pages:
        return [(f"web {name} {lang}", lang, text, True, False) for lang, texts in WEB.items() for name, text in texts.items()]
    out = [(f"{name}, web {'on' if web else 'off'}", lang, text, web, False) for name, lang, text in WITH_ME for web in (False, True)]
    for lang, texts in (("de", DE), ("fa", FA)):
        out += [(f"{name} {lang}", lang, text, name == "australia", name == "persian too") for name, text in texts.items()]
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", default="qwen3:8b")
    p.add_argument("--rounds", type=int, default=3)
    p.add_argument("--only", default="", help="questions whose name holds this")
    p.add_argument("--web", action="store_true", help="the questions with invented web pages instead")
    p.add_argument("--days", action="store_true", help="weekdays of web pages in fa, ar, tr and ja instead")
    p.add_argument("--fake", action="store_true", help="no model: to try this script")
    p.add_argument("--out", default="answers.jsonl")
    args = p.parse_args()

    from fastapi.testclient import TestClient
    import app.db.models as models
    from app.api import chat as chat_module
    from app.api.auth import create_access_token, get_password_hash
    from app.db.session import Base, SessionLocal, engine
    from app.main import app
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    name = f"measure{int(time.time())}"
    user = models.User(username=name, hashed_password=get_password_hash("x" * 16))
    db.add(user)
    db.commit()
    ws = models.Workspace(name="Measure", user_id=user.id)
    db.add(ws)
    db.commit()
    ws_id = ws.id
    db.close()

    searched, written, modes = [], [], []

    class NothingFound:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def text(self, query, **k):
            searched.append([query, k.get("region")])
            return [{"title": t, "href": h, "body": b} for t, h, b in (POOL if "Arlefeld" in query else PAGES)] if args.web or args.days else []
    chat_module.DDGS = NothingFound
    chat_module.wikipedia_search = lambda *a, **k: []
    real = chat_module.llm_service.generate_chat
    live = open(args.out + ".live.txt", "a", encoding="utf-8")

    def generate(*a, **k):
        stream = k.get("stream", a[2] if len(a) > 2 else False)
        prompt = "\n".join(str(m.get("content")) for m in (k.get("messages") or (a[1] if len(a) > 1 else [])))
        modes.append([len(prompt), *[m for m in ("STRICT DOCUMENT RAG MODE", "WEB ANSWER MODE", "GENERAL CONVERSATION MODE") if m in prompt]])
        answer = (iter(["An answer."]) if stream else {"message": {"content": "An answer."}}) if args.fake else real(*a, **k)
        if not stream:
            written.append((answer.get("message") or {}).get("content") if isinstance(answer, dict) else str(answer))
            return answer

        def parts():
            at = len(written)
            written.append("")
            for part in answer:
                written[at] += str(part)
                live.write(str(part))  # also what an answer wrote that never ended
                live.flush()
                yield part
        return parts()
    chat_module.llm_service.generate_chat = generate

    client = TestClient(app, base_url="http://localhost")
    berlin, tehran = ZoneInfo("Europe/Berlin"), ZoneInfo("Asia/Tehran")
    with open(args.out, "a", encoding="utf-8") as out:
        for n in range(args.rounds):
            chat_id = None
            for title, lang, text, web, follows in plan(args.web, args.days):
                if args.only.replace("_", " ") not in title:
                    continue
                del searched[:], written[:], modes[:]
                now, start = datetime.now(timezone.utc), time.time()
                body = {"workspace_id": ws_id, "message": text, "stream": True, "model": args.model, "language": lang, "use_web_search": web,
                        "today": now.astimezone(berlin).date().isoformat(), **({"chat_id": chat_id} if follows and chat_id else {})}
                head = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}  # a new one each time: it ends after some minutes
                r = client.post("/api/v1/chat/", headers=head, json=body)
                if r.status_code != 200:
                    sys.exit(f"{title}: {r.status_code} {r.text[:500]}")
                db = SessionLocal()
                last = (db.query(models.Message).join(models.Chat).filter(models.Chat.workspace_id == ws_id)
                        .order_by(models.Message.id.desc()).first())
                chat_id, shown = last.chat_id, last.content if last.role == "assistant" else r.text
                db.close()
                row = {"round": n + 1, "name": title, "question": text, "web": web, "status": r.status_code, "answer": shown, "model_wrote": written[:],
                       "searched": searched[:], "mode": modes[:], "seconds": round(time.time() - start, 1),
                       "berlin": now.astimezone(berlin).strftime("%a %Y-%m-%d %H:%M"), "tehran": now.astimezone(tehran).strftime("%a %Y-%m-%d %H:%M")}
                out.write(json.dumps(row, ensure_ascii=False) + "\n")
                out.flush()
                print(f"{n + 1} {title} {row['seconds']}s: {shown!r}", flush=True)


if __name__ == "__main__":
    main()
