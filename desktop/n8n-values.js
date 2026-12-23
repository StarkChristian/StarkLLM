// Values of create_workflow_simple as small models write them, made into what the steps take (Topol scenario bank on
// the v5 build, 18 Dec 2026: English prompts failed where German worked). A time as "7:00 AM", "7 am", "at 7",
// "7 o'clock" or "every morning at 7"; an address without http ("httpbin.org/get"); a "days" field on a daily schedule.
// And what the user wrote themselves: an address in the user's own message is theirs, even example.com (S04).
// Pure functions; n8n-simple.js and n8n-fill.js use them.
const { parseTime } = require('./n8n-schedule');

const two = (n) => String(n).padStart(2, '0');

// "7:00 AM", "7 am", "7 Uhr", "07.30", 7, "every morning at 7" -> "HH:MM"; anything else unchanged (the step says why)
function normTime(v) {
  if (typeof v === 'number' && Number.isInteger(v) && v >= 0 && v < 24) return `${v}:00`;
  if (typeof v !== 'string') return v;
  let s = v.trim().replace(/\s*(uhr|h|o'?clock)$/i, '');
  if (/^\d{1,2}$/.test(s)) s = `${s}:00`;
  s = s.replace(/^(\d{1,2})\.(\d{2})$/, '$1:$2').replace(/^(\d{1,2}:\d{2}):\d{2}$/, '$1');
  if (/^([01]?\d|2[0-3]):([0-5]\d)$/.test(s)) return s;
  const t = parseTime(s);
  if (t) return `${two(t.hour)}:${two(t.minute)}`;
  return require('./n8n-fill').timeIn(v) || s; // n8n-fill.js requires this module: read when used
}

// an address without its scheme ("httpbin.org/get", "www.example.com") -> https://…; quotes and <> around it go
const TLDS = 'com|org|net|io|ai|app|dev|co|info|biz|de|at|ch|nl|be|fr|es|it|pt|pl|se|no|dk|fi|tr|ir|jp|cn|kr|in|uk|us|eu|ca|au|ru|edu|gov|me|tv|xyz|site|online|cloud|test|local';
const BARE_RE = new RegExp(`^(?:[a-z0-9-]+\\.)+(?:${TLDS})(?::\\d{1,5})?(?:[/?#]\\S*)?$`, 'i');
function normUrl(v) {
  if (typeof v !== 'string') return v;
  let s = v.trim().replace(/^[<"'“„]+|[>"'”]+$/g, '').replace(/[.,;!?]+$/, '');
  // a bracket around the address goes, one that belongs to it ("/wiki/Mercury_(planet)") stays
  while (s.endsWith(')') && s.split(')').length > s.split('(').length) s = s.slice(0, -1).replace(/[.,;!?]+$/, '');
  if (/^https?:\/\//i.test(s)) return s;
  return BARE_RE.test(s) ? `https://${s}` : v;
}

// addresses in a message: with http(s):// or a bare host with a known ending (not a mail address, not "news.txt")
const URL_IN_RE = new RegExp(`(?<![@\\w.-])(?:https?:\\/\\/[^\\s"'<>]+|(?:[a-z0-9-]+\\.)+(?:${TLDS})(?::\\d{1,5})?(?:\\/[^\\s"'<>]*)?)(?![\\w@-])`, 'gi');
function urlsIn(text) {
  const out = [];
  for (const m of String(text || '').matchAll(URL_IN_RE)) {
    const u = normUrl(m[0]);
    try { new URL(u); out.push(u); } catch { /* not an address */ }
  }
  return [...new Set(out)];
}
// the one address the message gives, or null
const urlIn = (text) => { const all = urlsIn(text); return all.length === 1 ? all[0] : null; };

const hostOf = (u) => { try { return new URL(normUrl(String(u))).hostname.toLowerCase().replace(/^www\./, ''); } catch { return ''; } };
// the user wrote this address (or mail address) in the message themselves
function userWrote(value, asked) {
  const text = String(asked || '').toLowerCase();
  if (!text || typeof value !== 'string' || !value.trim()) return false;
  const v = value.trim().toLowerCase();
  if (text.includes(v.replace(/^https?:\/\//, '').replace(/\/$/, ''))) return true;
  const h = v.includes('@') && !v.includes('/') ? v.split('@').pop() : hostOf(v);
  return Boolean(h) && text.includes(h);
}

// a "days" field next to a schedule (S03: "step 1 … not days"): 1, "daily", "every day", all seven days -> dropped;
// a number of days stays (every N days); anything else stays and the step says there are no weekdays
const WEEK = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'];
function normDays(p) {
  if (!('days' in p)) return p;
  const d = p.days;
  const { days: _days, ...rest } = p;
  const all = Array.isArray(d) && WEEK.every((w) => d.some((x) => String(x).toLowerCase().startsWith(w)));
  if (d === 1 || d === '1' || d === true || all || d === null || d === '' || (typeof d === 'string' && /^(?:daily|every ?day|all|\*|each day|day)$/i.test(d.trim()))) return rest;
  if (typeof d === 'string' && /^\d{1,2}$/.test(d.trim())) return { ...rest, days: Number(d) };
  return p;
}

// an address that looks like a mail service the model made up (S15: "mail me" became every_minutes with an
// invented …/send-email URL): refused unless the user wrote it, with the honest answer (SMTP account in n8n)
const MAILISH_RE = /(?:^|[./-])(?:e?-?mail\w*|smtp|sendmail|newsletter)(?:$|[./-])/i;
function mailishUrl(u) {
  try { const p = new URL(String(u).trim()); return MAILISH_RE.test(p.hostname) || MAILISH_RE.test(p.pathname) ? p.hostname : ''; } catch { return ''; }
}

module.exports = { normTime, normUrl, urlsIn, urlIn, userWrote, normDays, mailishUrl };
