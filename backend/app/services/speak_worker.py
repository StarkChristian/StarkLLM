"""Piper kept running for one voice (piper_worker.py): the voice is loaded once, and every request after that only
speaks. Started by the engine with Piper's own arguments (--model, --noise-scale, ...; --chinese for a Chinese voice);
one request per line on stdin, one answer per line on stdout, both JSON:

    {"text": "...", "output": "/path/part.wav"}   ->   {"ok": true, "ms": 312}   or   {"error": "..."}

The first line it writes is {"ready": true, "ms": <load time>}. It ends when stdin closes, so it never outlives the
engine. Run as a file of its own through onnx_quiet.RUN_QUIET, like speak_chinese.py: the engine's `app` package is
not needed by the Python that speaks.
"""
import argparse
import json
import os
import sys
import time
import wave


def settings(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("--noise-scale", "--noise_scale", type=float)
    parser.add_argument("--noise-w-scale", "--noise_w_scale", type=float)
    parser.add_argument("--length-scale", "--length_scale", type=float)
    parser.add_argument("--chinese", action="store_true")
    return parser.parse_args(argv)


def lines(text):
    """As Piper's own program reads its input: line by line, empty lines left out."""
    return [line.strip() for line in text.splitlines() if line.strip()]


def speak(voice, config, text, output):
    """Like `piper --output_file`: every line of the text one after the other in one WAV file."""
    wav = wave.open(output, "wb")
    ready = False
    try:
        for line in lines(text):
            for chunk in voice.synthesize(line, config):
                if not ready:
                    wav.setframerate(chunk.sample_rate)
                    wav.setsampwidth(chunk.sample_width)
                    wav.setnchannels(chunk.sample_channels)
                    ready = True
                wav.writeframes(chunk.audio_int16_bytes)
    finally:
        if not ready:     # nothing said (or it failed first): still a valid, empty file
            wav.setframerate(voice.config.sample_rate)
            wav.setsampwidth(2)
            wav.setnchannels(1)
        wav.close()


def serve(voice, config, requests, answer):
    for line in requests:
        if not line.strip():
            continue
        started = time.perf_counter()
        try:
            request = json.loads(line)
            speak(voice, config, str(request["text"]), str(request["output"]))
            answer({"ok": True, "ms": round((time.perf_counter() - started) * 1000)})
        except Exception as error:      # this request fails; the voice stays loaded for the next one
            answer({"error": type(error).__name__})


def main():
    args = settings(sys.argv[1:])
    sys.stdin.reconfigure(encoding="utf-8")      # Windows would read the text in its own character set
    out = sys.stdout
    sys.stdout = sys.stderr                      # only answers on the answer line, whatever a library prints

    def answer(message):
        out.write(json.dumps(message) + "\n")
        out.flush()

    started = time.perf_counter()
    if args.chinese:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import speak_chinese
        from piper_tts import phonemize_chinese
        phonemize_chinese.ChinesePhonemizer = speak_chinese.phonemizer(phonemize_chinese.ChinesePhonemizer)
    from piper_tts import PiperVoice, SynthesisConfig
    voice = PiperVoice.load(args.model)
    config = SynthesisConfig(noise_scale=args.noise_scale, noise_w_scale=args.noise_w_scale, length_scale=args.length_scale)
    answer({"ready": True, "ms": round((time.perf_counter() - started) * 1000)})
    serve(voice, config, sys.stdin, answer)


if __name__ == "__main__":
    main()
