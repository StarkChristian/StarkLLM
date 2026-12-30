"""Tests of scripts/check-locale-keys.py on small made-up folders: each kind of gap is found, a complete set is not.

    python3 scripts/test_check_locale_keys.py
"""
import importlib.util
import json
import pathlib
import tempfile

spec = importlib.util.spec_from_file_location("check", pathlib.Path(__file__).with_name("check-locale-keys.py"))
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_all():
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        check.ROOT = root
        # JSON: pt lacks a key de has (the mail-import case)
        write(root / "i18n" / "de.json", json.dumps({"E-mail": "E-Mail", "Attachment of {name}": "Anhang von {name}"}))
        write(root / "i18n" / "pt.json", json.dumps({"E-mail": "E-mail"}))
        assert check.json_gaps(root / "i18n") == [("i18n/pt.json", "lacks Attachment of {name}")]
        write(root / "i18n" / "pt.json", json.dumps({"E-mail": "E-mail", "Attachment of {name}": "Anexo de {name}"}))
        assert check.json_gaps(root / "i18n") == []
        # feature parts: a language missing a key or a file, a part language without a shared file, a key kept twice
        assert check.part_gaps(root / "i18n") == []
        write(root / "i18n" / "parts" / "voice" / "de.json", json.dumps({"Talk": "Sprechen", "Stop": "Stopp"}))
        write(root / "i18n" / "parts" / "voice" / "pt.json", json.dumps({"Talk": "Falar"}))
        assert check.part_gaps(root / "i18n") == [("i18n/parts/voice/pt.json", "lacks Stop")]
        write(root / "i18n" / "parts" / "voice" / "pt.json", json.dumps({"Talk": "Falar", "Stop": "Parar"}))
        write(root / "i18n" / "parts" / "scan" / "de.json", json.dumps({"Scan": "Scannen", "E-mail": "E-Mail"}))
        write(root / "i18n" / "parts" / "scan" / "xx.json", json.dumps({"Scan": "?", "E-mail": "?"}))
        write(root / "i18n" / "parts" / "zoom" / "de.json", json.dumps({"Talk": "Reden"}))
        write(root / "i18n" / "parts" / "zoom" / "pt.json", json.dumps({"Talk": "Falar"}))
        assert check.part_gaps(root / "i18n") == [
            ("i18n/parts/scan/pt.json", "lacks E-mail"), ("i18n/parts/scan/pt.json", "lacks Scan"),
            ("i18n/parts/scan/xx.json", "language without i18n/xx.json"),
            ("i18n/parts/scan", "also in the shared files: E-mail"),
            ("i18n/parts/zoom", "also in i18n/parts/voice: Talk"),
        ]
        for name in ("scan", "zoom"):
            for f in (root / "i18n" / "parts" / name).iterdir():
                f.unlink()
        assert check.part_gaps(root / "i18n") == []
        # a key written twice in one file (a squash merge of two branches adding the same text), also in a part
        assert check.duplicate_gaps([root / "i18n"]) == []
        write(root / "i18n" / "ru.json", '{"E-mail": "Почта", "Save": "Сохранить", "E-mail": "Эл. почта"}')
        write(root / "i18n" / "parts" / "voice" / "ru.json", '{"Talk": "Говорить", "Talk": "Сказать"}')
        write(root / "mac.json", '{"Tray": {"en": "Menu bar", "en": "Menu"}}')
        assert check.duplicate_gaps([root / "i18n", root / "mac.json", root / "absent.json"]) == [
            ("i18n/parts/voice/ru.json", "has twice Talk"), ("i18n/ru.json", "has twice E-mail"), ("mac.json", "has twice en")]
        (root / "i18n" / "ru.json").unlink()
        (root / "i18n" / "parts" / "voice" / "ru.json").unlink()
        # one file, every language per entry
        write(root / "mac.json", json.dumps({"Tray": {"en": "Menu bar", "de": "Menüleiste"}}))
        assert check.per_text_gaps(root / "mac.json", ["en", "de", "pt"]) == [("mac.json", "lacks Tray [pt]")]
        # Android: app_name and translatable="false" are not asked for; the tablet folder is checked on its own
        res = root / "res"
        write(res / "values" / "strings.xml", '<resources><string name="app_name">S</string><string name="ok">OK</string>'
              '<plurals name="days"><item quantity="other">%d days</item></plurals><string name="url" translatable="false">x</string></resources>')
        write(res / "values-sw600dp" / "strings.xml", '<resources><string name="pc">device</string></resources>')
        write(res / "values-pt" / "strings.xml", '<resources><string name="ok">OK</string></resources>')
        write(res / "values-pt-sw600dp" / "strings.xml", '<resources></resources>')
        write(res / "values-pt-rPT" / "strings.xml", '<resources><string name="ok">OK</string></resources>')
        assert check.android_gaps(res) == [("res/values-pt/strings.xml", "lacks days"), ("res/values-pt-sw600dp/strings.xml", "lacks pc")]
        # help: an article missing, an article with fewer lines
        write(root / "help" / "en" / "chat.md", "a\nb\nc\n")
        write(root / "help" / "en" / "models.md", "a\n")
        write(root / "help" / "ru" / "chat.md", "a\nb\n")
        assert check.help_gaps(root / "help") == [("help/ru/chat.md", "2 lines, English has 3"), ("help/ru/models.md", "missing (English has it)")]


if __name__ == "__main__":
    test_all()
    print("ok")
