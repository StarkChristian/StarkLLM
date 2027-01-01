// A message that holds a password, a PIN, a one-time code (TAN) or a card number: the message box asks before it is
// sent (components/InputBar.jsx). An IBAN is no secret (people ask about the one printed on a bill): it is found
// (secretNumber) but does not stop the message; only the engine keeps it out of memory. The same rules as the engine's
// backend/app/services/secret_text.py; both are tested with backend/tests/fixtures/secret_texts.json.
// Numbers by their check digits; codes and passwords only right after a word for them. A year, a date, an amount, a
// postcode or a phone number is not a secret: fewer false alarms count more than a miss.
// No imports: the tests run this file in Node.

const DIGITS = (s) => String(s || '').normalize('NFKC')
  .replace(/[\u0660-\u0669]/g, (c) => String(c.charCodeAt(0) - 0x660))
  .replace(/[\u06f0-\u06f9]/g, (c) => String(c.charCodeAt(0) - 0x6f0));

function luhn(n) {
  let sum = 0;
  for (let k = 0; k < n.length; k++) {
    let d = Number(n[n.length - 1 - k]);
    if (k % 2) { d *= 2; if (d > 9) d -= 9; }
    sum += d;
  }
  return sum % 10 === 0;
}

function iban(s) {
  let rest = 0;
  for (const c of s.slice(4) + s.slice(0, 4)) {
    const v = /\d/.test(c) ? c : String(c.charCodeAt(0) - 55);
    for (const d of v) rest = (rest * 10 + Number(d)) % 97;
  }
  return rest === 1;
}

// 'card', 'account' or ''
export function secretNumber(text) {
  const s = DIGITS(text);
  for (const m of s.matchAll(/(?<!\d)\d(?:[ -]?\d){12,18}(?!\d)/g)) {
    const n = m[0].replace(/\D/g, '');
    if (n.length === 13 && /^97[89]/.test(n)) continue; // a book number
    if (/^[2-6]/.test(n) && luhn(n)) return 'card';
  }
  for (const m of s.toUpperCase().matchAll(/(?<![A-Z0-9])[A-Z]{2}\d{2}(?: ?[A-Z0-9]){11,30}/g)) {
    const n = m[0].replace(/ /g, '');
    for (let k = 15; k <= Math.min(34, n.length); k++) if (iban(n.slice(0, k))) return 'account';
  }
  return '';
}

const CODE_LATIN = 'pin|pins|pin[- ]?code|pincode|pin[- ]?nummer|pin[- ]?number|tan|m-?tan|sms-?tan|push-?tan|tan[- ]?nummer|otp|'
  + 'cvv|cvc|cvv2|puk|passcode|one[- ]time (?:pass)?code|verification code|security code|sms code|'
  + 'geheimzahl|best\u00e4tigungscode|sicherheitscode|einmalcode|code pin|code de v\u00e9rification|'
  + 'code de s\u00e9curit\u00e9|code secret|c\u00f3digo de verificaci\u00f3n|c\u00f3digo de seguridad|'
  + 'c\u00f3digo pin|codice di verifica|codice di sicurezza|codice pin|c\u00f3digo de seguran\u00e7a|'
  + 'c\u00f3digo de verifica\u00e7\u00e3o|senha|do\u011frulama kodu|g\u00fcvenlik kodu|onay kodu|\u015fifre(?:m|n|niz|miz|si)?|'
  + 'password|passwort|kennwort|contrase\u00f1a|clave|mot de passe|parola|'
  + '\u043f\u0438\u043d-\u043a\u043e\u0434|\u043f\u0438\u043d\u043a\u043e\u0434|\u043f\u0438\u043d \u043a\u043e\u0434|\u043f\u0438\u043d|\u043a\u043e\u0434 \u043f\u043e\u0434\u0442\u0432\u0435\u0440\u0436\u0434\u0435\u043d\u0438\u044f|\u043e\u0434\u043d\u043e\u0440\u0430\u0437\u043e\u0432\u044b\u0439 \u043a\u043e\u0434|\u0441\u043c\u0441-\u043a\u043e\u0434|\u043a\u043e\u0434 \u0438\u0437 \u0441\u043c\u0441|\u043f\u0430\u0440\u043e\u043b\u044c|kode verifikasi|kode otp|kode keamanan|kata sandi|sandi';   // ru, id
const CODE_OTHER = '\u9a8c\u8bc1\u7801|\u52a8\u6001\u7801|\u6821\u9a8c\u7801|\u5bc6\u7801|\u53e3\u4ee4|'
  + '\u6697\u8a3c\u756a\u53f7|\u8a8d\u8a3c\u30b3\u30fc\u30c9|\u78ba\u8a8d\u30b3\u30fc\u30c9|'
  + '\u30d1\u30b9\u30ef\u30fc\u30c9|\u30ef\u30f3\u30bf\u30a4\u30e0\u30d1\u30b9\u30ef\u30fc\u30c9|'
  + '\u0631\u0645\u0632 \u0627\u0644\u062a\u062d\u0642\u0642|\u0631\u0645\u0632 \u0627\u0644\u062a\u0623\u0643\u064a\u062f|'
  + '\u0627\u0644\u0631\u0645\u0632 \u0627\u0644\u0633\u0631\u064a|\u0627\u0644\u0631\u0642\u0645 \u0627\u0644\u0633\u0631\u064a|'
  + '\u0631\u0645\u0632 \u0627\u0644\u0645\u0631\u0648\u0631|\u0643\u0644\u0645\u0629 \u0627\u0644\u0645\u0631\u0648\u0631|'
  + '\u0643\u0644\u0645\u0629 \u0627\u0644\u0633\u0631|'
  + '\u0631\u0645\u0632 \u0639\u0628\u0648\u0631|\u0631\u0645\u0632 \u062f\u0648\u0645|\u0631\u0645\u0632 \u067e\u0648\u06cc\u0627|'
  + '\u0631\u0645\u0632 \u06a9\u0627\u0631\u062a|\u06a9\u062f \u062a\u0627\u06cc\u06cc\u062f|\u06a9\u062f \u062a\u0623\u06cc\u06cc\u062f|'
  + '\u06af\u0630\u0631\u0648\u0627\u0698\u0647|'
  + '\u092a\u093f\u0928|\u0913\u091f\u0940\u092a\u0940|\u092a\u093e\u0938\u0935\u0930\u094d\u0921|\u0938\u0924\u094d\u092f\u093e\u092a\u0928 \u0915\u094b\u0921';   // hi
const CODE = new RegExp(`(?:(?<!\\p{L})(?:${CODE_LATIN})(?!\\p{L})|${CODE_OTHER})[^\\d\\n]{0,25}?(?<!\\d)(\\d(?:[ -]?\\d){3,7})(?!\\d|[.,/:]\\d)`, 'giu');
const CARD_CODE = new RegExp('(?<!\\p{L})(?:cvv2?|cvc2?|security code|sicherheitscode|kartenpr\u00fcfnummer|code de s\u00e9curit\u00e9|'
  + 'c\u00f3digo de seguridad|c\u00f3digo de seguran\u00e7a|codice di sicurezza|g\u00fcvenlik kodu)(?!\\p{L})'
  + '[^\\d\\n]{0,15}?(?<!\\d)\\d{3,4}(?!\\d|[.,/:]\\d)', 'iu');
const YEAR = /^(?:19|20)\d\d$/;
const PASSWORD_WORD = 'password|passwort|kennwort|mot de passe|contrase\u00f1a|clave|senha|parola d.ordine|\u015fifre|parola|'
  + '\u5bc6\u7801|\u30d1\u30b9\u30ef\u30fc\u30c9|\u0643\u0644\u0645\u0629 \u0627\u0644\u0645\u0631\u0648\u0631|'
  + '\u0643\u0644\u0645\u0629 \u0627\u0644\u0633\u0631|\u0631\u0645\u0632 \u0639\u0628\u0648\u0631|\u06af\u0630\u0631\u0648\u0627\u0698\u0647|'
  + '\u043f\u0430\u0440\u043e\u043b\u044c|kata sandi|sandi|\u092a\u093e\u0938\u0935\u0930\u094d\u0921';
const PASSWORD = new RegExp(`(?:${PASSWORD_WORD})\\s*([:=\uff1a]|\\s(?:is|ist|lautet|est|es|\u00e8|\u00e9|e|\u00e9 o|`
  + '\u662f|\u306f|\u0647\u064a|\u0647\u06cc|\u0627\u0633\u062a|adalah|saya adalah)\\s|[\u662f\u306f])\\s*(\\S{4,})', 'giu');

function strong(token, afterColon) {
  const t = token.replace(/^[.,;!?"'()[\]]+|[.,;!?"'()[\]]+$/g, '');
  if (t.length < 4) return false;
  if (/\d/.test(t) || /[^\p{L}\p{N}_]/u.test(t)) return true;
  return afterColon && t.length >= 6;
}

// 'card', 'code', 'password' or '' (nothing the message box asks about; an IBAN alone is '')
export function secretKind(text) {
  if (!text) return '';
  if (secretNumber(text) === 'card') return 'card';
  const s = DIGITS(text);
  for (const m of s.matchAll(CODE)) if (!YEAR.test(m[1].replace(/\D/g, ''))) return 'code';
  if (CARD_CODE.test(s)) return 'code';
  for (const m of s.matchAll(PASSWORD)) if (strong(m[2], [':', '=', '\uff1a'].includes(m[1]))) return 'password';
  return '';
}
