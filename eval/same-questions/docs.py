"""German and English letters read in Persian, German and English with a real model (model-names.yml, by hand): is the weekday, the date and
the time of the letter right in the answer? Run in the backend folder of the engine to measure. All letters are invented.

The real ways into the prompt: letters uploaded into a workspace (text files and a picture, read by OCR) and asked about in the chat,
and the question about one file (/file-question). One line per answer, with the text the model was given around the weekday."""
import argparse
import io
import json
import os
import re
import sys
import time

sys.path.insert(0, os.getcwd())
L = {
    "termin.txt": "Zahnarztpraxis Lindenau\nAm Markt 4, 12345 Lindenau\n\nSehr geehrte Frau Beispiel,\n\nIhr Termin zur Kontrolle ist am Dienstag, den 12. Januar 2027, um 14:30 Uhr. "
                  "Bitte bringen Sie Ihre Versichertenkarte mit. Wenn Sie nicht kommen k\u00f6nnen, sagen Sie bitte zwei Tage vorher ab.\n\nMit freundlichen Gr\u00fc\u00dfen\nIhre Praxis Lindenau\n",
    "buergerbuero.txt": "B\u00fcrgerb\u00fcro Arlefeld\n\n\u00d6ffnungszeiten des B\u00fcrgerb\u00fcros\n\nMontag bis Mittwoch von 8:00 bis 16:00 Uhr, donnerstags von 10:00 bis 18:00 Uhr. "
                        "Freitags ist das B\u00fcrgerb\u00fcro geschlossen. Bitte bringen Sie Ihren Ausweis mit.\n",
    "hausverwaltung.txt": "Hausverwaltung Sonntag GmbH\nIhr Ansprechpartner: Herr Freitag\n\nAn alle Mieter der Gartenstra\u00dfe 7\n\nDer Z\u00e4hler im Keller wird abgelesen. "
                          "Bitte geben Sie den Schl\u00fcssel zum Keller bis sp\u00e4testens Mittwoch, 10:00 Uhr, bei Herrn Freitag ab. Danach ist das Ablesen nicht mehr m\u00f6glich.\n",
    "versammlung.txt": "Gartenverein Arlefeld e. V.\n\nEinladung zur Mitgliederversammlung\n\nLiebe Mitglieder,\ndie Versammlung findet am Mittwoch, 16. Juni 2027, um 18:00 Uhr im Vereinsheim statt. "
                       "Auf der Tagesordnung stehen der Bericht der Kasse und die Wahl des Vorstands.\n",
    "abfall.png": "Stadtwerke Arlefeld\n\nAbfuhr der Biotonne\n\nDie Biotonne in der Gartenstra\u00dfe\nwird jeden Donnerstag ab 6:00 Uhr geleert.\nBitte stellen Sie die Tonne rechtzeitig\nan die Stra\u00dfe.\n",
    "library.txt": "Millbrook Town Library\n\nDear reader,\n\nthe library is open from Tuesday to Saturday, 9:00 to 17:00. It is closed on Mondays and Sundays. "
                   "Your book must be returned by Thursday at 12:00.\n",
}
FILE = {"termin": "termin.txt", "closed": "buergerbuero.txt"}  # asked about the file alone too
Q = {
    "fa": {"termin": "\u0648\u0642\u062a \u062f\u0646\u062f\u0627\u0646\u200c\u067e\u0632\u0634\u06a9\u06cc \u0645\u0646 \u0686\u0647 \u0631\u0648\u0632\u06cc \u0627\u0632 \u0647\u0641\u062a\u0647\u060c \u0686\u0647 \u062a\u0627\u0631\u06cc\u062e\u06cc \u0648 \u0686\u0647 \u0633\u0627\u0639\u062a\u06cc \u0627\u0633\u062a\u061f", "closed": "Bürgerbüro \u0686\u0647 \u0631\u0648\u0632\u06cc \u0628\u0633\u062a\u0647 \u0627\u0633\u062a \u0648 \u0686\u0647 \u0631\u0648\u0632\u06cc \u062a\u0627 \u0633\u0627\u0639\u062a \u06f1\u06f8 \u0628\u0627\u0632 \u0627\u0633\u062a\u061f",
           "key": "\u06a9\u0644\u06cc\u062f \u0632\u06cc\u0631\u0632\u0645\u06cc\u0646 \u0631\u0627 \u062d\u062f\u0627\u06a9\u062b\u0631 \u062a\u0627 \u0686\u0647 \u0631\u0648\u0632\u06cc \u0648 \u0686\u0647 \u0633\u0627\u0639\u062a\u06cc \u0628\u0627\u06cc\u062f \u062a\u062d\u0648\u06cc\u0644 \u0628\u062f\u0647\u0645\u061f", "meeting": "\u062c\u0644\u0633\u0647 Gartenverein \u0686\u0647 \u0631\u0648\u0632\u06cc \u0627\u0632 \u0647\u0641\u062a\u0647\u060c \u0686\u0647 \u062a\u0627\u0631\u06cc\u062e\u06cc \u0648 \u0686\u0647 \u0633\u0627\u0639\u062a\u06cc \u0627\u0633\u062a\u061f",
           "bin": "Biotonne \u0686\u0647 \u0631\u0648\u0632\u06cc \u0648 \u0627\u0632 \u0686\u0647 \u0633\u0627\u0639\u062a\u06cc \u062e\u0627\u0644\u06cc \u0645\u06cc\u200c\u0634\u0648\u062f\u061f", "book": "\u06a9\u062a\u0627\u0628 \u06a9\u062a\u0627\u0628\u062e\u0627\u0646\u0647 Millbrook \u0631\u0627 \u062a\u0627 \u0686\u0647 \u0631\u0648\u0632\u06cc \u0648 \u0686\u0647 \u0633\u0627\u0639\u062a\u06cc \u0628\u0627\u06cc\u062f \u0628\u0631\u06af\u0631\u062f\u0627\u0646\u0645\u061f"},
    "de": {"termin": "An welchem Wochentag, an welchem Datum und um wie viel Uhr ist mein Termin beim Zahnarzt?", "closed": "An welchem Tag ist das Bürgerbüro geschlossen und an welchem Tag bis 18 Uhr offen?",
           "key": "Bis zu welchem Tag und welcher Uhrzeit muss ich den Kellerschlüssel abgeben?", "meeting": "An welchem Wochentag, welchem Datum und um wie viel Uhr ist die Versammlung des Gartenvereins?",
           "bin": "An welchem Tag und ab wann wird die Biotonne geleert?", "book": "Bis zu welchem Tag und welcher Uhrzeit muss ich das Buch der Bibliothek Millbrook zurückgeben?"},
    "en": {"termin": "On which weekday, on which date and at what time is my dentist appointment?", "closed": "On which day is the Bürgerbüro closed, and on which day is it open until 18:00?",
           "key": "By which day and what time do I have to hand in the key to the cellar?", "meeting": "On which weekday, on which date and at what time is the meeting of the Gartenverein?",
           "bin": "On which day and from what time is the Biotonne emptied?", "book": "By which day and what time must I return the book to the Millbrook library?"},
}
RIGHT = {"termin": ([1], "14[:.]30|2[:.]30", "12"), "closed": ([4, 3], "", ""), "key": ([2], "10", ""), "meeting": ([2], "18|6", "16"), "bin": ([3], "6", ""), "book": ([3], "12", "")}


def picture(text):
    from PIL import Image, ImageDraw, ImageFont
    font = None
    for path in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", "C:/Windows/Fonts/arial.ttf"):
        if os.path.exists(path):
            font = ImageFont.truetype(path, 36)
            break
    image = Image.new("RGB", (1240, 900), "white")
    ImageDraw.Draw(image).multiline_text((90, 90), text, fill="black", font=font, spacing=18)
    out = io.BytesIO()
    image.save(out, "PNG", dpi=(150, 150))
    return out.getvalue()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", default="qwen3:8b")
    p.add_argument("--rounds", type=int, default=5)
    p.add_argument("--lang", default="fa,de,en")
    p.add_argument("--only", default="", help="names of questions, with commas")
    p.add_argument("--ways", default="chat,file")
    p.add_argument("--dated", action="store_true", help="also a letter with a date of its own, and the key asked about as a file")
    p.add_argument("--fake", action="store_true", help="no model: to try this script")
    p.add_argument("--out", default="answers.jsonl")
    args = p.parse_args()
    if args.dated:
        L["schulamt.txt"] = ("Schulamt Arlefeld\nArlefeld, den 3. Mai 2027\n\nSehr geehrte Frau Beispiel,\n\nbitte geben Sie das Formular f\u00fcr die Anmeldung bis sp\u00e4testens Mittwoch, 12:00 Uhr, "
                             "im Sekretariat ab.\n\nMit freundlichen Gr\u00fc\u00dfen\nIhr Schulamt\n")
        FILE.update(key="hausverwaltung.txt", form="schulamt.txt")
        Q["de"]["form"] = "Bis wann muss ich das Formular vom Schulamt abgeben?"
        Q["en"]["form"] = "By when do I have to hand in the form of the Schulamt?"
        Q["fa"]["form"] = "\u0641\u0631\u0645 Schulamt \u0631\u0627 \u062a\u0627 \u0686\u0647 \u0632\u0645\u0627\u0646\u06cc \u0628\u0627\u06cc\u062f \u062a\u062d\u0648\u06cc\u0644 \u0628\u062f\u0647\u0645\u061f"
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
    prompts, real = [], chat_module.llm_service.generate_chat

    def generate(*a, **k):
        prompts.append("\n".join(str(m.get("content")) for m in (k.get("messages") or (a[1] if len(a) > 1 else []))))
        if not args.fake:
            return real(*a, **k)
        return iter(["An answer."]) if k.get("stream", a[2] if len(a) > 2 else False) else {"message": {"content": "An answer."}}
    chat_module.llm_service.generate_chat = generate
    client = TestClient(app, base_url="http://localhost")

    def head():
        return {"Authorization": f"Bearer {create_access_token({'sub': name})}"}
    data = {n: picture(t) if n.endswith(".png") else t.encode("utf-8") for n, t in L.items()}
    for n, b in data.items():
        r = client.post(f"/api/v1/documents/{ws_id}/upload", headers=head(), files={"file": (n, b)})
        print("upload", n, r.status_code, r.json().get("status"), flush=True)
    for _ in range(150):
        docs = client.get(f"/api/v1/documents/{ws_id}", headers=head()).json()
        docs = docs if isinstance(docs, list) else docs.get("documents") or docs
        if all(d.get("status") in ("ready", "completed", "indexed", "error", "failed") for d in docs):
            break
        time.sleep(2)
    print([(d.get("filename"), d.get("status"), d.get("error_message")) for d in docs], flush=True)
    with open(args.out, "a", encoding="utf-8") as out:
        for n in range(args.rounds):
            for lang in args.lang.split(","):
                for q, text in Q[lang].items():
                    if args.only and q not in args.only.split(","):
                        continue
                    for way in args.ways.split(","):
                        if way == "file" and q not in FILE:
                            continue
                        del prompts[:]
                        start = time.time()
                        if way == "file":
                            r = client.post("/api/v1/chat/file-question", headers=head(), files={"file": (FILE[q], data[FILE[q]])},
                                            data={"question": text, "model": args.model, "language": lang})
                            shown, sources = r.text, None
                        else:
                            r = client.post("/api/v1/chat/", headers=head(), json={"workspace_id": ws_id, "message": text, "stream": True, "model": args.model, "language": lang})
                            db = SessionLocal()
                            last = (db.query(models.Message).join(models.Chat).filter(models.Chat.workspace_id == ws_id).order_by(models.Message.id.desc()).first())
                            shown, sources = (last.content, last.sources) if last and last.role == "assistant" else (r.text, None)
                            db.close()
                        if r.status_code != 200:
                            print(f"{q} {lang} {way}: {r.status_code} {r.text[:300]}", flush=True)
                        days = [line[:300] for line in "\n".join(prompts[-1:]).splitlines() if re.search("tag\\b|tags\\b|Mittwoch|Thursday|Mondays|\u0634\u0646\u0628\u0647|\u062c\u0645\u0639\u0647", line)]
                        row = {"round": n + 1, "name": q, "lang": lang, "way": way, "status": r.status_code, "answer": shown, "prompt_lines": days if n == 0 else [],
                               "sources": sources if n == 0 else None, "unverified": (json.loads(sources or "{}") or {}).get("unverified_quotes") if sources else None,
                               "prompt": len("".join(prompts[-1:])), "seconds": round(time.time() - start, 1)}
                        out.write(json.dumps(row, ensure_ascii=False) + "\n")
                        out.flush()
                        print(f"{n + 1} {q} {lang} {way} {row['seconds']}s: {shown!r}", flush=True)


if __name__ == "__main__":
    main()
