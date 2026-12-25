// The month grid of the deadline calendar (docs/design/proactive.md, 3.1). Pure functions, no React: the days are ISO
// strings (2027-01-06) as the engine sends them; the month is the month of the UI's own calendar (Persian: the Solar
// Hijri month, Farvardin to Esfand; a calendar the user chose in Settings, e.g. islamic-umalqura, works the same way).
// The calendar day never moves with the time zone: every day is read at 12:00 UTC.

export const LOOK_BACK_DAYS = 62;  // the calendar asks the engine for the last two months too (past_days)

const DAY_MS = 86400000;
const parse = (iso) => {
  const [y, m, d] = String(iso || '').slice(0, 10).split('-').map(Number);
  return y && m && d ? Date.UTC(y, m - 1, d, 12) : NaN;
};
const isoOf = (ms) => new Date(ms).toISOString().slice(0, 10);
export const addDays = (iso, days) => isoOf(parse(iso) + days * DAY_MS);

/** The calendar a locale writes its dates in ('gregory', 'persian', 'islamic-umalqura', ...). */
export function calendarOf(locale) {
  try {
    return new Intl.DateTimeFormat(locale).resolvedOptions().calendar || 'gregory';
  } catch (_) {
    return 'gregory';
  }
}

const partsCache = new Map();
function partsFormat(calendar) {
  if (!partsCache.has(calendar)) {
    partsCache.set(calendar, new Intl.DateTimeFormat(`en-u-ca-${calendar}-nu-latn`,
      { timeZone: 'UTC', year: 'numeric', month: 'numeric', day: 'numeric' }));
  }
  return partsCache.get(calendar);
}

/** {year, month, day} of an ISO day in a calendar, as numbers: 2027-01-06 in 'persian' -> {year: 1405, month: 10, day: 16}. */
export function partsOf(iso, calendar = 'gregory') {
  const out = {};
  for (const p of partsFormat(calendar).formatToParts(new Date(parse(iso)))) {
    if (p.type === 'year' || p.type === 'relatedYear' || p.type === 'month' || p.type === 'day') {
      const n = parseInt(p.value, 10);
      if (!Number.isNaN(n)) out[p.type === 'relatedYear' ? 'year' : p.type] = out[p.type] ?? n;
    }
  }
  return out;
}

const sameMonth = (a, b) => a.year === b.year && a.month === b.month;

/** Every ISO day of the month (in the calendar) that contains iso, first to last. */
export function monthDays(iso, calendar = 'gregory') {
  const mine = partsOf(iso, calendar);
  let first = iso;
  while (sameMonth(partsOf(addDays(first, -1), calendar), mine)) first = addDays(first, -1);
  const days = [first];
  while (sameMonth(partsOf(addDays(days[days.length - 1], 1), calendar), mine)) days.push(addDays(days[days.length - 1], 1));
  return days;
}

/** The first day of the month before (delta -1) or after (+1) the month of iso; delta 0 is the first day of its month. */
export function shiftMonth(iso, delta, calendar = 'gregory') {
  let day = monthDays(iso, calendar)[0];
  for (let i = 0; i < Math.abs(delta); i += 1) {
    day = delta > 0 ? addDays(monthDays(day, calendar).slice(-1)[0], 1) : monthDays(addDays(day, -1), calendar)[0];
  }
  return day;
}

/** The weekday of an ISO day, 0 = Sunday ... 6 = Saturday. */
export const weekday = (iso) => new Date(parse(iso)).getUTCDay();

// Persian and Arabic weeks start on Saturday, as their calendars on paper do
const FIRST_DAY = { fa: 6, ar: 6 };

/** The first day of the week of a locale, 0 = Sunday ... 6 = Saturday (Monday where nothing is known). */
export function firstDayOfWeek(locale) {
  const lang = String(locale || '').toLowerCase().split(/[-_]/)[0];
  if (lang in FIRST_DAY) return FIRST_DAY[lang];
  try {
    const loc = new Intl.Locale(locale);
    const info = typeof loc.getWeekInfo === 'function' ? loc.getWeekInfo() : loc.weekInfo;
    if (info && info.firstDay) return info.firstDay % 7;  // Intl: 1 = Monday ... 7 = Sunday
  } catch (_) {
    // an old engine without week information: Monday
  }
  return 1;
}

/** The weeks of the month of iso: arrays of seven ISO days, null where a day belongs to the month before or after. */
export function monthGrid(iso, calendar = 'gregory', firstDay = 1) {
  const days = monthDays(iso, calendar);
  const lead = (weekday(days[0]) - firstDay + 7) % 7;
  const cells = [...Array(lead).fill(null), ...days];
  while (cells.length % 7) cells.push(null);
  const weeks = [];
  for (let i = 0; i < cells.length; i += 7) weeks.push(cells.slice(i, i + 7));
  return weeks;
}

/** The seven weekdays in the order of the grid, as an ISO day of each (to be written in the UI locale). */
export function weekHeader(firstDay = 1) {
  const sunday = '2027-01-03';  // a Sunday
  return Array.from({ length: 7 }, (_, i) => addDays(sunday, (firstDay + i) % 7));
}

/** The deadlines by day: {"2027-01-06": [entry, ...]}, in the order of the list. */
export function byDay(deadlines) {
  const out = {};
  for (const d of deadlines || []) (out[d.date] ||= []).push(d);
  return out;
}

/** The mark of a day: 'notice' (a last day to give notice is on it), 'overdue', 'done' (all done) or 'due'. */
export function dayMark(entries) {
  if (!entries || entries.length === 0) return null;
  const open = entries.filter((d) => !d.done);
  if (open.length === 0) return 'done';
  if (open.some((d) => d.notice || d.cancel)) return 'notice';
  if (open.some((d) => d.state === 'overdue')) return 'overdue';
  return 'due';
}

/** The day the keyboard moves to: arrows by a day or a week (mirrored right to left); null for other keys. */
export function moveDay(iso, key, rtl = false) {
  const side = rtl ? -1 : 1;
  const steps = { ArrowRight: side, ArrowLeft: -side, ArrowDown: 7, ArrowUp: -7 };
  return key in steps ? addDays(iso, steps[key]) : null;
}
