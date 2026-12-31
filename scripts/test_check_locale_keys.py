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
        # a text left in English in a language with its own script; names and shortcuts may stay
        write(root / "loc" / "ru.json", json.dumps({"Desktop": "Desktop", "GitHub": "GitHub", "Save": "Сохранить"}))
        write(root / "loc" / "de.json", json.dumps({"Desktop": "Desktop", "GitHub": "GitHub", "Save": "Speichern"}))
        assert check.english_left_gaps(root / "loc") == [("loc/ru.json", "still English: Desktop")]
        # the approved word for the computer; a computer voice may stay コンピューター in Japanese
        write(root / "pc" / "ja.json", json.dumps({"On this computer": "\u3053\u306e\u30b3\u30f3\u30d4\u30e5\u30fc\u30bf\u30fc\u3067",
                                                   "Computer voice": "\u30b3\u30f3\u30d4\u30e5\u30fc\u30bf\u30fc\u97f3\u58f0"}))
        write(root / "pc" / "ar.json", json.dumps({"On this computer": "\u0639\u0644\u0649 \u0647\u0630\u0627 \u0627\u0644\u062d\u0627\u0633\u0648\u0628"}))
        write(root / "pc" / "zh.json", json.dumps({"On this computer": "\u5728\u8fd9\u53f0\u7535\u8111\u4e0a"}))
        assert check.computer_word_gaps(root / "pc") == [("pc/ar.json", "other word for computer: On this computer"),
                                                         ("pc/ja.json", "other word for computer: On this computer")]
        write(root / "help" / "ar" / "chat.md", "a\n\u0639\u0644\u0649 \u062d\u0627\u0633\u0648\u0628\u0643\n")
        assert check.help_computer_word_gaps(root / "help") == [("help/ar/chat.md", "other word for computer in line 2")]
        (root / "help" / "ar" / "chat.md").unlink()
        (root / "help" / "ar").rmdir()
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
