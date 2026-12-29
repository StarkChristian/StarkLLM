import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { languageList, languageName, pickLanguage, localeFor, formatMoney, formatDay, directionOf, applyLanguage, SOURCE_LANGUAGE, gregorianDay, gregorianLocale, ownCalendar, CALENDARS, calendarLocale } from '../src/i18n/locales.js';

const flat = (s) => s.replace(/[  ]/g, ' ');
const I18N = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src', 'i18n');
const FILES = fs.readdirSync(I18N).filter((f) => /^[a-z]{2,3}(-[A-Za-z]+)?\.json$/.test(f)).map((f) => f.replace('.json', ''));

test('English is first (most speakers) and the other languages are named by the browser, in English and in themselves', () => {
  const list = languageList(['de']);
  assert.deepEqual(list.map((l) => l.code), ['en', 'de']);
  assert.equal(list[0].name, 'English');
  assert.equal(list[1].name, 'German');
  assert.equal(list[1].nativeName, 'Deutsch');
  assert.equal(list[1].dir, 'ltr');
});

test('the languages are offered by their total number of speakers, largest first (owner, 2 Dec 2026)', () => {
  const codes = (list) => languageList(list).map((l) => l.code);
  assert.deepEqual(codes(FILES), ['en', 'zh', 'hi', 'es', 'ar', 'fr', 'pt', 'ru', 'id', 'de', 'ja', 'tr', 'fa', 'it', 'uk']);
  assert.deepEqual(codes(['it', 'fa', 'de', 'zh']), ['en', 'zh', 'de', 'fa', 'it'], 'whatever the order of the files');
  // a language without a figure yet comes after the others, by its English name
  assert.deepEqual(codes(['sv', 'it', 'nl']), ['en', 'it', 'nl', 'sv']);
});

test('every file in src/i18n is a language the list can name, and English needs no file', () => {
  assert.ok(FILES.includes('de') && FILES.includes('fr'));
  assert.ok(!FILES.includes(SOURCE_LANGUAGE));
  for (const l of languageList(FILES)) assert.notEqual(l.name, l.code, `${l.code} has no name: is the file name a language code?`);
});

test('right-to-left languages are marked, so a translation file for one works without code changes', () => {
  assert.equal(languageList(['ar', 'fa', 'he']).find((l) => l.code === 'fa').dir, 'rtl');
});

test('the saved choice wins, else the first system language we have, else English', () => {
  const codes = ['en', 'de'];
  assert.equal(pickLanguage('de', ['en-US'], codes), 'de');
  assert.equal(pickLanguage('xx', ['de-AT'], codes), 'de');
  assert.equal(pickLanguage(null, ['de-AT', 'en'], codes), 'de');
  assert.equal(pickLanguage(null, ['fr-FR', 'de'], codes), 'de');
  assert.equal(pickLanguage(null, ['fr-FR'], codes), 'en');
  assert.equal(pickLanguage(null, ['tr', 'ja'], codes), 'en');
  assert.equal(pickLanguage(null, [], codes), 'en');
  assert.equal(pickLanguage(null, undefined, codes), 'en');
  assert.equal(pickLanguage(null, ['fr-FR'], ['en', 'de', 'fr']), 'fr');
});

test('dates and numbers follow the region of the system when it speaks the UI language', () => {
  assert.equal(localeFor('en', ['en-US']), 'en-US');
  assert.equal(localeFor('en', ['en-AU', 'de']), 'en-AU');
  assert.equal(localeFor('en', ['de-DE']), 'en-GB');
  assert.equal(localeFor('en', []), 'en-GB');
  assert.equal(localeFor('de', ['de-AT']), 'de-AT');
  assert.equal(localeFor('de', ['en-US']), 'de');
  assert.equal(localeFor('de', ['de']), 'de');
});

test('a day is written the way the locale writes it, whatever the time zone of the PC', () => {
  assert.equal(formatDay('2026-12-15', 'en-GB'), '15/12/2026');
  assert.equal(formatDay('2026-12-15', 'en-US'), '12/15/2026');
  assert.equal(formatDay('2026-12-15', 'de-DE'), '15.12.2026');
  assert.equal(formatDay('2026-12-15', 'fr-FR'), '15/12/2026');
  assert.equal(formatDay('2026-12-15', 'tr-TR'), '15.12.2026');
  assert.equal(formatDay('2026-12-15', 'en-US', { dateStyle: 'long' }), 'December 15, 2026');
  assert.equal(formatDay('', 'en-GB'), '');
  assert.equal(formatDay('not a date', 'en-GB'), '');
});

test('money is written with the separators of the locale and the symbol of its currency', () => {
  assert.equal(flat(formatMoney(1234.56, 'USD', 'en-US')), '$1,234.56');
  assert.equal(flat(formatMoney(1234.56, 'USD', 'de-DE')), '1.234,56 $');
  assert.equal(flat(formatMoney(1234.56, 'EUR', 'de-DE')), '1.234,56 €');
  assert.equal(flat(formatMoney(1234.56, 'EUR', 'fr-FR')), '1 234,56 €');
  assert.equal(flat(formatMoney(1234.56, 'GBP', 'en-GB')), '£1,234.56');
  assert.equal(flat(formatMoney(1234.5, 'CHF', 'de-CH')).replace('’', "'"), "CHF 1'234.50");
  assert.equal(flat(formatMoney(1234.56, 'TRY', 'tr-TR')), '₺1.234,56');
  assert.equal(flat(formatMoney(5, 'USD', 'en-US', 0)), '$5');
  assert.equal(formatMoney(5, 'not a currency', 'en-US'), '5.00 not a currency');
});

test('a language can be named in the interface language (Settings > Language, second line)', () => {
  assert.equal(languageName('fr', 'de'), 'Französisch');
  assert.equal(languageName('de', 'de'), 'Deutsch');
  assert.equal(languageName('pt', 'pt'), 'português (Brasil)'); // the texts are Brazilian Portuguese, and the name says so
  assert.match(languageName('pt', 'en'), /Brazil/);
  assert.equal(languageName('de', 'en'), 'German');
});

test('French is offered and named in French', () => {
  const fr = languageList(FILES).find((l) => l.code === 'fr');
  assert.equal(fr.name, 'French');
  assert.equal(fr.nativeName, 'français');
});

// ── Arabic, Persian, Chinese and Japanese (option 14) ──

test('the app has Arabic, Persian, Chinese and Japanese, each with the same texts as German', () => {
  const de = JSON.parse(fs.readFileSync(path.join(I18N, 'de.json'), 'utf8'));
  const placeholders = (s) => (s.match(/\{\w+\}/g) || []).sort().join();
  for (const code of ['ar', 'fa', 'zh', 'ja']) {
    assert.ok(FILES.includes(code), `${code}.json is missing`);
    const dict = JSON.parse(fs.readFileSync(path.join(I18N, `${code}.json`), 'utf8'));
    assert.deepEqual(Object.keys(dict).sort(), Object.keys(de).sort(), `${code}: other texts than German`);
    for (const [k, v] of Object.entries(dict)) {
      assert.ok(v.trim(), `${code}: empty translation of ${k}`);
      assert.equal(placeholders(v), placeholders(k), `${code}: placeholders differ in ${k}`);
    }
  }
});

test('Persian uses Persian letters, not the Arabic forms of ye and kaf', () => {
  const fa = JSON.parse(fs.readFileSync(path.join(I18N, 'fa.json'), 'utf8'));
  const arabicForms = Object.values(fa).filter((v) => /[يك]/.test(v));
  assert.deepEqual(arabicForms, []);
});

test('Arabic and Persian are right to left, Chinese and Japanese left to right, named in their own script', () => {
  const list = languageList(['ar', 'fa', 'zh', 'ja']);
  const by = Object.fromEntries(list.map((l) => [l.code, l]));
  assert.equal(by.ar.dir, 'rtl');
  assert.equal(by.fa.dir, 'rtl');
  assert.equal(by.zh.dir, 'ltr');
  assert.equal(by.ja.dir, 'ltr');
  assert.equal(by.ar.nativeName, 'العربية');
  assert.equal(by.fa.nativeName, 'فارسی');
  assert.equal(by.ja.nativeName, '日本語');
  assert.equal(directionOf('ar-EG'), 'rtl');
  assert.equal(directionOf('fa_IR'), 'rtl');
  assert.equal(directionOf('de'), 'ltr');
});

test('a right-to-left language sets dir="rtl" on the page, and going back to English sets it to ltr', () => {
  const doc = { documentElement: { lang: '', dir: '' } };
  applyLanguage(doc, 'ar');
  assert.deepEqual(doc.documentElement, { lang: 'ar', dir: 'rtl' });
  applyLanguage(doc, 'fa');
  assert.deepEqual(doc.documentElement, { lang: 'fa', dir: 'rtl' });
  applyLanguage(doc, 'ja');
  assert.deepEqual(doc.documentElement, { lang: 'ja', dir: 'ltr' });
  applyLanguage(doc, 'zh');
  assert.equal(doc.documentElement.dir, 'ltr');
  applyLanguage(doc, 'en');
  assert.deepEqual(doc.documentElement, { lang: 'en', dir: 'ltr' });
  applyLanguage(undefined, 'ar'); // no page (tests, workers): nothing happens
});

test('the system language picks Arabic, Persian, Chinese or Japanese', () => {
  const codes = ['en', 'de', 'ar', 'fa', 'zh', 'ja'];
  assert.equal(pickLanguage(null, ['ar-SA'], codes), 'ar');
  assert.equal(pickLanguage(null, ['fa-IR', 'en'], codes), 'fa');
  assert.equal(pickLanguage(null, ['zh-CN'], codes), 'zh');
  assert.equal(pickLanguage(null, ['zh-Hans-CN'], codes), 'zh');
  assert.equal(pickLanguage(null, ['ja-JP'], codes), 'ja');
  assert.equal(pickLanguage('de', ['ja-JP'], codes), 'de'); // the choice in Settings wins
});

test('Persian dates are Solar Hijri, Arabic dates stay Gregorian, in the digits of the locale', () => {
  // owner's decision of 29 Nov 2026: the Persian UI writes "۸ آذر ۱۴۰۵"; Arabic letters and bills are Gregorian
  assert.equal(localeFor('fa', []), 'fa-u-ca-persian');
  assert.equal(localeFor('fa', ['fa-IR']), 'fa-IR-u-ca-persian');
  assert.equal(localeFor('ar', ['ar-SA']), 'ar-SA-u-ca-gregory');
  assert.equal(localeFor('ar', ['ar-SA-u-ca-islamic']), 'ar-SA-u-ca-islamic'); // a calendar the system names is kept
  assert.equal(localeFor('zh', ['zh-CN']), 'zh-CN');
  assert.equal(localeFor('ja', []), 'ja');
  const strip = (s) => s.replace(/[‎‏؜]/g, '');
  const fa = localeFor('fa', []);
  assert.equal(strip(formatDay('2026-12-15', fa)), '۱۴۰۵/۹/۲۴');
  assert.equal(formatDay('2026-11-29', fa, { day: 'numeric', month: 'long', year: 'numeric' }), '۸ آذر ۱۴۰۵');
  assert.equal(formatDay('2026-12-14', fa, { dateStyle: 'long' }), '۲۳ آذر ۱۴۰۵');
  assert.equal(formatDay('2027-03-21', fa, { dateStyle: 'long' }), '۱ فروردین ۱۴۰۶'); // Nowruz
  assert.equal(strip(formatDay('2026-12-15', localeFor('ar', ['ar-SA']))), '١٥/١٢/٢٠٢٦');
  assert.equal(formatDay('2026-12-15', 'ja', { dateStyle: 'long' }), '2026年12月15日');
  assert.equal(formatDay('2026-12-15', 'zh-CN', { dateStyle: 'long' }), '2026年12月15日');
  assert.equal(flat(strip(formatMoney(1234.56, 'EUR', localeFor('fa', [])))), '€۱٬۲۳۴٫۵۶');
  assert.equal(formatMoney(1234.56, 'JPY', 'ja', 0), '￥1,235');
});

test('a deadline from a letter shows the letter\'s Gregorian date next to the Solar Hijri one, and only in Persian', () => {
  const fa = localeFor('fa', []);
  assert.equal(gregorianLocale(fa), 'fa-u-ca-gregory');
  assert.equal(gregorianLocale('fa-IR'), 'fa-IR-u-ca-gregory');
  assert.equal(gregorianLocale('ar-SA-u-ca-islamic'), 'ar-SA-u-ca-gregory');
  assert.equal(ownCalendar(fa), true);
  for (const tag of [localeFor('ar', ['ar-SA']), 'en-GB', 'de', 'zh-CN', 'ja']) assert.equal(ownCalendar(tag), false, tag);
  assert.equal(gregorianDay('2026-12-14', fa), '۱۴ دسامبر ۲۰۲۶'); // "۲۳ آذر ۱۴۰۵" is shown, this next to it
  assert.equal(gregorianDay('2026-12-14', localeFor('ar', ['ar-SA'])), '');
  assert.equal(gregorianDay('2026-12-14', 'de'), '');
  assert.equal(gregorianDay('', fa), '');
  assert.equal(gregorianDay('2026-12-14', 'ar-SA-u-ca-islamic'), '١٤ ديسمبر ٢٠٢٦'); // a system calendar the user chose
});

test('dates of the UI go through the locale of the UI language, so the Persian calendar reaches every date', () => {
  // the components format dates with UI_LOCALE (utils/locale.js): deadlines, inbox, dashboard, chat, tax preview
  const src = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src', 'components');
  for (const name of ['Deadlines.jsx', 'Inbox.jsx', 'Dashboard.jsx', 'TaxPackDialog.jsx', 'ChatArea.jsx', 'Sidebar.jsx']) {
    const code = fs.readFileSync(path.join(src, name), 'utf8');
    assert.match(code, /UI_LOCALE/, name);
  }
  for (const name of ['Deadlines.jsx', 'Inbox.jsx', 'Dashboard.jsx']) {
    assert.match(fs.readFileSync(path.join(src, name), 'utf8'), /gregorian\(/, `${name} shows the letter's Gregorian date`);
  }
});

test('counts in the English UI use English separators, whatever the system language (1,901 not 1.901)', () => {
  assert.equal((1901).toLocaleString(localeFor('en', ['de-DE', 'en-US'])), '1,901');
  assert.equal((1901).toLocaleString(localeFor('de', ['de-DE'])), '1.901');
});

test('no component formats a number or a date in the system locale instead of the UI language', () => {
  const dir = new URL('../src/components/', import.meta.url);
  const bare = fs.readdirSync(dir).filter((f) => f.endsWith('.jsx'))
    .filter((f) => /\.toLocale(String|DateString|TimeString)\(\)/.test(fs.readFileSync(new URL(f, dir), 'utf8')));
  assert.deepEqual(bare, []);
});

test('the user can choose the calendar: a Persian interface with Gregorian dates, and the other way round', () => {
  assert.deepEqual(CALENDARS, ['auto', 'gregory', 'persian', 'islamic-umalqura']);
  const day = (locale) => formatDay('2026-11-30', locale, { day: 'numeric', month: 'long', year: 'numeric' });
  assert.equal(localeFor('fa', [], 'auto'), localeFor('fa', []));
  assert.equal(localeFor('fa', [], 'gregory'), 'fa-u-ca-gregory');
  assert.match(day(localeFor('fa', [], 'gregory')), /\u06f2\u06f0\u06f2\u06f6/); // 2026 in Persian digits
  assert.match(day(localeFor('fa', [], 'auto')), /\u06f1\u06f4\u06f0\u06f5/); // 1405
  assert.equal(localeFor('de', ['de-AT'], 'persian'), 'de-AT-u-ca-persian');
  assert.match(day(localeFor('de', [], 'persian')), /1405/);
  assert.match(day(localeFor('ar', [], 'islamic-umalqura')), /144\d/);
  assert.equal(localeFor('de', [], 'mayan'), 'de'); // unknown: the language's own
});

test('a calendar the system names is replaced by the choice, also one of two parts', () => {
  assert.equal(calendarLocale('ar-SA-u-ca-islamic-umalqura', 'gregory'), 'ar-SA-u-ca-gregory');
  assert.equal(calendarLocale('fa-IR-u-nu-latn', 'persian'), 'fa-IR-u-nu-latn-ca-persian');
  assert.equal(gregorianDay('2026-12-14', localeFor('fa', [], 'gregory')), ''); // no second date beside a Gregorian one
  assert.notEqual(gregorianDay('2026-12-14', localeFor('de', [], 'persian')), '');
});

test('English comes first, and Arabic and Persian stand where their number of speakers puts them', () => {
  const codes = languageList(['ar', 'de', 'es', 'fa', 'fr', 'it', 'ja', 'tr', 'zh']).map((l) => l.code);
  assert.equal(codes[0], 'en');
  assert.deepEqual(codes, ['en', 'zh', 'es', 'ar', 'fr', 'de', 'ja', 'tr', 'fa', 'it']);
  assert.equal(codes.length, 10);
});
