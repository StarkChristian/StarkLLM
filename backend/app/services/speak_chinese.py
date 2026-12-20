"""Piper for a Chinese voice: the same program as for the other languages, with another way to find out how a character
is read. Piper itself uses a model of 113 MB for that (g2pW), with libraries the engine does not have; pypinyin is a
word list of less than 1 MB.

Run as a file of its own by voice_service, with Piper's arguments: the engine's `app` package is not needed, and not
always found, by the Python that speaks.
"""
import os
import re
import sys

PAUSES = "\u3002\uff1f\uff01.?!"           # a sentence ends here
_SENTENCE = re.compile(f"[^{PAUSES}\n]*[{PAUSES}]?")


def syllables(sentence):
    """One entry per character: "ni3", or None for a sign that is not Chinese. Like g2pW: "v" for the u with two dots."""
    from pypinyin import Style, lazy_pinyin
    found = lazy_pinyin(sentence, style=Style.TONE3, neutral_tone_with_five=True, errors=lambda other: [None] * len(other))
    return [re.sub(r"^([jqx])u", r"\1v", s) if s else None for s in found]


def phonemizer(base):
    """Piper's class for Chinese, with `syllables` in the place of its model."""
    from piper_tts.phonemize_chinese import PHONEME_TO_ID, _split_initial_final_tone
    from unicode_rbnf import RbnfEngine

    class Chinese(base):
        def __init__(self, model_dir):      # no model, so nothing is fetched either
            self.number_engine = RbnfEngine.for_language("zh")

        def phonemize(self, text):
            out = []
            for sentence in filter(str.strip, _SENTENCE.findall(re.sub('[\u201c\u201d"]', "", text))):
                sentence = self._numbers_to_words(sentence)
                phonemes = []
                for syllable, sign in zip(syllables(sentence), sentence):
                    if syllable is None:
                        phonemes += [sign] if sign in PHONEME_TO_ID else []
                        continue
                    initial, final, tone = _split_initial_final_tone(syllable)
                    phonemes += [initial or "\u00d8", final, tone] if final else []
                if phonemes:
                    out.append(phonemes)
            return out
    return Chinese


def main():
    os.environ["ORT_DISABLE_TELEMETRY"] = "1"
    here = os.path.dirname(os.path.abspath(__file__))
    sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != here]   # the files beside this one are not for Piper
    import onnxruntime
    onnxruntime.disable_telemetry_events()
    from piper_tts import phonemize_chinese
    phonemize_chinese.ChinesePhonemizer = phonemizer(phonemize_chinese.ChinesePhonemizer)
    from piper_tts.__main__ import main as piper
    piper()


if __name__ == "__main__":
    main()
