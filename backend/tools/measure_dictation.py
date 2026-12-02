"""Measures how well dictation finds the language (services/dictation.py), with what is on this machine: the speech
model "base" and the two built-in voices (German, English). Spoken by a synthetic voice, so the numbers are an upper
bound for real speech; no other language can be measured this way.

    cd backend && HF_HUB_OFFLINE=1 python -m tools.measure_dictation

Prints, per language, for long sentences and for their first two seconds: how often the language is right when the
model guesses among all its languages (as before), among the user's languages, with a history that favours the other
language, and for a user who named only the other language; then silence and noise, and a change of language.
"""
import io
import json
import os
import sys
import tempfile
import time
import wave

import numpy as np

from app.services import dictation as D
from app.services import voice_service as V

SENTENCES = {
    "de": [
        "Guten Tag, ich habe eine Frage zu meiner Rechnung vom dritten November.",
        "Wann muss ich die Nachzahlung an das Finanzamt überweisen?",
        "Bitte fasse mir den Brief der Krankenkasse in drei Sätzen zusammen.",
        "Welche Unterlagen brauche ich für die Steuererklärung in diesem Jahr?",
        "Schreibe eine höfliche Antwort an den Vermieter wegen der Heizung.",
        "Was steht im Vertrag über die Kündigungsfrist der Wohnung?",
        "Zeige mir alle Termine, die in der nächsten Woche fällig sind.",
        "Ist dieser Brief von der Bank echt oder ein Betrugsversuch?",
        "Wie hoch waren meine Stromkosten im letzten Jahr insgesamt?",
        "Erinnere mich bitte morgen früh an den Termin beim Zahnarzt.",
        "Suche das Schreiben der Versicherung zum Wasserschaden im Keller.",
        "Kannst du mir erklären, was dieser Absatz im Mietvertrag bedeutet?",
    ],
    "en": [
        "Good morning, I have a question about my electricity bill from last month.",
        "When do I have to pay the amount that the tax office is asking for?",
        "Please summarise the letter from my health insurance in three sentences.",
        "Which documents do I need for my tax return this year?",
        "Write a polite reply to the landlord about the broken heating.",
        "What does the contract say about the notice period for the flat?",
        "Show me all the deadlines that are due during the next week.",
        "Is this letter from the bank genuine or is it an attempt at fraud?",
        "How much did I spend on electricity in total over the last year?",
        "Please remind me tomorrow morning about the appointment at the dentist.",
        "Find the letter from the insurance company about the water damage.",
        "Can you explain what this paragraph in the rental agreement means?",
    ],
}
VOICES = {"de": "de_DE-thorsten-medium", "en": "en_US-mike-medium"}
OTHER = {"de": "en", "en": "de"}


def speak(text, voice):
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "s.wav")
        V.voice_service.synthesize(text, path, voice)
        from faster_whisper.audio import decode_audio
        return decode_audio(path, sampling_rate=D.RATE)


def wav(audio):
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(D.RATE)
        w.writeframes((np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes())
    return out.getvalue()


def main():
    model = V.voice_service.model
    rows, spoken = {}, {}
    for lang, sentences in SENTENCES.items():
        spoken[lang] = [speak(s, VOICES[lang]) for s in sentences]
    started = time.time()
    for lang in SENTENCES:
        for length in ("long", "2s"):
            r = {"n": 0, "all": 0, "mine2": 0, "mine4": 0, "history_against": 0, "only_other_named": 0, "seconds": 0.0,
                 "unsure": 0}
            for audio in spoken[lang]:
                clip = audio if length == "long" else audio[: 2 * D.RATE]
                secs = len(clip) / D.RATE
                _l, _p, probs = model.detect_language(audio=clip)
                r["n"] += 1
                r["seconds"] += secs
                r["all"] += D.choose(probs, [])["language"] == lang
                r["mine2"] += D.choose(probs, ["de", "en"])["language"] == lang
                four = D.choose(probs, ["fa", "ar", "de", "en"], speech_seconds=secs)
                r["mine4"] += four["language"] == lang
                r["unsure"] += bool(four["uncertain"])
                r["history_against"] += D.choose(probs, ["de", "en"], recent={OTHER[lang]: 100})["language"] == lang
                r["only_other_named"] += D.choose(probs, [OTHER[lang]], speech_seconds=secs)["language"] == lang
            r["seconds"] = round(r["seconds"] / r["n"], 1)
            rows[f"{lang} {length}"] = r
    rows["detect_seconds_per_clip"] = round((time.time() - started) / (4 * len(SENTENCES["de"])), 2)

    rng = np.random.default_rng(7)
    quiet = {"silence": np.zeros(4 * D.RATE, dtype=np.float32),
             "noise": rng.normal(0, 0.01, 4 * D.RATE).astype(np.float32),
             "loud noise": rng.normal(0, 0.1, 4 * D.RATE).astype(np.float32),
             "hum": (0.05 * np.sin(2 * np.pi * 50 * np.arange(4 * D.RATE) / D.RATE)).astype(np.float32)}
    rows["no speech"] = {}
    for name, audio in quiet.items():
        now = D.listen(wav(audio), ["de", "en"])
        segments, _ = model.transcribe(audio, beam_size=5, language=None)
        before = " ".join(s.text for s in segments).strip()
        rows["no speech"][name] = {"now": now["text"], "reason": now["reason"], "before": before}

    pause = np.zeros(int(1.2 * D.RATE), dtype=np.float32)
    mixed = np.concatenate([spoken["de"][0], pause, spoken["en"][1], pause, spoken["de"][2]])
    result = D.listen(wav(mixed), ["de", "en"])
    segments, info = model.transcribe(mixed, beam_size=5, language=None)
    rows["change of language (de, en, de)"] = {"now": [(p["language"], p["text"]) for p in result["parts"]] or result["text"],
                                               "before": [info.language, " ".join(s.text for s in segments).strip()]}
    # whole sentences through listen(): the text itself, with a history that favours the other language
    texts = {}
    for lang in SENTENCES:
        got = D.listen(wav(spoken[lang][0]), ["de", "en", "fa"], recent={OTHER[lang]: 100})
        short = D.listen(wav(spoken[lang][0][: 2 * D.RATE]), ["de", "en", "fa"])
        texts[lang] = {"long": [got["language"], got["text"]], "2s": [short["language"], short["text"], short["uncertain"]]}
    rows["texts"] = texts
    json.dump(rows, sys.stdout, ensure_ascii=False, indent=1)
    print()


if __name__ == "__main__":
    main()
