// Web tasks: what a page shows against what the model typed or says (MSI beta.3, 18 Dec 2026, W17, a flight search).
//  * notKept: the field shows another value than the text just typed into it ("Von wo?" still held "Maastricht" after
//    "Berlin"): the model is told what the field holds now;
//  * cheaperShown: the answer names a cheapest price (459) and a tab of the page named "Cheapest" shows a lower one (442).
// Which field wants a suggestion chosen, so that Enter is not pressed in it, is seen in the page (webtask-page.js, picks).
// No Electron here.
const { fold } = require('./webtask-words');
const { short } = require('./webtask-replies');
const { FIELD_ROLES } = require('./webtask-small');
const { NOTES } = require('./webtask-texts');
const { plainHost } = require('./webtask-rules');

const lettersOf = (s) => fold(s).replace(/[^\p{L}\p{N}]+/gu, '');
const numbersOf = (s) => (fold(s).match(/\p{N}+/gu) || []).map((x) => x.replace(/^0+(?=\p{N})/u, ''));
// the same value, perhaps written the page's way: "Berlin" / "Berlin BER", "18:00" / "18", "2026-12-20" / "Sun, 20 Dec"
function sameValue(typed, shows) {
  const a = lettersOf(typed);
  const b = lettersOf(shows);
  if (!a || !b || a.includes(b) || b.includes(a)) return true;
  const has = new Set(numbersOf(shows));
  return numbersOf(typed).some((x) => has.has(x));
}

// typed: { label, text, host } of the last step, or null -> the note to the model, else ''. An empty field says nothing (a
// chat or a search box empties itself); a value the model may not know (filled) is not named.
function notKept(typed, snap) {
  if (!typed) return '';
  let host = '';
  try { host = plainHost(new URL(snap.url).hostname); } catch { /* no web address */ }
  if (host !== typed.host) return '';
  const fields = snap.elements.filter((e) => e.role !== 'select' && FIELD_ROLES.has(e.role) && !e.kind && fold(e.label) === fold(typed.label));
  if (!fields.length || fields.some((e) => !e.value || sameValue(typed.text, e.value))) return '';
  return NOTES.notKept(short(typed.label, 60), short(typed.text, 40), short(fields[0].value, 40));
}

// on folded text (webtask-words.js)
const CHEAPEST = /cheapest|lowest|g\u00fcnstigst|billigst|niedrigst|m[a\u00e1]s (?:barat|econ[o\u00f3]mic)|moins ch[e\u00e8]r|pi[u\u00f9] economic|meno car[oia]|en (?:ucuz|d\u00fc\u015f\u00fck)|\u6700\u4fbf\u5b9c|\u6700\u4f4e|\u6700\u5b89|\u0627\u0631\u062e\u0635|\u0627\u0642\u0644 \u0633\u0639\u0631|\u0627\u0631\u0632\u0627\u0646 ?\u062a\u0631\u064a\u0646/u;
const CURRENCIES = [
  ['EUR', '\u20ac|eur(?:os?)?(?![a-z])|\u064a\u0648\u0631\u0648|\u06cc\u0648\u0631\u0648|\u6b27\u5143|\u30e6\u30fc\u30ed'],
  ['USD', '(?:us)?\\$|usd(?![a-z])|\u7f8e\u5143'],
  ['GBP', '\u00a3|gbp(?![a-z])'],
];
const AMOUNT = '\\d{1,3}(?:[.,\\u066c]\\d{3})+(?:[.,]\\d{2})?(?!\\d)|\\d+(?:[.,]\\d{1,2})?(?!\\d)';
const amount = (s) => {
  const cents = /[.,](\d{1,2})$/.exec(s);
  return Number((cents ? s.slice(0, cents.index) : s).replace(/\D/g, '')) + (cents ? Number(cents[1].padEnd(2, '0')) / 100 : 0);
};
const latinDigits = (s) => String(s || '').replace(/[\u0660-\u0669]/g, (c) => c.charCodeAt(0) - 0x660).replace(/[\u06f0-\u06f9]/g, (c) => c.charCodeAt(0) - 0x6f0);
// the prices of a text in one currency; none when a space stands before three digits ("1 234 €" or "LH 400 412 €"?)
function pricesIn(text, sign) {
  const t = latinDigits(text);
  if (/\d\s\d{3}(?!\d)/.test(t)) return [];
  return [...t.matchAll(new RegExp(`(?:${sign})\\s?(${AMOUNT})|(?<![\\d.,])(${AMOUNT})\\s?(?:${sign})`, 'giu'))].map((m) => amount(m[1] || m[2])).filter((x) => x > 0);
}

// Only a tab counts, whose name says "cheapest" and shows one price: an advertisement ("cheapest flights from 19 €") is
// a link or a text. The lowest price of the answer is compared, so an answer that names the tab's price too is fine.
function cheaperShown(answer, snap) {
  if (!snap || !CHEAPEST.test(fold(answer))) return '';
  for (const e of snap.elements || []) {
    const says = [e.label, ...(e.also || [])].join(' ');
    if (e.role !== 'tab' || !CHEAPEST.test(fold(says))) continue;
    for (const [, sign] of CURRENCIES) {
      const shown = [...new Set(pricesIn(says, sign))];
      const named = pricesIn(answer, sign);
      if (shown.length === 1 && named.length && Math.min(...named) > shown[0]) return NOTES.cheaper(short(says, 80), shown[0]);
    }
  }
  return '';
}

// The button that searches, pressed again: the form may miss something (MSI 18 Dec 2026, zh W17: "Suchen" of a round trip
// without a return date opened the calendar again, eight times). -> the note with the fields that are empty, or ''
const SEARCH_BUTTON = /^(?:search|find|suchen|finden|buscar|encontrar|rechercher|chercher|trouver|cerca|trova|cerca voli|ara|bul|\u641c\u7d22|\u67e5\u8be2|\u67e5\u8a62|\u641c\u5c0b|\u691c\u7d22|\u0628\u062d\u062b|\u0627\u0628\u062d\u062b|\u062c\u0633\u062a\u062c\u0648)$/u;
function stillEmpty(el, snap, pressed) {
  const label = fold(el.label);
  if (!SEARCH_BUTTON.test(label)) return '';
  const key = `${String(snap.url).split(/[?#]/)[0]} ${label}`;
  const again = pressed.has(key);
  pressed.add(key);
  if (!again) return '';
  const empty = snap.elements.filter((e) => ['textbox', 'combobox'].includes(e.role) && e.label && !e.value && !e.filled && !e.kind && !e.personal && !e.search);
  const names = [...new Set(empty.map((e) => short(e.label, 40)))].slice(0, 4);
  return names.length ? NOTES.stillEmpty(short(el.label, 40), names) : '';
}

// Text for something that takes none (MSI 18 Dec 2026, W17: after the calendar closed the numbers had moved, and "Berlin" was
// typed into the button "Explore destinations"). -> the note with the fields of the page now, or ''
const NO_FIELD = new Set(['button', 'link', 'tab', 'menuitem', 'option', 'checkbox', 'radio', 'switch']);
function notAField(el, snap) {
  if (!NO_FIELD.has(String(el.role || '').toLowerCase())) return '';
  const fields = snap.elements.filter((e) => FIELD_ROLES.has(e.role) && e.role !== 'select' && e.label && !e.kind).slice(0, 6);
  return NOTES.notAField(el.i, short(el.label, 60), el.role, fields.map((e) => `[${e.i}] "${short(e.label, 40)}"`));
}

module.exports = { notKept, sameValue, cheaperShown, stillEmpty, notAField };
