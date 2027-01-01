"""TinyASR with the real library and real packs (2.11, docs/tinyasr.md), on GitHub's machine only
(.github/workflows/tinyasr.yml): the backend tests use a fake library and need no network; this checks what they
cannot.

1. Three packs are fetched by services/speech_packs.py itself (pinned revision, size and SHA-256 checked).
2. FLEURS recordings (Google, CC BY 4.0, a pinned revision) in German, English and Persian, with a second of
   quiet room before the speech as a microphone gives it, go through services/speech_engine.listen as a dictation
   does: the language is found among two of the user's languages, TinyASR writes, whisper is never loaded.
3. The same English recordings in room noise 5 dB below the speech: the room reading says "noisy" (below 15 dB).

Fails when a word error rate is above LIMIT, a language is found wrong more than once, or whisper was loaded.

    python -m tools.check_tinyasr --clips 4
"""
import argparse
import io
import re
import sys
import unicodedata
import wave

import numpy as np

from tools import measure_speech_models as msm

RATE = 16000
FLEURS_AT = "https://huggingface.co/datasets/google/fleurs/resolve/70bb2e84b976b7e960aa89f1c648e09c59f894dd/data/"
CHECKED = {"de": ["de", "en"], "en": ["en", "de"], "fa": ["fa", "en"]}   # language -> the user's languages
LIMIT = {"de": 15.0, "en": 15.0, "fa": 15.0}     # measured 5.8 / 7.5 / 5.3 % on 12 recordings each
PACKS = ("fr-de", "en-es-it-pt", "fa")


def words(text):
    text = unicodedata.normalize("NFKC", text).lower().replace("\u200c", " ")
    return re.sub(r"[^\w\s]", " ", text).split()


def errors(ref, hyp):
    a, b = words(ref), words(hyp)
    row = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        prev, row[0] = row[0], i
        for j in range(1, len(b) + 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (a[i - 1] != b[j - 1]))
    return row[len(b)], len(a)


def as_wav(sound):
    pcm = (np.clip(sound, -1, 1) * 32767).astype("<i2").tobytes()
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm)
    return out.getvalue()


def with_room(sound, db, seed):
    """A second of room before the speech; the room 5 dB below the speech when db is given, else very quiet."""
    rng = np.random.default_rng(seed)
    lead = int(1.0 * RATE)
    whole = np.concatenate([np.zeros(lead, dtype=np.float32), sound])
    noise = rng.normal(0, 1, len(whole)).astype(np.float32)
    level = np.sqrt(np.mean(sound ** 2)) / 10 ** ((db if db is not None else 45) / 20)
    return whole + noise * level


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--clips", type=int, default=4)
    a = p.parse_args()
    if sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
    from app.services import speech_engine, speech_models, speech_packs, tinyasr
    from app.services.voice_service import voice_service
    assert tinyasr.available(), f"the library did not load from {tinyasr.library_path()}"
    for pack in PACKS:
        speech_packs.download(pack)
        assert speech_packs.here(pack), pack
    print("packs:", ", ".join(PACKS), "fetched and checked", flush=True)
    msm.FLEURS = FLEURS_AT
    msm.LANGUAGES.update({"de": "de_de", "en": "en_us", "fa": "fa_ir"})
    failed, rows = [], []
    for language, mine in CHECKED.items():
        assert speech_engine.pick("auto", mine) == speech_engine.ENGINE, language
        wrong, e_all, w_all = 0, 0, 0
        for i, (sound, text) in enumerate(msm.recordings_of(language, a.clips)):
            got = speech_engine.listen(as_wav(with_room(sound, None, i)), mine)
            e, w = errors(text, got["text"])
            e_all, w_all = e_all + e, w_all + w
            wrong += got["language"] != language
            assert got["engine"] == speech_engine.ENGINE, got
            print(f"{language} {i}: {got['language']} {got['noise_db']} dB, {e}/{w}: {got['text'][:80]}", flush=True)
            if language == "en":
                noisy = speech_engine.listen(as_wav(with_room(sound, 5, i)), mine)
                print(f"en {i} in noise: {noisy['noise_db']} dB, engine {noisy['engine']}", flush=True)
                if noisy["noise_db"] is None or noisy["noise_db"] >= speech_engine.FALLBACK_DB:
                    failed.append(f"en {i}: room 5 dB below the speech read as {noisy['noise_db']} dB")
        rate = round(100 * e_all / max(1, w_all), 1)
        rows.append(f"| {language} | {rate} % | {wrong} |")
        if rate > LIMIT[language]:
            failed.append(f"{language}: {rate} % word errors, more than {LIMIT[language]} %")
        if wrong > 1:
            failed.append(f"{language}: the language was found wrong {wrong} times")
    if speech_models._loaded or voice_service._model is not None:
        failed.append("whisper was loaded although every pack was here")
    print("\n| language | word errors | language found wrong |\n|---|---|---|\n" + "\n".join(rows))
    if failed:
        print("\nFAILED:\n- " + "\n- ".join(failed))
        sys.exit(1)
    print("\nall checks passed")


if __name__ == "__main__":
    main()
