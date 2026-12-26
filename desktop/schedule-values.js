// The values of the answer of a scheduled web task (#642), for its change alert (schedule-core.js changeOf).
// A model words the same answer differently from run to run ("The fare is 71 EUR." / "easyJet still costs €71"), so
// the alert compares what an answer says, not its sentences: amounts with a currency, dates, times, percentages and a
// few words of status (sold out, cancelled, ...). Without any of those, plain numbers; without those either, the text.
// Persian, Arabic and full-width digits, the Arabic decimal sign and decimal commas read like ASCII ("71,50" = "71.50").
// The words in Arabic script are in schedule-words/ (fa.json, ar.json), like webtask-risky/; so are the Hindi ones (hi.json)
// and the status words of Indonesian (id.json).
const WORDS = [require('./schedule-words/fa.json'), require('./schedule-words/ar.json'), require('./schedule-words/hi.json'), require('./schedule-words/id.json')];

function asciiDigits(text) {
  return String(text || '')
    .replace(/[\u06f0-\u06f9]/g, (d) => String(d.charCodeAt(0) - 0x06f0))
    .replace(/[\u0660-\u0669]/g, (d) => String(d.charCodeAt(0) - 0x0660))
    .replace(/[\uff10-\uff19]/g, (d) => String(d.charCodeAt(0) - 0xff10))
    .replace(/[\u0966-\u096f]/g, (d) => String(d.charCodeAt(0) - 0x0966)) // Devanagari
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

const escapeRe = (x) => x.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const fromData = (part, key) => WORDS.flatMap((w) => (w[part] && w[part][key]) || []);
const NUM_WEST = String.raw`\d{1,3}(?:[ .,']\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?`;
// an answer in Hindi script or with rupees: first the Indian grouping (1,00,000 and 12,34,567.50: twos, then one group
// of three), which the other two would cut. Any other answer reads as before.
const NUM_INDIA = String.raw`\d{1,2}(?:,\d{2})+,\d{3}(?!\d)(?:\.\d+)?|` + NUM_WEST;
const INDIA = /[\u0900-\u097f₹]|\b(?:inr|rs|rupees?)\b/i;
// currency signs and names -> one code, so "€71" and "71 EUR" are the same amount
const CURRENCIES = [
  ['EUR', String.raw`€|\beur\b|\beuros?\b|欧元|ユーロ`],
  ['USD', String.raw`us\$|\$|\busd\b|\bdollars?\b|美元|ドル`],
  ['GBP', String.raw`£|\bgbp\b|\bpounds?\b`],
  ['CHF', String.raw`\bchf\b|\bfr\.`],
  ['JPY', String.raw`円|\bjpy\b|\byen\b`],
  ['CNY', String.raw`¥|元|\bcny\b|\brmb\b|\byuan\b`],
  ['TRY', String.raw`₺|\btl\b|\blira\b`],
  ['IRT', String.raw`\btoman\b`],
  ['IRR', String.raw`\brials?\b|\birr\b`],
  ['SAR', String.raw`\bsar\b`],
  ['AED', String.raw`\baed\b`],
  ['INR', String.raw`₹|\binr\b|\brs\b\.?|\brupees?\b`],
  // Indonesian rupiah: "Rp 1.500.000", "Rp1.500.000,00" (no space), "Rp. 1.500", "IDR", "rupiah"
  ['IDR', String.raw`\brp\.?(?![a-z])|\bidr\b|\brupiah\b`],
].map(([code, re]) => [code, [re, ...fromData('currencies', code).map(escapeRe)].join('|')]);
const CUR = CURRENCIES.map(([, re]) => re).join('|');
const currencyOf = (word) => (CURRENCIES.find(([, re]) => new RegExp(`^(?:${re})$`, 'iu').test(word)) || [''])[0];

// a few words of status, longest first ("not available" before "available"), in the ten languages; one key each
const STATUS = [
  ['soldout', ['sold out', 'out of stock', 'ausverkauft', 'nicht vorrätig', 'nicht auf lager', 'épuisé', 'rupture de stock', 'agotado', 'esaurito', 'tükendi', 'stokta yok', '售罄', '缺货', '已售完', '売り切れ', '在庫切れ', '完売']],
  ['unavailable', ['not available', 'unavailable', 'nicht verfügbar', 'indisponible', 'non disponible', 'no disponible', 'non disponibile', 'mevcut değil', '无货', '不可用', '利用不可']],
  ['available', ['in stock', 'available', 'verfügbar', 'auf lager', 'vorrätig', 'disponible', 'en stock', 'disponibile', 'mevcut', 'stokta', '有货', '有库存', '在庫あり']],
  ['cancelled', ['cancelled', 'canceled', 'storniert', 'abgesagt', 'gestrichen', 'annulé', 'cancelado', 'cancellato', 'annullato', 'iptal edildi', '已取消', '取消', '欠航', '運休', '中止']],
  ['delayed', ['delayed', 'verspätet', 'en retard', 'retrasado', 'in ritardo', 'gecikmeli', '延误', '晚点', '遅延']],
  ['ontime', ['on time', 'pünktlich', "à l'heure", 'à l’heure', 'a tiempo', 'puntual', 'in orario', 'zamanında', '准点', '正点', '定刻']],
  ['closed', ['closed', 'geschlossen', 'fermé', 'cerrado', 'chiuso', 'kapalı', '已关闭', '休业', '閉店', '休業']],
];
const NO_SPACES = /[\u3040-\u30ff\u3400-\u9fff]/; // Chinese and Japanese: no spaces around words
const STATUS_RE = STATUS.flatMap(([key, words]) => [...words, ...fromData('status', key)].map((w) => [key, w]))
  .sort((a, b) => b[1].length - a[1].length)
  .map(([key, w]) => [key, new RegExp(NO_SPACES.test(w) ? escapeRe(w) : `(?<![\\p{L}\\p{N}])${escapeRe(w)}(?![\\p{L}\\p{N}])`, 'giu')]);

const pad = (n) => String(n).padStart(2, '0');

// answer -> { values: [{ key, shown }], numbers: [{ key, shown }] }: what it says, each as a key that does not depend
// on the wording, and as it was written (for the notification)
function valuesOf(answer) {
  let text = asciiDigits(answer).replace(/<think>[\s\S]*?<\/think>/g, '');
  const NUM = INDIA.test(text) ? NUM_INDIA : NUM_WEST;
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
  // times: 08:30, 8:30 pm
  take(/(?<![\d.,:])([01]?\d|2[0-3]):([0-5]\d)(?::[0-5]\d)?(?:\s*([ap])\.?\s?m\.?(?![a-z]))?(?![\d:])/giu, (m, h, mi, ap) => {
    let hour = Number(h);
    if (ap && /p/i.test(ap) && hour < 12) hour += 12;
    if (ap && /a/i.test(ap) && hour === 12) hour = 0;
    return `time:${pad(hour)}:${mi}`;
  });
  // percentages: 12 %, 12,5%, %12 (Turkish, Persian)
  take(new RegExp(`(?<![\\d.,])(?:(${NUM})\\s?%|%\\s?(${NUM}))`, 'gu'), (m, a, b) => { const n = numberOf(a || b); return n == null ? '' : `percent:${n}`; });
  // amounts: €71, 71 €, 71,50 EUR, USD 1,234.56, 71 toman
  take(new RegExp(`(?:(${CUR})\\s?([-+]?(?:${NUM}))|(?<![\\d.,])(${NUM})\\s?(${CUR}))`, 'giu'), (m, c1, n1, n2, c2) => {
    const code = currencyOf((c1 || c2 || '').trim());
    const n = numberOf(n1 || n2);
    if (code === 'IDR' && /^RP\d+$/.test(m)) return ''; // a model name ("RP2040"), not rupiah: read as before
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

// The line of the notification (webtask.js): the old and the new value when the answers differ in values, else the
// start of the new answer. t: the translator of the desktop app (i18n.js).
function changeText(change, answer, t) {
  const some = (list) => (list || []).slice(0, 3).join(', ').slice(0, 70) || '\u2013';
  if (change && ((change.before || []).length || (change.after || []).length)) return t('Before: {before}. Now: {after}.', { before: some(change.before), after: some(change.after) });
  return String(answer || '').slice(0, 160);
}

module.exports = { asciiDigits, numberOf, valuesOf, differenceOf, changeText };
