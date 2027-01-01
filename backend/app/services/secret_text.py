"""Text that holds a password, a PIN, a one-time code (TAN), a card number or a bank account number (IBAN).

The app asks before such a message is sent in the chat (frontend/src/utils/secretGuard.js has the same rules; both are
tested with backend/tests/fixtures/secret_texts.json). The engine makes sure such text never becomes memory: a message
that holds one is not read for memory suggestions, a fact that holds one is not suggested, "Remember this" refuses it,
and "Look into earlier chats" never quotes it.

Numbers are found by their check digits (Luhn for cards, mod 97 for IBANs), so they do not depend on words. Codes and
passwords need a word for them right before them in one of the app's languages. Fewer false alarms count more than a
miss: a year, a date, an amount, a postcode or a phone number is not a secret.

STARKLLM_SECRET_GUARD=off turns the engine's part off.
"""
import os
import re
import unicodedata


def enabled() -> bool:
    return os.environ.get("STARKLLM_SECRET_GUARD", "on").strip().lower() != "off"


_DIGITS = str.maketrans({**{0x660 + i: str(i) for i in range(10)}, **{0x6f0 + i: str(i) for i in range(10)}})


def _digits(text: str) -> str:
    return unicodedata.normalize("NFKC", str(text or "")).translate(_DIGITS)


def _luhn(n: str) -> bool:
    total = 0
    for k, c in enumerate(reversed(n)):
        d = int(c)
        if k % 2:
            d = d * 2 - 9 if d > 4 else d * 2
        total += d
    return total % 10 == 0


def _iban(s: str) -> bool:
    rest = 0
    for c in s[4:] + s[:4]:
        for d in (c if c.isdigit() else str(ord(c) - 55)):
            rest = (rest * 10 + int(d)) % 97
    return rest == 1


_CARD = re.compile(r"(?<!\d)\d(?:[ -]?\d){12,18}(?!\d)")
_IBAN = re.compile(r"(?<![A-Z0-9])[A-Z]{2}\d{2}(?: ?[A-Z0-9]){11,30}")


def secret_number(text: str) -> str:
    """'card', 'account' or ''."""
    s = _digits(text)
    for m in _CARD.finditer(s):
        n = re.sub(r"\D", "", m.group())
        if len(n) == 13 and n[:3] in ("978", "979"):
            continue                                    # a book number
        if n[0] in "23456" and _luhn(n):
            return "card"
    for m in _IBAN.finditer(s.upper()):
        n = m.group().replace(" ", "")
        for k in range(15, min(34, len(n)) + 1):
            if _iban(n[:k]):
                return "account"
    return ""


# words for a code that is a number (a PIN, a TAN, a one-time code, the three digits on a card)
_CODE_LATIN = (r"pin|pins|pin[- ]?code|pincode|pin[- ]?nummer|pin[- ]?number|tan|m-?tan|sms-?tan|push-?tan|tan[- ]?nummer|otp|"
               r"cvv|cvc|cvv2|puk|passcode|one[- ]time (?:pass)?code|verification code|security code|sms code|"
               r"geheimzahl|best\u00e4tigungscode|sicherheitscode|einmalcode|code pin|code de v\u00e9rification|"
               r"code de s\u00e9curit\u00e9|code secret|c\u00f3digo de verificaci\u00f3n|c\u00f3digo de seguridad|"
               r"c\u00f3digo pin|codice di verifica|codice di sicurezza|codice pin|c\u00f3digo de seguran\u00e7a|"
               r"c\u00f3digo de verifica\u00e7\u00e3o|senha|do\u011frulama kodu|g\u00fcvenlik kodu|onay kodu|\u015fifre(?:m|n|niz|miz|si)?|"
               r"password|passwort|kennwort|contrase\u00f1a|clave|mot de passe|parola|"
               r"\u043f\u0438\u043d-\u043a\u043e\u0434|\u043f\u0438\u043d\u043a\u043e\u0434|\u043f\u0438\u043d \u043a\u043e\u0434|\u043f\u0438\u043d|\u043a\u043e\u0434 \u043f\u043e\u0434\u0442\u0432\u0435\u0440\u0436\u0434\u0435\u043d\u0438\u044f|\u043e\u0434\u043d\u043e\u0440\u0430\u0437\u043e\u0432\u044b\u0439 \u043a\u043e\u0434|\u0441\u043c\u0441-\u043a\u043e\u0434|\u043a\u043e\u0434 \u0438\u0437 \u0441\u043c\u0441|\u043f\u0430\u0440\u043e\u043b\u044c|kode verifikasi|kode otp|kode keamanan|kata sandi|sandi")   # ru, id
_CODE_OTHER = (r"\u9a8c\u8bc1\u7801|\u52a8\u6001\u7801|\u6821\u9a8c\u7801|\u5bc6\u7801|\u53e3\u4ee4|"           # zh
               r"\u6697\u8a3c\u756a\u53f7|\u8a8d\u8a3c\u30b3\u30fc\u30c9|\u78ba\u8a8d\u30b3\u30fc\u30c9|"           # ja
               r"\u30d1\u30b9\u30ef\u30fc\u30c9|\u30ef\u30f3\u30bf\u30a4\u30e0\u30d1\u30b9\u30ef\u30fc\u30c9|"
               r"\u0631\u0645\u0632 \u0627\u0644\u062a\u062d\u0642\u0642|\u0631\u0645\u0632 \u0627\u0644\u062a\u0623\u0643\u064a\u062f|"  # ar
               r"\u0627\u0644\u0631\u0645\u0632 \u0627\u0644\u0633\u0631\u064a|\u0627\u0644\u0631\u0642\u0645 \u0627\u0644\u0633\u0631\u064a|"
               r"\u0631\u0645\u0632 \u0627\u0644\u0645\u0631\u0648\u0631|\u0643\u0644\u0645\u0629 \u0627\u0644\u0645\u0631\u0648\u0631|"
               r"\u0643\u0644\u0645\u0629 \u0627\u0644\u0633\u0631|"
               r"\u0631\u0645\u0632 \u0639\u0628\u0648\u0631|\u0631\u0645\u0632 \u062f\u0648\u0645|\u0631\u0645\u0632 \u067e\u0648\u06cc\u0627|"  # fa
               r"\u0631\u0645\u0632 \u06a9\u0627\u0631\u062a|\u06a9\u062f \u062a\u0627\u06cc\u06cc\u062f|\u06a9\u062f \u062a\u0623\u06cc\u06cc\u062f|"
               r"\u06af\u0630\u0631\u0648\u0627\u0698\u0647|"
               r"\u092a\u093f\u0928|\u0913\u091f\u0940\u092a\u0940|\u092a\u093e\u0938\u0935\u0930\u094d\u0921|\u0938\u0924\u094d\u092f\u093e\u092a\u0928 \u0915\u094b\u0921")   # hi
_CODE = re.compile(r"(?:(?<![^\W\d_])(?:" + _CODE_LATIN + r")(?![^\W\d_])|" + _CODE_OTHER + r")"
                   r"[^\d\n]{0,25}?(?<!\d)(\d(?:[ -]?\d){3,7})(?!\d|[.,/:]\d)", re.IGNORECASE)
# the three or four digits on the back of a card
_CARD_CODE = re.compile(r"(?<![^\W\d_])(?:cvv2?|cvc2?|security code|sicherheitscode|kartenpr\u00fcfnummer|code de s\u00e9curit\u00e9|"
                        r"c\u00f3digo de seguridad|c\u00f3digo de seguran\u00e7a|codice di sicurezza|g\u00fcvenlik kodu)(?![^\W\d_])"
                        r"[^\d\n]{0,15}?(?<!\d)\d{3,4}(?!\d|[.,/:]\d)", re.IGNORECASE)
_YEAR = re.compile(r"^(?:19|20)\d\d$")

# words for a password, then "is" or ":" and the password itself
_PASSWORD_WORD = (r"password|passwort|kennwort|mot de passe|contrase\u00f1a|clave|senha|parola d.ordine|\u015fifre|parola|"
                  r"\u5bc6\u7801|\u30d1\u30b9\u30ef\u30fc\u30c9|\u0643\u0644\u0645\u0629 \u0627\u0644\u0645\u0631\u0648\u0631|"
                  r"\u0643\u0644\u0645\u0629 \u0627\u0644\u0633\u0631|\u0631\u0645\u0632 \u0639\u0628\u0648\u0631|\u06af\u0630\u0631\u0648\u0627\u0698\u0647|"
                  r"\u043f\u0430\u0440\u043e\u043b\u044c|kata sandi|sandi|\u092a\u093e\u0938\u0935\u0930\u094d\u0921")
_PASSWORD = re.compile(r"(?:" + _PASSWORD_WORD + r")\s*([:=\uff1a]|\s(?:is|ist|lautet|est|es|\u00e8|\u00e9|e|\u00e9 o|"
                       r"\u662f|\u306f|\u0647\u064a|\u0647\u06cc|\u0627\u0633\u062a|adalah|saya adalah)\s|[\u662f\u306f])\s*(\S{4,})", re.IGNORECASE)


def _strong(token: str, after_colon: bool) -> bool:
    """A password-like word: with a digit or a sign, or after ':' / '=' with at least 6 characters."""
    t = token.strip(".,;!?\"'()[]")
    if len(t) < 4:
        return False
    if re.search(r"\d", t) or re.search(r"[^\w]", t):
        return True
    return after_colon and len(t) >= 6


def kind(text: str) -> str:
    """'card', 'account', 'code', 'password' or '' (nothing secret, or the guard is off)."""
    if not enabled() or not text:
        return ""
    found = secret_number(text)
    if found:
        return found
    s = _digits(text)
    for m in _CODE.finditer(s):
        number = re.sub(r"\D", "", m.group(1))
        if not _YEAR.match(number):
            return "code"
    if _CARD_CODE.search(s):
        return "code"
    for m in _PASSWORD.finditer(s):
        if _strong(m.group(2), m.group(1) in (":", "=", "\uff1a")):
            return "password"
    return ""


def looks_secret(text: str) -> bool:
    return bool(kind(text))
