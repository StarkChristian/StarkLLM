// Scheduled web tasks (docs/roadmap-2026-12.md, R5): a saved web task runs by itself, daily or weekly at a time, to
// look something up (a price, a deadline, a timetable). No Electron here: the times and the rules are plain functions,
// tested in desktop/test/schedule-core.test.js; webtask-schedule.js runs them.
//
// Rules the user can rely on (enforced in code, not only asked of the model):
//  * looking only: every question of the task is answered "no" by itself, so a scheduled task never clicks "buy",
//    "book", "send" or the like, never opens a bank, health or government site it was not allowed on before, and
//    stops where a sign-in, a payment or a CAPTCHA would be needed. No terminal, no project folder;
//  * nothing it reads is sent anywhere: addresses only from the task and from links it saw, searches only with the words
//    of the task (webtask-rules.js), and it runs without the user's sign-ins unless the user ticked that for it;
//  * it runs only while StarkLLM runs and is online, one task at a time, never while the user's own task runs;
//  * a run that was missed (the PC was off) runs once at the next start, not once per missed day.

const DAY = 24 * 60 * 60 * 1000;
const MAX_SCHEDULES = 20;

// "08:30" -> [8, 30]; anything else -> null
function parseTime(s) {
  const m = String(s || '').match(/^([01]?\d|2[0-3]):([0-5]\d)$/);
  return m ? [Number(m[1]), Number(m[2])] : null;
}

// a rule: { every: 'day' | 'week', time: 'HH:MM', weekday?: 0..6 (0 = Sunday) } -> the rule, cleaned, or null
function cleanRule(rule) {
  if (!rule || (rule.every !== 'day' && rule.every !== 'week')) return null;
  const t = parseTime(rule.time);
  if (!t) return null;
  const out = { every: rule.every, time: `${String(t[0]).padStart(2, '0')}:${String(t[1]).padStart(2, '0')}` };
  if (rule.every === 'week') {
    const w = Number(rule.weekday);
    if (!Number.isInteger(w) || w < 0 || w > 6) return null;
    out.weekday = w;
  }
  return out;
}

// The first time of the rule after `after` (a Date), in the PC's local time: daylight saving changes keep the clock
// time (08:00 stays 08:00).
function nextRun(rule, after) {
  const r = cleanRule(rule);
  if (!r) return null;
  const [h, m] = parseTime(r.time);
  const d = new Date(after.getTime());
  d.setSeconds(0, 0);
  const candidate = new Date(d.getFullYear(), d.getMonth(), d.getDate(), h, m, 0, 0);
  for (let k = 0; k < 9; k++) {
    const c = new Date(candidate.getFullYear(), candidate.getMonth(), candidate.getDate() + k, h, m, 0, 0);
    if (c.getTime() <= after.getTime()) continue;
    if (r.every === 'week' && c.getDay() !== r.weekday) continue;
    return c;
  }
  return null;
}

// Which schedules are due now: the next run after their last run (or after they were made) is not in the future.
// A run missed while the PC was off is due once.
function dueSchedules(schedules, now) {
  return (schedules || []).filter((s) => {
    if (!s || s.enabled === false) return false;
    const since = new Date(s.lastRun || s.created || now.getTime());
    const next = nextRun(s.rule, since);
    return next && next.getTime() <= now.getTime();
  });
}

// Did the answer change since the last run? Numbers, words and order count; spaces, case and punctuation do not.
// (The text is compared only when neither answer has a value: valuesOf below.)
function normalize(answer) {
  return String(answer || '').toLowerCase().replace(/[\s.,;:!?"'„“”«»()[\]{}*_`-]+/g, ' ').trim();
}

// ── The values of an answer (#642) ──
// A model words the same answer differently from run to run ("The fare is 71 EUR." / "easyJet still costs €71"), so
// the alert compares what an answer says, not its sentences: amounts with a currency, dates, times, percentages and a
// few words of status (sold out, cancelled, ...). Without any of those, plain numbers; without those either, the text.
// Persian, Arabic and full-width digits, the Arabic decimal sign and decimal commas read like ASCII ("۷۱٫۵۰" = "71,50" = "71.50").
function asciiDigits(text) {
  return String(text || '')
    .replace(/[\u06f0-\u06f9]/g, (d) => String(d.charCodeAt(0) - 0x06f0))
    .replace(/[\u0660-\u0669]/g, (d) => String(d.charCodeAt(0) - 0x0660))
    .replace(/[\uff10-\uff19]/g, (d) => String(d.charCodeAt(0) - 0xff10))
    .replace(/\u066b/g, '.') // Arabic decimal separator
    .replace(/\u066c/g, ',') // Arabic thousands separator
    .replace(/[\u066a\uff05]/g, '%')
    .replace(/\uff1a/g, ':')
    .replace(/[\u00a0\u202f\u2009\u2007]/g, ' ');
}

// "1.234,56" / "1,234.56" / "1 234,56" / "12,5" / "71" -> 1234.56 / 1234.56 / 1234.56 / 12.5 / 71 (as a string)
function numberOf(raw) {
  let s = String(raw).replace(/[\s']/g, '');
  const lastDot = s.lastIndexOf('.');
  const lastComma = s.lastIndexOf(',');
  if (lastDot >= 0 && lastComma >= 0) {
    const dec = lastDot > lastComma ? '.' : ',';
    s = s.split(dec === '.' ? ',' : '.').join('').replace(dec, '.');
  } else if (lastDot >= 0 || lastComma >= 0) {
    const sep = lastDot >= 0 ? '.' : ',';
    const parts = s.split(sep);
    // one separator before exactly three digits, or several: thousands ("1.234", "1,234,567"); else decimals ("12,50")
    s = parts.length > 2 || parts[parts.length - 1].length === 3 ? parts.join('') : parts.join('.');
  }
  const n = Number(s);
  return Number.isFinite(n) ? String(n) : null;
}

const NUM = String.raw`\d{1,3}(?:[ .,']\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?`;
// currency signs and names -> one code, so "€71" and "71 EUR" are the same amount
const CURRENCIES = [
  ['EUR', String.raw`€|\beur\b|\beuros?\b|\u06cc\u0648\u0631\u0648|\u064a\u0648\u0631\u0648|欧元|ユーロ`],
  ['USD', String.raw`us\$|\$|\busd\b|\bdollars?\b|\u062f\u0644\u0627\u0631|\u062f\u0648\u0644\u0627\u0631|美元|ドル`],
  ['GBP', String.raw`£|\bgbp\b|\bpounds?\b`],
  ['CHF', String.raw`\bchf\b|\bfr\.`],
  ['JPY', String.raw`円|\bjpy\b|\byen\b`],
  ['CNY', String.raw`¥|元|\bcny\b|\brmb\b|\byuan\b`],
  ['TRY', String.raw`₺|\btl\b|\blira\b`],
  ['IRT', String.raw`\u062a\u0648\u0645\u0627\u0646|\btoman\b`],
  ['IRR', String.raw`\u0631\u06cc\u0627\u0644|\u0631\u064a\u0627\u0644|﷼|\brials?\b|\birr\b`],
  ['SAR', String.raw`\bsar\b|\u0631\.\u0633`],
  ['AED', String.raw`\baed\b|\u062f\.\u0625`],
];
const currencyOf = (word) => (CURRENCIES.find(([, re]) => new RegExp(`^(?:${re})$`, 'iu').test(word)) || [''])[0];
const CUR = CURRENCIES.map(([, re]) => re).join('|');

// a few words of status, longest first ("not available" before "available"), in the ten languages; one key each
const STATUS = [
  ['soldout', ['sold out', 'out of stock', 'ausverkauft', 'nicht vorrätig', 'nicht auf lager', 'épuisé', 'rupture de stock', 'agotado', 'esaurito', 'tükendi', 'stokta yok', 'ناموجود', 'تمام شد', 'نفد', 'غير متوفر في المخزون', '售罄', '缺货', '已售完', '売り切れ', '在庫切れ', '完売']],
  ['unavailable', ['not available', 'unavailable', 'nicht verfügbar', 'indisponible', 'non disponible', 'no disponible', 'non disponibile', 'mevcut değil', 'موجود نیست', 'غير متوفر', 'غير متاح', '无货', '不可用', '利用不可']],
  ['available', ['in stock', 'available', 'verfügbar', 'auf lager', 'vorrätig', 'disponible', 'en stock', 'disponibile', 'mevcut', 'stokta', 'موجود', 'متوفر', 'متاح', '有货', '有库存', '在庫あり']],
  ['cancelled', ['cancelled', 'canceled', 'storniert', 'abgesagt', 'gestrichen', 'annulé', 'cancelado', 'cancellato', 'annullato', 'iptal edildi', 'لغو شد', 'ملغى', 'ملغاة', '已取消', '取消', '欠航', '運休', '中止']],
  ['delayed', ['delayed', 'verspätet', 'en retard', 'retrasado', 'in ritardo', 'gecikmeli', 'تاخیر', 'تأخیر', 'متأخر', '延误', '晚点', '遅延']],
  ['ontime', ['on time', 'pünktlich', "à l'heure", 'à l’heure', 'a tiempo', 'puntual', 'in orario', 'zamanında', 'به موقع', 'في الموعد', '准点', '正点', '定刻']],
  ['closed', ['closed', 'geschlossen', 'fermé', 'cerrado', 'chiuso', 'kapalı', 'بسته است', 'مغلق', '已关闭', '休业', '閉店', '休業']],
];
const NO_SPACES = /[\u3040-\u30ff\u3400-\u9fff]/; // Chinese and Japanese: no spaces around words
const escapeRe = (x) => x.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const STATUS_RE = STATUS.flatMap(([key, words]) => words.map((w) => [key, w]))
  .sort((a, b) => b[1].length - a[1].length)
  .map(([key, w]) => [key, new RegExp(NO_SPACES.test(w) ? escapeRe(w) : `(?<![\\p{L}\\p{N}])${escapeRe(w)}(?![\\p{L}\\p{N}])`, 'giu')]);

const pad = (n) => String(n).padStart(2, '0');

// answer -> { values: [{ key, shown }], numbers: [{ key, shown }] }: what it says, each as a key that does not depend
// on the wording, and as it was written (for the notification)
function valuesOf(answer) {
  let text = asciiDigits(answer).replace(/<think>[\s\S]*?<\/think>/g, '');
  const values = [];
  const take = (re, toKey) => {
    text = text.replace(re, (...m) => {
      const key = toKey(...m);
      if (!key) return m[0];
      values.push({ key, shown: m[0].replace(/\s+/g, ' ').trim() });
      return ' '.repeat(m[0].length);
    });
  };
  // dates: 2026-12-15, 2026/12/15, 2026年12月15日, 15.12.2026, 15/12/2026
  take(/(?<!\d)(\d{4})\s*[-/.年]\s*(\d{1,2})\s*[-/.月]\s*(\d{1,2})日?(?!\d)/g, (m, y, mo, d) => (Number(mo) >= 1 && Number(mo) <= 12 && Number(d) >= 1 && Number(d) <= 31 ? `date:${y}-${pad(mo)}-${pad(d)}` : ''));
  take(/(?<![\d.,/])(\d{1,2})([./-])(\d{1,2})\2(\d{4})(?!\d)/g, (m, a, sep, b, y) => {
    // day first ("15.12.2026", "15/12/2026"); with a slash or a dash the American order when the second must be the day
    const [mo, d] = sep !== '.' && Number(b) > 12 && Number(a) <= 12 ? [Number(a), Number(b)] : [Number(b), Number(a)];
    return mo >= 1 && mo <= 12 && d >= 1 && d <= 31 ? `date:${y}-${pad(mo)}-${pad(d)}` : '';
  });
  // times: 08:30, 8:30 pm, 20.30 Uhr is not read (it looks like a price)
  take(/(?<![\d.,:])([01]?\d|2[0-3]):([0-5]\d)(?::[0-5]\d)?(?:\s*([ap])\.?\s?m\.?(?![a-z]))?(?![\d:])/giu, (m, h, mi, ap) => {
    let hour = Number(h);
    if (ap && /p/i.test(ap) && hour < 12) hour += 12;
    if (ap && /a/i.test(ap) && hour === 12) hour = 0;
    return `time:${pad(hour)}:${mi}`;
  });
  // percentages: 12 %, 12,5%, %12 (Turkish), ٪۱۲
  take(new RegExp(`(?<![\\d.,])(?:(${NUM})\\s?%|%\\s?(${NUM}))`, 'gu'), (m, a, b) => { const n = numberOf(a || b); return n == null ? '' : `percent:${n}`; });
  // amounts: €71, 71 €, 71,50 EUR, USD 1,234.56, ۷۱ تومان
  take(new RegExp(`(?:(${CUR})\\s?([-+]?(?:${NUM}))|(?<![\\d.,])(${NUM})\\s?(${CUR}))`, 'giu'), (m, c1, n1, n2, c2) => {
    const code = currencyOf((c1 || c2 || '').trim());
    const n = numberOf(n1 || n2);
    return code && n != null ? `money:${code}:${n}` : '';
  });
  for (const [key, re] of STATUS_RE) take(re, () => `status:${key}`);
  const numbers = [];
  text.replace(new RegExp(`(?<![\\d.,])(${NUM})(?![\\d])`, 'g'), (m) => {
    const n = numberOf(m);
    if (n != null) numbers.push({ key: `number:${n}`, shown: m.trim() });
    return m;
  });
  return { values, numbers };
}

// the values that are only in one of two lists: { before, after } (as written), or null when both say the same
function differenceOf(a, b) {
  const keysA = new Set(a.map((v) => v.key));
  const keysB = new Set(b.map((v) => v.key));
  const only = (list, other) => {
    const seen = new Set();
    return list.filter((v) => !other.has(v.key) && !seen.has(v.key) && seen.add(v.key)).map((v) => v.shown);
  };
  const before = only(a, keysB);
  const after = only(b, keysA);
  return before.length || after.length ? { before, after } : null;
}

// What changed between two answers: { before: [...], after: [...] } with the values as written (both empty when only
// the text changed), or null when nothing changed
function changeOf(previous, current) {
  if (previous == null || previous === '') return null; // the first run is not a change
  const p = valuesOf(previous);
  const c = valuesOf(current);
  if (p.values.length || c.values.length) return differenceOf(p.values, c.values);
  if (p.numbers.length || c.numbers.length) return differenceOf(p.numbers, c.numbers);
  return normalize(previous) !== normalize(current) ? { before: [], after: [] } : null;
}

function changed(previous, current) {
  return changeOf(previous, current) !== null;
}

// Every question of a scheduled task: "no". The task goes on without it or ends and says what was missing.
async function lookingOnlyAsk() {
  return { ok: false };
}

// A new schedule from the chat page: the task text and the rule, checked
// signedIn: the user ticked that this schedule may use the sign-ins of StarkLLM's browser; otherwise it starts without any
function makeSchedule({ task, rule, model, language, workspaceId, signedIn }, now = Date.now(), id = `s${now}`) {
  const text = String(task || '').trim().slice(0, 2000);
  const r = cleanRule(rule);
  if (!text || !r) return null;
  return {
    id,
    task: text,
    rule: r,
    model: String(model || '').slice(0, 200),
    language: String(language || '').slice(0, 10),
    workspaceId: Number(workspaceId) || null,
    signedIn: signedIn === true,
    created: now,
    enabled: true,
    lastRun: null,
    lastAnswer: '',
    lastStatus: '',
    changedAt: null,
    runs: [],
  };
}

// The result of a run kept with the schedule: the last answer, whether it changed, and the last ten runs
function recordRun(schedule, { status, answer, url }, now = Date.now()) {
  const change = status === 'done' ? changeOf(schedule.lastAnswer, answer) : null;
  const isChange = change !== null;
  const runs = [{ at: now, status, answer: String(answer || '').slice(0, 4000), url: String(url || ''), changed: isChange }, ...(schedule.runs || [])].slice(0, 10);
  return {
    ...schedule,
    lastRun: now,
    lastStatus: status,
    lastAnswer: status === 'done' ? String(answer || '').slice(0, 4000) : schedule.lastAnswer,
    changedAt: isChange ? now : schedule.changedAt,
    runs,
    isChange,
    change, // { before, after }: the values that changed, for the notification (not kept with the schedule)
  };
}

module.exports = { parseTime, cleanRule, nextRun, dueSchedules, changed, changeOf, valuesOf, numberOf, asciiDigits, normalize, lookingOnlyAsk, makeSchedule, recordRun, MAX_SCHEDULES, DAY };
