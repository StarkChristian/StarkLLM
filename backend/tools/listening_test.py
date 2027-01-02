"""The Persian and Arabic listening test of Talk mode (docs/design/live-voice.md, section 6). Runs on GitHub's machines
(.github/workflows/voices.yml, job "listening"), never on a user's PC.

    cd backend && python -m tools.listening_test kit --language fa --out listening
        every voice of the language that is here reads every sentence; Whisper writes them down again; wrong words are
        counted (results.json); sheet.html lets a native listener rate each sentence and saves the ratings as a file
    cd backend && python -m tools.listening_test score --results listening/fa/results.json ratings-1.json ratings-2.json
        the bar of the plan per voice: under 15 % wrong words, "understandable" 4 or more on average, no date or amount
        read wrongly

Sentences: 40 Persian (22 in voice_samples/listening.json and the 18 answers of tests/fixtures/spoken_fa) and 20 Arabic.
"""
import argparse
import html
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SENTENCES = os.path.join(HERE, "voice_samples", "listening.json")
ANSWERS_FA = os.path.join(os.path.dirname(HERE), "tests", "fixtures", "spoken_fa", "answers.json")
BAR = {"wrong": 0.15, "understandable": 4.0}
CAREFUL = ("date", "amount")    # a wrong reading of these kinds fails a voice at once
WHISPER = "large-v3-turbo"


def sentences(language):
    """[{"kind", "text"}] of the test, in a fixed order."""
    with open(SENTENCES, encoding="utf-8") as f:
        found = list(json.load(f)[language])
    if language == "fa":
        with open(ANSWERS_FA, encoding="utf-8") as f:
            found += [{"kind": "answer", "text": a["text"]} for a in json.load(f)]
    return found


def wrong_share(said, heard, language):
    """Wrong words of what the speech model heard, as a share of the words said."""
    from tools.measure_voices import distance, words
    a, b = words(said, language), words(heard, language)
    return distance(a, b) / max(1, len(a))


def fetch_voice(language):
    """The voice package of the language, also one that is not offered in the app yet (the test decides that)."""
    from app.core import pinned_download
    from app.services import voice_packages, voice_service
    package = voice_packages.PACKAGES[language]
    os.makedirs(voice_service.packages_dir(), exist_ok=True)
    for f in package["files"]:
        if not pinned_download.is_here(voice_packages._path(f), f):
            voice_packages._fetch_from_a_place(package, f, pinned_download.fetch, lambda n: None)
    return package["voice"]


def kit(language, out, voices=None, hear=None):
    """Read, write down again, count; write results.json and sheet.html into out/<language>. hear(wav, language) -> text
    (Whisper when not given)."""
    from app.services import voice_service
    folder = os.path.join(out, language)
    os.makedirs(folder, exist_ok=True)
    voices = voices or [v["id"] for v in voice_service.available_voices() if v["language"] == language]
    if hear is None:
        from faster_whisper import WhisperModel
        model = WhisperModel(WHISPER, device="cpu", compute_type="int8")

        def hear(wav, code):
            segments, _ = model.transcribe(wav, language=code, beam_size=5)
            return " ".join(s.text for s in segments).strip()
    items = sentences(language)
    results = {"language": language, "whisper": WHISPER, "voices": {}}
    for voice in voices:
        os.makedirs(os.path.join(folder, voice), exist_ok=True)
        rows = []
        for n, item in enumerate(items, 1):
            wav = os.path.join(folder, voice, f"{n:02d}.wav")
            voice_service.voice_service.synthesize(item["text"], wav, voice)
            heard = hear(wav, language)
            rows.append({"n": n, "kind": item["kind"], "heard": heard, "wrong": round(wrong_share(item["text"], heard, language), 3)})
        results["voices"][voice] = {"wrong": round(statistics.mean(r["wrong"] for r in rows), 3), "sentences": rows}
        print(voice, results["voices"][voice]["wrong"])
    with open(os.path.join(folder, "results.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=1)
    with open(os.path.join(folder, "sheet.html"), "w", encoding="utf-8") as f:
        f.write(sheet(language, items, list(results["voices"])))
    return results


def sheet(language, items, voices):
    """A page for one listener: every sentence with each voice, two ratings from 1 to 5 and a box for a wrong reading.
    "Save" writes the ratings into a file on the listener's computer; the page sends nothing anywhere."""
    rows = []
    for n, item in enumerate(items, 1):
        cells = []
        for v in voices:
            key = f"{v}|{n}"
            radios = "".join(
                f'<label><input type="radio" name="{html.escape(key)}|{what}" value="{k}">{k}</label>'
                for what in ("understandable", "pleasant") for k in range(1, 6))
            cells.append(
                f'<td><audio controls preload="none" src="{html.escape(v)}/{n:02d}.wav"></audio>'
                f'<div class="r">{radios}</div>'
                f'<input type="text" class="wrongly" data-key="{html.escape(key)}" placeholder="word read wrongly"></td>')
        rows.append(f'<tr><td>{n}</td><td dir="rtl" lang="{language}">{html.escape(item["text"])}</td>'
                    f'<td>{html.escape(item["kind"])}</td>{"".join(cells)}</tr>')
    head = "".join(f"<th>{html.escape(v)}</th>" for v in voices)
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Listening test: {language}</title>
<meta http-equiv="Content-Security-Policy" content="connect-src 'none'">
<style>body{{font-family:sans-serif;margin:16px}} table{{border-collapse:collapse}} td,th{{border:1px solid #999;padding:6px;vertical-align:top}}
.r label{{margin-inline-end:4px}} .r{{font-size:.9em}} td[dir=rtl]{{font-size:1.2em;max-width:28em}}</style></head><body>
<h1>Listening test: {language}</h1>
<p>For each sentence and voice: how easy is it to understand (1 = not at all, 5 = completely) and how pleasant (1 to 5)?
Write any word that was read wrongly (ezafe, numbers, dates, names). Then press Save and send the file.</p>
<p><label>Your name or initials: <input id="who"></label></p>
<table><tr><th>#</th><th>Sentence</th><th>Kind</th>{head}</tr>
{"".join(rows)}
</table>
<p><button id="save" type="button">Save</button></p>
<script>
document.getElementById('save').onclick = () => {{
  const out = {{ language: {json.dumps(language)}, listener: document.getElementById('who').value, ratings: {{}} }};
  for (const input of document.querySelectorAll('input[type=radio]:checked')) {{
    const [voice, n, what] = input.name.split('|');
    ((out.ratings[voice] ??= {{}})[n] ??= {{}})[what] = Number(input.value);
  }}
  for (const input of document.querySelectorAll('input.wrongly')) {{
    if (!input.value.trim()) continue;
    const [voice, n] = input.dataset.key.split('|');
    ((out.ratings[voice] ??= {{}})[n] ??= {{}}).wrongly = input.value.trim();
  }}
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([JSON.stringify(out, null, 1)], {{ type: 'application/json' }}));
  a.download = 'ratings-' + out.language + '-' + (out.listener || 'listener') + '.json';
  a.click();
}};
</script></body></html>
"""


def score(results, ratings):
    """Per voice: wrong words, average ratings, sentences of a careful kind read wrongly, and whether it passes the bar."""
    kinds = {}
    for voice, found in results["voices"].items():
        kinds[voice] = {str(r["n"]): r["kind"] for r in found["sentences"]}
    out = {}
    for voice, found in results["voices"].items():
        understandable, pleasant, careful = [], [], []
        for listener in ratings:
            for n, rating in (listener.get("ratings", {}).get(voice) or {}).items():
                if "understandable" in rating:
                    understandable.append(rating["understandable"])
                if "pleasant" in rating:
                    pleasant.append(rating["pleasant"])
                if rating.get("wrongly") and any(k in kinds[voice].get(str(n), "") for k in CAREFUL):
                    careful.append(int(n))
        mean = (lambda xs: round(statistics.mean(xs), 2) if xs else None)
        u = mean(understandable)
        out[voice] = {"wrong": found["wrong"], "understandable": u, "pleasant": mean(pleasant),
                      "careful_read_wrongly": sorted(set(careful)), "listeners": len(ratings),
                      "passes": found["wrong"] < BAR["wrong"] and u is not None and u >= BAR["understandable"] and not careful}
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="what", required=True)
    k = sub.add_parser("kit")
    k.add_argument("--language", choices=("fa", "ar"), required=True)
    k.add_argument("--out", default="listening")
    k.add_argument("--fetch", action="store_true", help="fetch the voice package of the language first (CI only)")
    s = sub.add_parser("score")
    s.add_argument("--results", required=True)
    s.add_argument("ratings", nargs="*")
    args = parser.parse_args(argv)
    if args.what == "kit":
        voices = [fetch_voice(args.language)] if args.fetch else None
        kit(args.language, args.out, voices)
    else:
        with open(args.results, encoding="utf-8") as f:
            results = json.load(f)
        ratings = []
        for path in args.ratings:
            with open(path, encoding="utf-8") as f:
                ratings.append(json.load(f))
        print(json.dumps(score(results, ratings), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
