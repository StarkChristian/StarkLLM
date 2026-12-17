// Web tasks and dates (MSI test of 16 Dec 2026, German, qwen3.6:27b on mock sites):
//  * the model did not know today's date and wrote "12.06.2026" for "Freitag" (today was 16.12.2026). The prompt now
//    says today's weekday, date, time and time zone, in the task's language and its usual way of writing a date,
//    computed when the task runs (todayLine);
//  * the wanted Friday was not free, and the model went on to the next week and clicked a slot there itself. The dates
//    a task asks for are known (taskDates); a click, a choice or a text with another date is not done, and the model is
//    told to ask the user (otherDate in webtask-core.js), until the user names that date in an answer.
// No Electron here. Arabic and Persian words are \u escapes (docs/RULES.md, R2).
const { fold } = require('./webtask-words');

// the task's language (task-language.js names) -> the locale for its dates
const LOCALES = { English: 'en-GB', German: 'de-DE', Spanish: 'es-ES', French: 'fr-FR', Italian: 'it-IT', Turkish: 'tr-TR', Arabic: 'ar', Persian: 'fa-IR', Chinese: 'zh-CN', Japanese: 'ja-JP' };
const localeOf = (language) => LOCALES[language] || 'en-GB';

const DAY_MS = 86400000;
// the calendar day of a moment in a time zone, as a number of days since 1970 (days are compared as numbers)
function dayIn(ms, timeZone) {
  const parts = {};
  for (const p of new Intl.DateTimeFormat('en-US', { timeZone, year: 'numeric', month: 'numeric', day: 'numeric' }).formatToParts(new Date(ms))) parts[p.type] = Number(p.value);
  return Math.floor(Date.UTC(parts.year, parts.month - 1, parts.day) / DAY_MS);
}
const iso = (day) => new Date(day * DAY_MS).toISOString().slice(0, 10);
const weekdayOf = (day) => new Date(day * DAY_MS).getUTCDay(); // 0 Sunday

function safeZone(timeZone) {
  try { new Intl.DateTimeFormat('en-US', { timeZone }); return timeZone; } catch { return 'UTC'; }
}
const localZone = () => safeZone(Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC');

// "Today is Mittwoch, 16.12.2026 (2026-12-16), 18:05, time zone Europe/Berlin." The weekday and the date in the task's
// language; the ISO date as well, because pages and calendars often write it so (and Persian dates are Solar Hijri).
function todayLine(language, ms = Date.now(), timeZone = localZone(), task = '') {
  const zone = safeZone(timeZone);
  const locale = localeOf(language);
  const at = new Date(ms);
  const date = new Intl.DateTimeFormat(locale, { timeZone: zone, weekday: 'long', year: 'numeric', month: '2-digit', day: '2-digit' }).format(at);
  const time = new Intl.DateTimeFormat(locale, { timeZone: zone, hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).format(at);
  // the next seven days, each with its weekday, so that "next Tuesday" needs no counting (MSI test: the week after it)
  const today = dayIn(ms, zone);
  const day = new Intl.DateTimeFormat(locale, { timeZone: 'UTC', weekday: 'long', year: 'numeric', month: '2-digit', day: '2-digit' });
  const next = Array.from({ length: 7 }, (_, k) => `${day.format(new Date((today + k + 1) * DAY_MS + DAY_MS / 2))} (${iso(today + k + 1)})`);
  const yesterday = `${day.format(new Date((today - 1) * DAY_MS + DAY_MS / 2))} (${iso(today - 1)})`;
  // "tonight" spans two dates (MSI test, W07: "the night 15/16 Dec" on the 16th)
  const named = taskDayLine(task, day, today);
  return `Today is ${date} (${iso(today)}), ${time}, time zone ${zone}. Yesterday was ${yesterday}; tomorrow is ${next[0]}; tonight is the night from ${iso(today)} to ${iso(today + 1)}. The next days: ${next.join('; ')}. Work out every date of the task from this list: "Friday", "next Friday" or "this Friday" is the first Friday in it, "tomorrow" the first day.${named ? ` ${named}` : ''}`;
}

// The weekday the task names, worked out (MSI round 6, en W01 on a Wednesday: "next Tuesday" was taken as 29.12 and the
// model went to "next week" at once, though Tuesday 22.12 was on the first page): "In this task: Tuesday = ...".
// "next", "this" and "on" a weekday are the first such day after today; "after next" ("übernächsten") a week later.
function taskDayLine(task, format, today) {
  const raw = digits(task);
  const t = fold(raw);
  const out = [];
  // "next week" without a weekday: the whole week, Monday to Sunday (MSI round 8, W03 went back and forth between weeks)
  const week = nextWeek(raw, today);
  if (week) out.push(`next week = ${format.format(new Date(week[0] * DAY_MS + DAY_MS / 2))} to ${format.format(new Date(week[6] * DAY_MS + DAY_MS / 2))} (${iso(week[0])} to ${iso(week[6])})`);
  for (let wd = 0; wd < 7; wd++) {
    if (!WEEKDAY_RE[wd].test(t) && !WEEKDAYS_CJK[wd].some((w) => raw.includes(w))) continue;
    const day = today + ((wd - weekdayOf(today) + 7) % 7 || 7) + (AFTER_NEXT.test(t) ? 7 : 0);
    out.push(`${WEEKDAYS[wd][0][0].toUpperCase()}${WEEKDAYS[wd][0].slice(1)} = ${format.format(new Date(day * DAY_MS + DAY_MS / 2))} (${iso(day)})`);
  }
  if (!out.length) return '';
  if (week) return `In this task: ${out[0]}. Stay in that week once you are there, and never go back to a week you already looked at.`;
  return `In this task: ${out.join('; ')}. That is the day the task means ("next", "this" and "on" a weekday mean the first such day after today). Look for it on the page you are on first: it may already be shown there. Go to another week only when the user names one.`;
}

// ── dates in a text ──
// weekday names, Sunday first (whole words; Chinese and Japanese anywhere)
const WEEKDAYS = [
  ['sunday', 'sonntag', 'domingo', 'dimanche', 'domenica', 'pazar', '\u0627\u0644\u0627\u062d\u062f', '\u064a\u0643\u0634\u0646\u0628\u0647', '\u064a\u0643 \u0634\u0646\u0628\u0647'],
  ['monday', 'montag', 'lunes', 'lundi', 'lunedi', 'lunedì', 'pazartesi', '\u0627\u0644\u0627\u062b\u0646\u064a\u0646', '\u062f\u0648\u0634\u0646\u0628\u0647'],
  ['tuesday', 'dienstag', 'martes', 'mardi', 'martedi', 'martedì', 'sali', 'salı', '\u0627\u0644\u062b\u0644\u0627\u062b\u0627\u0621', '\u0633\u0647 \u0634\u0646\u0628\u0647', '\u0633\u0647\u0634\u0646\u0628\u0647'],
  ['wednesday', 'mittwoch', 'miercoles', 'miércoles', 'mercredi', 'mercoledi', 'mercoledì', 'carsamba', 'çarşamba', '\u0627\u0644\u0627\u0631\u0628\u0639\u0627\u0621', '\u0686\u0647\u0627\u0631\u0634\u0646\u0628\u0647', '\u0686\u0647\u0627\u0631 \u0634\u0646\u0628\u0647'],
  ['thursday', 'donnerstag', 'jueves', 'jeudi', 'giovedi', 'giovedì', 'persembe', 'perşembe', '\u0627\u0644\u062e\u0645\u064a\u0633', '\u067e\u0646\u062c\u0634\u0646\u0628\u0647', '\u067e\u0646\u062c \u0634\u0646\u0628\u0647'],
  ['friday', 'freitag', 'viernes', 'vendredi', 'venerdi', 'venerdì', 'cuma', '\u0627\u0644\u062c\u0645\u0639\u0647', '\u062c\u0645\u0639\u0647'],
  ['saturday', 'samstag', 'sonnabend', 'sabado', 'sábado', 'samedi', 'sabato', 'cumartesi', '\u0627\u0644\u0633\u0628\u062a', '\u0634\u0646\u0628\u0647'],
];
const WEEKDAYS_CJK = [['星期日', '星期天', '周日', '週日', '日曜'], ['星期一', '周一', '週一', '月曜'], ['星期二', '周二', '週二', '火曜'], ['星期三', '周三', '週三', '水曜'], ['星期四', '周四', '週四', '木曜'], ['星期五', '周五', '週五', '金曜'], ['星期六', '周六', '週六', '土曜']];
const wordRe = (list) => new RegExp(`(?<![\\p{L}\\p{N}])(?:${list.map((w) => fold(w).replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|')})(?![\\p{L}\\p{N}])`, 'u');
const WEEKDAY_RE = WEEKDAYS.map(wordRe);
// Persian Saturday is also the end of Sunday to Wednesday ("\u0633\u0647\u200c\u0634\u0646\u0628\u0647" is Tuesday, not Saturday)
WEEKDAY_RE[6] = new RegExp(`(?<!(?:\u064a\u0643|\u062f\u0648|\u0633\u0647|\u0686\u0647\u0627\u0631|\u067e\u0646\u062c)[\\s\u200c]?)${WEEKDAY_RE[6].source}`, 'u');
// "next week" in the ten languages; with a weekday named too ("next week Tuesday") the weekday decides
const NEXT_WEEK = wordRe(['next week', 'nächste woche', 'nächsten woche', 'kommende woche', 'kommenden woche', 'próxima semana', 'proxima semana', 'semana que viene',
  'semaine prochaine', 'prossima settimana', 'settimana prossima', 'gelecek hafta', 'haftaya', '\u0627\u0644\u0623\u0633\u0628\u0648\u0639 \u0627\u0644\u0642\u0627\u062f\u0645',
  '\u0627\u0644\u0627\u0633\u0628\u0648\u0639 \u0627\u0644\u0642\u0627\u062f\u0645', '\u0647\u0641\u062a\u0647 \u0622\u06cc\u0646\u062f\u0647', '\u0647\u0641\u062a\u0647 \u0628\u0639\u062f']);
const NEXT_WEEK_CJK = ['下周', '下週', '下星期', '来週'];
function nextWeek(text, today) {
  const raw = digits(text);
  const t = fold(raw);
  if (!NEXT_WEEK.test(t) && !NEXT_WEEK_CJK.some((w) => raw.includes(w))) return null;
  if (WEEKDAY_RE.some((re) => re.test(t)) || WEEKDAYS_CJK.some((names) => names.some((w) => raw.includes(w)))) return null;
  const monday = today + ((8 - weekdayOf(today)) % 7 || 7);
  return Array.from({ length: 7 }, (_, k) => monday + k);
}
// "the Tuesday after next": a week after the first one (in the date guard and in taskDayLine)
const AFTER_NEXT = wordRe(['after next', 'übernächste', 'übernächsten', 'übernächster', 'übernächstes']);
const RELATIVE = [
  [0, wordRe(['today', 'tonight', 'heute', 'heute abend', 'hoy', "aujourd'hui", 'ce soir', 'oggi', 'stasera', 'bugün', 'bu akşam', '\u0627\u0644\u064a\u0648\u0645', '\u0627\u0645\u0631\u0648\u0632', '\u0627\u0645\u0634\u0628']), ['今天', '今日', '今晚', '今夜']],
  [1, wordRe(['tomorrow', 'morgen', 'mañana', 'demain', 'domani', 'yarın', 'yarin', '\u063a\u062f\u0627', '\u063a\u062f\u0627\u064b', '\u0641\u0631\u062f\u0627']), ['明天', '明日']],
  [2, wordRe(['day after tomorrow', 'übermorgen', 'pasado mañana', 'après-demain', 'dopodomani', 'öbür gün', '\u0628\u0639\u062f \u063a\u062f', '\u067e\u0633 \u0641\u0631\u062f\u0627']), ['后天', '後天', '明後日', 'あさって']],
];
const MONTHS = [
  ['january', 'jan', 'januar', 'jänner', 'enero', 'janvier', 'gennaio', 'ocak'], ['february', 'feb', 'februar', 'febrero', 'février', 'fevrier', 'febbraio', 'şubat', 'subat'],
  ['march', 'mar', 'märz', 'marz', 'marzo', 'mars', 'mart'], ['april', 'apr', 'abril', 'avril', 'aprile', 'nisan'], ['may', 'mai', 'mayo', 'maggio', 'mayıs', 'mayis'],
  ['june', 'jun', 'juni', 'junio', 'juin', 'giugno', 'haziran'], ['july', 'jul', 'juli', 'julio', 'juillet', 'luglio', 'temmuz'], ['august', 'aug', 'agosto', 'août', 'aout', 'ağustos', 'agustos'],
  ['september', 'sep', 'sept', 'septiembre', 'septembre', 'settembre', 'eylül', 'eylul'], ['october', 'oct', 'okt', 'oktober', 'octubre', 'octobre', 'ottobre', 'ekim'],
  ['november', 'nov', 'noviembre', 'novembre', 'kasım', 'kasim'], ['december', 'dec', 'dez', 'dezember', 'diciembre', 'décembre', 'decembre', 'dicembre', 'aralık', 'aralik'],
];
const MONTH_OF = new Map(MONTHS.flatMap((names, m) => names.map((n) => [fold(n), m])));
const MONTH_NAMES = [...MONTH_OF.keys()].sort((a, b) => b.length - a.length).join('|');
// 18.12.2026, 18.12., 18/12/2026, 2026-12-18, 18. Dezember (2026), 18 décembre, December 18, 12月18日, 2026年12月18日
// (a dotted date needs its last dot or a year: "3.5 stars" and "12.99" are none; a slashed one needs the year)
const NUMERIC = /(?<![\p{N}.,])(\d{1,2})\.(\d{1,2})\.(\d{4}|\d{2}(?!\d))?/gu;
const SLASHED = /(?<![\p{N}/])(\d{1,2})\/(\d{1,2})\/(\d{4}|\d{2})(?![\p{N}])/gu;
const ISO = /(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)/g;
const DAY_MONTH = new RegExp(`(?<![\\p{N}])(\\d{1,2})\\.?\\s*(?:de\\s+)?(${MONTH_NAMES})\\.?(?![\\p{L}])(?:\\s+(?:de\\s+)?(\\d{4}))?`, 'gu');
const MONTH_DAY = new RegExp(`(?<![\\p{L}])(${MONTH_NAMES})\\.?\\s+(\\d{1,2})(?:st|nd|rd|th)?(?![\\p{N}])(?:,?\\s+(\\d{4}))?`, 'gu');
const CJK_DATE = /(?:(\d{4})年)?(\d{1,2})月(\d{1,2})[日号號]/g;

const digits = (text) => String(text || '').replace(/[\u0660-\u0669]/g, (c) => String(c.charCodeAt(0) - 0x660)).replace(/[\u06f0-\u06f9]/g, (c) => String(c.charCodeAt(0) - 0x6f0));

// The year of a date without one: the next such day from today (a date just past means next year)
function dayOf(today, d, m, y) {
  if (!(m >= 0 && m < 12 && d >= 1 && d <= 31)) return null;
  const year = y ? (y < 100 ? 2000 + y : y) : new Date(today * DAY_MS).getUTCFullYear();
  let day = Math.floor(Date.UTC(year, m, d) / DAY_MS);
  if (new Date(day * DAY_MS).getUTCDate() !== d) return null;
  if (!y && day < today - 1) day = Math.floor(Date.UTC(year + 1, m, d) / DAY_MS);
  return day;
}

// The calendar dates a text names, as day numbers. With weekday names and "tomorrow" only when relative is true (a
// task); a slot on a page is judged by the dates it writes out. Persian/Arabic digits are read as digits.
function datesIn(text, today, { relative = false } = {}) {
  const raw = digits(text);
  const t = fold(raw);
  const out = new Set();
  const add = (day) => { if (day != null) out.add(day); };
  const used = [];
  for (const m of t.matchAll(ISO)) { add(dayOf(today, Number(m[3]), Number(m[2]) - 1, Number(m[1]))); used.push([m.index, m.index + m[0].length]); }
  const free = (m) => !used.some(([a, b]) => m.index < b && m.index + m[0].length > a);
  for (const m of t.matchAll(NUMERIC)) if (free(m)) add(dayOf(today, Number(m[1]), Number(m[2]) - 1, m[3] ? Number(m[3]) : 0));
  // day/month, and month/day as well when both can be a month (English pages write it so)
  for (const m of t.matchAll(SLASHED)) {
    add(dayOf(today, Number(m[1]), Number(m[2]) - 1, Number(m[3])));
    if (Number(m[1]) <= 12) add(dayOf(today, Number(m[2]), Number(m[1]) - 1, Number(m[3])));
  }
  for (const m of t.matchAll(DAY_MONTH)) add(dayOf(today, Number(m[1]), MONTH_OF.get(m[2]), m[3] ? Number(m[3]) : 0));
  for (const m of t.matchAll(MONTH_DAY)) add(dayOf(today, Number(m[2]), MONTH_OF.get(m[1]), m[3] ? Number(m[3]) : 0));
  for (const m of t.matchAll(CJK_DATE)) add(dayOf(today, Number(m[3]), Number(m[2]) - 1, m[1] ? Number(m[1]) : 0));
  if (!relative) return [...out];
  for (const day of nextWeek(raw, today) || []) add(day);
  for (const [ahead, re, cjk] of RELATIVE) if (re.test(t) || cjk.some((w) => raw.includes(w))) add(today + ahead);
  for (let wd = 0; wd < 7; wd++) {
    if (!WEEKDAY_RE[wd].test(t) && !WEEKDAYS_CJK[wd].some((w) => raw.includes(w))) continue;
    const first = today + ((wd - weekdayOf(today) + 7) % 7) + (AFTER_NEXT.test(t) ? 7 : 0);
    add(first);
    // "next Tuesday" is the first Tuesday after today (the list of the next days in the prompt says so: MSI test, en/ar
    // took the week after); said on a Tuesday it can be today or in a week
    if (first === today) add(first + 7);
  }
  return [...out];
}


// Dates of a person in the task (MSI round 8, W03: "born 01.01.1980" in the patient data became the wanted date):
// a date right after a word for birth is no date of the task. -> the text without those dates
const BIRTH = new RegExp(`(?<![\\p{L}])(?:date of birth|birth date|birthdate|birthday|born|dob|d\\.o\\.b\\.|geburtsdatum|geburtstag|geboren|geb\\.|fecha de nacimiento|nacido|nacida|nacimiento|date de naissance|n\u00e9e|n\u00e9|naissance|data di nascita|nato|nata|nascita|do\u011fum tarihi|do\u011fum|\u0648\u0644\u062f|\u0648\u0644\u062f\u062a|\u062a\u0627\u0631\u064a\u062e \u0627\u0644\u0645\u064a\u0644\u0627\u062f|\u0627\u0644\u0645\u064a\u0644\u0627\u062f|\u062a\u0627\u0631\u06cc\u062e \u062a\u0648\u0644\u062f|\u0645\u062a\u0648\u0644\u062f|\u062a\u0648\u0644\u062f|\u51fa\u751f\u65e5\u671f|\u51fa\u751f|\u751f\u65e5|\u751f\u5e74\u6708\u65e5|\u8a95\u751f\u65e5)(?![\\p{L}])[^\\n\\d]{0,25}(?:\\d{4}[./-]\\d{1,2}[./-]\\d{1,2}|\\d{1,2}[./-]\\d{1,2}[./-]\\d{2,4}|\\d{1,2}\\.?\\s*\\p{L}+\\.?,?\\s*\\d{4}|\\p{L}+\\s+\\d{1,2},?\\s+\\d{4}|\\d{4}\u5e74\\d{1,2}\u6708\\d{1,2}\u65e5?)`, 'giu');
const withoutBirthDates = (text) => digits(text).replace(BIRTH, ' ');
// The dates a task asks for (with the user's answers in the chat): [] when it names none. Never a day before today (a
// date of the past is data, not the wanted day), never a date of birth
const taskDates = (texts, today) => [...new Set(texts.flatMap((x) => datesIn(withoutBirthDates(x), today, { relative: true })))].filter((d) => d >= today);

// A text with a date (the label of a slot, a value typed into a field) that is none of the wanted ones: the first such
// date as YYYY-MM-DD, else ''. A text with one of the wanted dates is fine, also when it shows others too.
function otherDate(text, wanted, today) {
  if (!wanted.length) return '';
  let days = datesIn(text, today);
  if (!days.length) days = shortDates(text, today);
  if (!days.length) days = weekdaysIn(text, today, wanted);
  if (!days.length || days.some((d) => wanted.includes(d))) return '';
  return iso(days[0]);
}

// On a slot or a calendar cell: "30.12" or "30/12" without a year (one part with two digits, no price or decimal
// around it), and a weekday name alone ("Wed", "Mittwoch"): that weekday as one of the wanted days, else the next one
const SHORT = /(?<![\p{N}.,/€$£])(\d{1,2})[./](\d{1,2})(?![\p{N}]|[.,/]\d|\s?[€$£%])/gu;
function shortDates(text, today) {
  const out = [];
  for (const m of fold(digits(text)).matchAll(SHORT)) {
    if (m[1].length < 2 && m[2].length < 2) continue;
    const day = dayOf(today, Number(m[1]), Number(m[2]) - 1, 0);
    if (day != null) out.push(day);
  }
  return out;
}
// short names of a calendar cell (only there: "Sun" or "Mi" in a task is no date): English, and German with a dot, alone or before a number
const SHORT_WD = [['sun'], ['mon'], ['tue', 'tues'], ['wed'], ['thu', 'thur', 'thurs'], ['fri'], ['sat']].map((names, wd) =>
  new RegExp(`(?<![\\p{L}])(?:${names.join('|')})\\.?(?![\\p{L}])|^\\s*${['so', 'mo', 'di', 'mi', 'do', 'fr', 'sa'][wd]}(?:\\.|\\s*$|\\s+\\d)|(?<![\\p{L}])${['so', 'mo', 'di', 'mi', 'do', 'fr', 'sa'][wd]}\\.(?![\\p{L}])`, 'u'));
function weekdaysIn(text, today, wanted) {
  const raw = digits(text);
  const t = fold(raw);
  const out = [];
  for (let wd = 0; wd < 7; wd++) {
    if (!WEEKDAY_RE[wd].test(t) && !SHORT_WD[wd].test(t) && !WEEKDAYS_CJK[wd].some((w) => raw.includes(w))) continue;
    out.push(wanted.find((d) => weekdayOf(d) === wd) ?? today + ((wd - weekdayOf(today) + 7) % 7));
  }
  return out;
}

// What to put into an <input type=date|time|datetime-local|month> (MSI test, W04: typed text does not reach such a field,
// and the model typed the date again and again): its own format, from what the model wanted to type. '' when unclear.
const TIME = /(?<!\d)(\d{1,2})(?:[:.h](\d{2}))?\s*(uhr|h|am|pm|a\.m\.|p\.m\.|時)?(?!\d)/iu;
function timeOf(text) {
  const t = String(text || '').replace(/\d{4}-\d{2}-\d{2}|\d{1,2}[./]\d{1,2}[./]\d{2,4}|\d{1,2}\.\d{1,2}\./g, ' ');
  const m = TIME.exec(t);
  if (!m || (!m[2] && !m[3])) return '';
  let h = Number(m[1]);
  if (/p/i.test(m[3] || '') && h < 12) h += 12;
  if (/a/i.test(m[3] || '') && h === 12) h = 0;
  return h < 24 && Number(m[2] || 0) < 60 ? `${String(h).padStart(2, '0')}:${m[2] || '00'}` : '';
}
function fieldValue(kind, text, today) {
  const day = datesIn(text, today, { relative: true })[0];
  const d = day == null ? '' : iso(day);
  if (kind === 'date') return d;
  if (kind === 'month') return d.slice(0, 7);
  if (kind === 'time') return timeOf(text);
  if (kind === 'datetime-local') return d && timeOf(text) ? `${d}T${timeOf(text)}` : '';
  return '';
}

// The dates a user's answer chooses (MSI test, third round: "Then Friday at 18:00, please." to a question that listed
// "Fr 25.12. 18:00" was refused, the Friday of the answer was taken as the 18th). An answer with a date of its own is
// enough; an answer with a weekday takes the question's dates on that weekday; any other "yes" the question's dates.
// The option of a question that the answer picks (MSI round 8: "Then Friday at 18:00, please." to "18:00 or 21:15 on
// Friday 18.12"; "Die habe ich nicht" picks none): 'YYYY-MM-DD HH:MM', the day or the time alone, or ''.
function chosenOption(question, answer, today) {
  const time = timeOf(answer);
  // "18:00", "21.15 Uhr", "18 Uhr", "6 pm" (round 10: a question in whole hours offered no time)
  const times = [...String(question || '').replace(/\d{1,2}\.\d{1,2}\.(\d{2,4})?/g, ' ').matchAll(/(?<!\d)\d{1,2}(?:[:.]\d{2}(?!\d)(?:\s*(?:uhr|h))?|\s*(?:uhr|h|am|pm|a\.m\.|p\.m\.)(?![\p{L}]))/giu)].map((m) => timeOf(m[0])).filter(Boolean);
  let asked = [...new Set([...datesIn(question, today), ...shortDates(question, today)])];
  // options by weekday only ("Friday 18:00, Saturday 19:00"): those days
  if (!asked.length) asked = weekdaysIn(question, today, []);
  const named = datesIn(answer, today, { relative: true });
  const day = asked.find((d) => named.includes(d)) ?? asked.find((d) => named.some((n) => weekdayOf(n) === weekdayOf(d)));
  const timeOk = Boolean(time && times.includes(time));
  if (!timeOk && day == null) return '';
  return [day != null ? iso(day) : '', timeOk ? time : ''].filter(Boolean).join(' ');
}
function chosenDates(question, answer, today) {
  if (datesIn(answer, today).length || shortDates(answer, today).length) return [];
  const asked = [...new Set([...datesIn(question, today), ...shortDates(question, today)])];
  const named = datesIn(answer, today, { relative: true });
  if (!named.length) return asked.map(iso);
  return asked.filter((d) => named.some((n) => weekdayOf(n) === weekdayOf(d))).map(iso);
}

// A date the model types that the user wrote in another way ("1980-01-01" for "born 01.01.1980", MSI round 10): the
// user's own spelling, typed as the user gave it; '' when the user wrote no such date or wrote it the same way
const WRITTEN = /\d{4}[./-]\d{1,2}[./-]\d{1,2}|\d{1,2}[./-]\d{1,2}[./-]\d{2,4}|\d{4}\u5e74\d{1,2}\u6708\d{1,2}\u65e5?|\d{1,2}\.?\s*\p{L}+\.?,?\s*\d{4}/gu;
function givenDate(text, said, today) {
  const t = digits(text).trim();
  const days = t && t.length <= 24 ? datesIn(t, today) : [];
  if (days.length !== 1) return '';
  for (const m of digits(said).matchAll(WRITTEN)) if (m[0] !== t && datesIn(m[0], today).includes(days[0])) return m[0];
  return '';
}
// The form still holds another time or day than the option the user chose (MSI round 10, W04: "Neue Anfrage" kept
// 20:00 and sent it again): that old value, else ''
function staleChoice(option, values, today) {
  const [, day = '', time = ''] = /^(\d{4}-\d{2}-\d{2})?\s?(\d{2}:\d{2})?$/.exec(String(option || '')) || [];
  const times = values.filter((v) => /^\s*\d{1,2}[:.]\d{2}\s*(uhr|h)?\s*$/i.test(v));
  if (time && times.length && !times.some((v) => timeOf(v) === time)) return times[0].trim();
  const days = values.filter((v) => !times.includes(v) && datesIn(v, today).length);
  if (day && days.length && !days.some((v) => datesIn(v, today).map(iso).includes(day))) return days[0].trim();
  return '';
}

// The parts of a confirm card ("14:30 frei") with the day in front when none names one and the address has it
// ("?slot=2026-12-22T14:30", owner demo 17 Dec, D2): "Dienstag, 22.12.2026" in the task's language
function withDay(parts, url, language, today) {
  if (!parts.length || parts.some((p) => datesIn(p, today).length || shortDates(p, today).length || weekdaysIn(p, today, []).length)) return parts;
  let u = String(url || '');
  try { u = decodeURIComponent(u); } catch { /* as it is */ }
  const m = /(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)/.exec(u);
  if (!m) return parts;
  return [new Intl.DateTimeFormat(localeOf(language), { timeZone: 'UTC', weekday: 'long', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date(Date.UTC(+m[1], +m[2] - 1, +m[3], 12))), ...parts];
}

module.exports = { withDay, givenDate, staleChoice, withoutBirthDates, chosenOption, nextWeek, chosenDates, shortDates, fieldValue, todayLine, dayIn, datesIn, taskDates, otherDate, iso, localeOf, localZone };
