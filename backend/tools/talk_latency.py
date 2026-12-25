"""How long Talk mode takes on this PC, stage by stage (docs/design/live-voice.md, section 7): text to speech of a first
sentence, speech to text of a short question with every Whisper model that is already here, and optionally the first
words of the chat model that is loaded in Ollama. For the test PCs; never downloads anything: a model or voice that is
not here is reported as missing.

    cd backend && python -m tools.talk_latency --languages de,en,ar,fa,tr,zh --out talk-latency.json
    cd backend && python -m tools.talk_latency --ollama http://127.0.0.1:11434 --chat-model qwen3:8b

The engine of the Windows app has its own Python: run it with that one, from the app's backend folder.
"""
import argparse
import json
import os
import platform
import statistics
import sys
import tempfile
import time

QUESTIONS = {      # a question of about five seconds, as a user would ask it (Arabic script written as escapes)
    "en": "Can you tell me by when I have to answer the letter from the tax office?",
    "de": "Kannst du mir sagen, bis wann ich auf den Brief vom Finanzamt antworten muss?",
    "fr": "Peux-tu me dire avant quelle date je dois répondre à la lettre des impôts ?",
    "es": "¿Puedes decirme hasta cuándo tengo que contestar la carta de Hacienda?",
    "it": "Puoi dirmi entro quando devo rispondere alla lettera dell'Agenzia delle Entrate?",
    "tr": "Vergi dairesinden gelen mektuba ne zamana kadar cevap vermem gerektiğini söyler misin?",
    "ar": "\u0647\u0644 \u064a\u0645\u0643\u0646\u0643 \u0623\u0646 \u062a\u062e\u0628\u0631\u0646\u064a \u0645\u062a\u0649 \u064a\u062c\u0628 \u0623\u0646 \u0623\u0631\u062f \u0639\u0644\u0649 \u0631\u0633\u0627\u0644\u0629 \u0645\u0643\u062a\u0628 \u0627\u0644\u0636\u0631\u0627\u0626\u0628\u061f",
    "fa": "\u0645\u06cc\u200c\u062a\u0648\u0627\u0646\u06cc \u0628\u0647 \u0645\u0646 \u0628\u06af\u0648\u06cc\u06cc \u062a\u0627 \u06a9\u06cc \u0628\u0627\u06cc\u062f \u0628\u0647 \u0646\u0627\u0645\u0647\u0654 \u0627\u062f\u0627\u0631\u0647\u0654 \u0645\u0627\u0644\u06cc\u0627\u062a \u062c\u0648\u0627\u0628 \u0628\u062f\u0647\u0645\u061f",
    "zh": "\u4f60\u80fd\u544a\u8bc9\u6211\uff0c\u6211\u5fc5\u987b\u5728\u4ec0\u4e48\u65f6\u5019\u4e4b\u524d\u56de\u590d\u7a0e\u52a1\u5c40\u7684\u6765\u4fe1\u5417\uff1f",
}


def _seconds(work, repeat):
    times = []
    for _ in range(repeat):
        start = time.perf_counter()
        work()
        times.append(time.perf_counter() - start)
    return round(statistics.median(times), 3)


def speak(language, folder, repeat):
    """{"voice", "seconds", "wav"} for the question read by the voice of the language, or {"missing": "voice"}."""
    from app.services import voice_service
    voice = voice_service.voice_for_language(language)
    if not voice:
        return {"missing": "voice"}
    wav = os.path.join(folder, f"{language}.wav")
    seconds = _seconds(lambda: voice_service.voice_service.synthesize(QUESTIONS[language], wav, voice), repeat)
    return {"voice": voice, "seconds": seconds, "wav": wav}


def hear(language, wav, repeat):
    """Seconds to write the question down again, per Whisper model that is here (loading not counted)."""
    from app.services import dictation, speech_models
    with open(wav, "rb") as f:
        data = f.read()
    out = {}
    for name in speech_models.CATALOG:
        if not speech_models.whisper_name(name) or not speech_models.here(name):
            out[name] = {"missing": "model"}
            continue
        model = speech_models.get(name)
        dictation.listen(data, [language], fixed=language, model=model)          # warm
        text = []
        seconds = _seconds(lambda: text.append(dictation.listen(data, [language], fixed=language, model=model)["text"]), repeat)
        out[name] = {"seconds": seconds, "text": text[-1]}
    return out


def first_words(url, model, language, repeat):
    """Seconds until Ollama gives the first words and the first sentence end, for the question as text."""
    import urllib.request
    body = json.dumps({"model": model, "prompt": QUESTIONS[language], "stream": True}).encode()
    firsts, sentences = [], []
    for _ in range(repeat):
        start = time.perf_counter()
        first = sentence = None
        request = urllib.request.Request(url.rstrip("/") + "/api/generate", data=body, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=300) as response:
            written = ""
            for line in response:
                piece = json.loads(line or b"{}").get("response", "")
                if piece and first is None:
                    first = time.perf_counter() - start
                written += piece
                if sentence is None and any(m in written for m in (". ", "? ", "! ", "\u3002", "\uff1f", "\u061f")):
                    sentence = time.perf_counter() - start
                    break
        firsts.append(first or 0.0)
        sentences.append(sentence or time.perf_counter() - start)
    return {"model": model, "first_words": round(statistics.median(firsts), 3), "first_sentence": round(statistics.median(sentences), 3)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--languages", default="de,en,ar,fa,tr,zh")
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--ollama", default="", help="address of Ollama on this PC, e.g. http://127.0.0.1:11434")
    parser.add_argument("--chat-model", default="", help="a model that is already installed in Ollama")
    parser.add_argument("--out", default="talk-latency.json")
    args = parser.parse_args(argv)
    if args.ollama and not args.ollama.startswith(("http://127.0.0.1", "http://localhost")):
        parser.error("--ollama must be on this PC")
    report = {"pc": {"system": platform.platform(), "processor": platform.processor(), "cores": os.cpu_count()}, "languages": {}}
    with tempfile.TemporaryDirectory() as folder:
        for language in [c.strip() for c in args.languages.split(",") if c.strip() in QUESTIONS]:
            entry = {"speak": speak(language, folder, args.repeat)}
            if "wav" in entry["speak"]:
                entry["hear"] = hear(language, entry["speak"].pop("wav"), args.repeat)
            if args.ollama and args.chat_model:
                entry["chat"] = first_words(args.ollama, args.chat_model, language, args.repeat)
            report["languages"][language] = entry
            print(language, json.dumps(entry, ensure_ascii=False))
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print("written:", args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
