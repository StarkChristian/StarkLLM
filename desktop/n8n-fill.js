// Arguments of create_workflow_simple that a small model left out, filled in from the user's own latest message
// (Topol film v3, 17 Dec 2026, qwen3:14b: "Erstelle mir einen n8n-Workflow TEST-Morgennachrichten, der mir jeden Morgen
// um 7 Uhr die Schlagzeilen der Tagesschau zeigt, und führe ihn einmal aus." -> template schedule_rss_text without time
// and url, "NOT CREATED", then a malformed retry). Deterministic and only what is unambiguous: one time of day, one
// known news source (n8n-news.js), a name given with a naming word. What is still missing becomes ONE question.
// No n8n here; n8n-core.js calls complete() before building.
const news = require('./n8n-news');
const { parseTime } = require('./n8n-schedule');
const values = require('./n8n-values');

// German written without umlauts ("fuehre ihn aus", "fuhre", "ausfuehren", "taeglich", "Strasse"; Topol, 17 Dec 2026:
// "fuehre ihn einmal aus" did not run it): every parser reads the text as written, with ae/oe/ue/ss as umlauts and
// sharp s, and without accents at all (the patterns then without accents too)
const ascii = (s) => String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/\u00df/g, 'ss').replace(/\u0131/g, 'i');
const umlauts = (s) => String(s || '').replace(/ae/g, '\u00e4').replace(/oe/g, '\u00f6').replace(/ue/g, '\u00fc').replace(/Ae/g, '\u00c4').replace(/Oe/g, '\u00d6').replace(/Ue/g, '\u00dc');
const spellings = (text) => { const t = String(text || '').replace(/\u200c/g, ' '); return [...new Set([t, umlauts(t), umlauts(t.toLowerCase())])]; };
const isObj = (v) => v !== null && typeof v === 'object' && !Array.isArray(v);
const two = (n) => String(n).padStart(2, '0');
// Persian and Arabic-Indic digits -> 0-9
const digits = (s) => String(s || '').replace(/[\u06f0-\u06f9]/g, (d) => String(d.charCodeAt(0) - 0x06f0)).replace(/[\u0660-\u0669]/g, (d) => String(d.charCodeAt(0) - 0x0660));

// words of the evening in the ten languages (7 -> 19 when no am/pm is written); morning words change nothing
const EVENING_RE = /\b(?:abends?|nachmittags?|evening|afternoon|tonight|soir|soirée|sera|pomeriggio|noche|akşam\w*)\b|下午|晚上|午後|夜|\u0639\u0635\u0631|\u0634\u0628|\u0645\u0633\u0627\u0621/i;
const MORNING_RE = /\b(?:morgens?|früh|morning|matin|mattina|mañana|sabah\w*)\b|早上|上午|朝|午前|\u0635\u0628\u062d/i;
// "7:30", "7.30 Uhr", "7 Uhr", "7h", "7 am", "7点", "7時", "\u0633\u0627\u0639\u062a \u06f7", "um 7"
const CLOCK_RE = /(?<![\d.:/])(\d{1,2})[:.](\d{2})(?![\d:]|\.\d)\s*([ap]\.?\s?m\.?)?/gi;
const UNIT_RE = /(?<![\d.:/])(\d{1,2})\s*(uhr|h\b|heures?\b|o'?clock|[ap]\.?\s?m\.?(?![a-z])|点|時|\u0635\u0628\u062d|\u0639\u0635\u0631|\u0634\u0628)/gi;
const AT_RE = /(?:\b(?:um|at|à|a las|alle|saat)|\u0633\u0627\u0639\u062a|\u0627\u0644\u0633\u0627\u0639\u0629)\s+(\d{1,2})(?![\d:.]|\s*(?:min|dakika|stund|std\b|tage|sek|wochen|\u062f\u0642))/gi; // not 'alle 15 Minuten'

// the one time of day in a message ("HH:MM"), or null (none, or two different ones)
function timeIn(text) {
  // "7点15分", "7時15分" is 7:15, not 7 o'clock
  const s = digits(text).replace(/(\d{1,2})\s*[点點时時]\s*(\d{1,2})\s*分/g, (_, h, m) => `${h}:${two(m)} `);
  const any = (re) => spellings(s).some((v) => re.test(v) || new RegExp(ascii(re.source), 'i').test(ascii(v)));
  const evening = any(EVENING_RE) && !any(MORNING_RE);
  const found = new Set();
  const add = (h, m, ap) => {
    const t = parseTime(`${h}:${m || '00'}${ap ? ` ${ap.replace(/\s/g, '')}` : ''}`);
    if (!t) return;
    const hour = !ap && evening && t.hour < 12 ? t.hour + 12 : t.hour;
    found.add(`${two(hour)}:${two(t.minute)}`);
  };
  for (const m of s.matchAll(CLOCK_RE)) add(m[1], m[2], m[3]);
  for (const m of s.matchAll(UNIT_RE)) add(m[1], '00', /^[ap]/i.test(m[2]) ? m[2] : '');
  for (const m of s.matchAll(AT_RE)) add(m[1], '00', '');
  // "7 Uhr" and "um 7" are the same time; "7:30" and "7 Uhr" are not
  return found.size === 1 ? [...found][0] : null;
}

// "every 15 minutes", "alle 15 Minuten", "toutes les 15 minutes", "cada 15 minutos", "ogni 15 minuti", "15 dakikada bir",
// "每15分钟", "15分ごと", "\u0647\u0631 \u06f1\u06f5 \u062f\u0642\u06cc\u0642\u0647", "\u0643\u0644 15 \u062f\u0642\u064a\u0642\u0629" -> 15; only one such number. The word for "every" has to be
// there: "wait 15 minutes" and "7時15分" (7:15) are no interval
const EVERY_MIN_RE = /\b(?:every|each|alle|jede|toutes les|cada|ogni|her)\s+(\d{1,3})\s*(?:min\b|mins\b|minut\w*|dakika\w*)|(?<!\d)(\d{1,3})\s*dakikada\s+bir|每隔?\s*(\d{1,3})\s*分|(?<!\d)(\d{1,3})\s*分(?:間)?(?:ごと|毎|おき)|(?:\u0647\u0631|\u0643\u0644|\u06a9\u0644)\s+(\d{1,3})\s*\u062f\u0642(?:\u06cc|\u064a|\u0627)/gi;
const HOURLY_RE = /\b(?:every hour|each hour|hourly|stündlich|jede stunde|toutes les heures|chaque heure|cada hora|ogni ora|her saat|saatte bir)\b|每(?:个|個)?小[时時]|毎時|1時間(?:ごと|毎)|\u0647\u0631 \u0633\u0627\u0639\u062a(?!\s*\d)|\u0643\u0644 \u0633\u0627\u0639\u0629/i;
function minutesIn(text) {
  const s = digits(text);
  const found = new Set();
  for (const m of s.matchAll(EVERY_MIN_RE)) found.add(Number(m.slice(1).find(Boolean)));
  // "every hour" is 60 minutes (the schedule makes it hourly)
  if (spellings(s).some((v) => HOURLY_RE.test(v))) found.add(60);
  return found.size === 1 ? [...found][0] : null;
}

// names that are common words in a sentence: only taken from a message with a longer form ("Zeit Online", "the Guardian")
const LOOSE = new Set(['zeit', 'die zeit', 'ard', 'guardian', 'dw']);
const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
// the one known news source named in a message -> its feed, or null (none, or two different feeds)
function sourceIn(text) {
  const s = String(text || '').toLowerCase().replace(/\u200c/g, ' ');
  const hits = [];
  for (const f of news.FEEDS) {
    for (const n of f.names) {
      if (LOOSE.has(n)) continue;
      const re = new RegExp(`(?:^|[^\\p{L}\\p{N}])${esc(ascii(n.replace(/\u200c/g, ' ')))}(?=$|[^\\p{L}\\p{N}])`, 'u');
      const m = re.exec(ascii(s)); // "El Pais" and "El País" alike
      if (m) hits.push({ url: f.url, at: m.index, len: m[0].length });
    }
  }
  // "BBC Persian" also contains "BBC": the longer name wins where they overlap
  const kept = hits.filter((h) => !hits.some((o) => o !== h && o.len > h.len && o.at <= h.at && o.at + o.len >= h.at + h.len));
  const urls = new Set(kept.map((h) => h.url));
  return urls.size === 1 ? [...urls][0] : null;
}

// a name given for the workflow: after a naming word, or right after "workflow" when it looks like a name
// ("TEST-Morgennachrichten": a hyphen, an underscore or a digit in it)
const NAME_WORDS = /(?:mit dem namen|namens|named|called|with the name|nommé|appelé|nomme|appele|llamado|con el nombre|chiamato|con il nome|isimli|名为|叫做|名前は|\u0628\u0647 \u0627\u0633\u0645|\u0628\u0647 \u0646\u0627\u0645|\u0628\u0627 \u0646\u0627\u0645|\u0628\u0627\u0633\u0645|\u0627\u0633\u0645\u0647)\s*[:：]?\s*["„“'«「]?([^\s"“”'»」,\u060c.;:!?]{2,60})/i;
const AFTER_WORKFLOW = /work-?flow\s+["„“'«]?([A-Za-z0-9][\w-]{1,59})/i;
function nameIn(text) {
  const s = String(text || '');
  const m = NAME_WORDS.exec(s);
  if (m) return m[1];
  const w = AFTER_WORKFLOW.exec(s);
  return w && /[-_\d]/.test(w[1]) ? w[1] : null;
}

const EMAIL_RE = /[^\s@<>,;"'()]{1,64}@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+/g;
const RSS_TEMPLATES = ['schedule_rss_text', 'schedule_rss_email', 'schedule_rss_file'];
// one concrete question per field (the model asks it in the user's language)
const QUESTIONS = {
  time: 'At what time of day should it run (for example 07:00)?',
  url: 'Which news source or feed address should it read (for example Tagesschau or BBC)?',
  to: 'To which mail address should it send?',
  path: 'Into which file on the n8n machine should it write?',
  web: 'Which web address (URL) should it call?',
  minutes: 'Every how many minutes should it run?',
  path_webhook: 'Which path should the webhook have (for example new-order)?',
  field: 'Which field of the answer should it check?',
};

// templates: n8n-simple.js TEMPLATES. input: the normalized arguments; asked: the user's latest message.
// -> { args, filled: [what the app filled, for the result], ask: '' | the error with one question, built }
function complete(templates, input, asked) {
  const text = String(asked || '').slice(0, 2000);
  let a = isObj(input) ? { ...input } : {};
  const filled = [];
  const hasT = typeof a.template === 'string' && a.template !== '';
  const hasS = Array.isArray(a.steps) && a.steps.length > 0;
  let built = false;
  if (!hasT && !hasS) {
    // nothing to build from (a malformed or empty call): the news template, only when the message names one known
    // source and one time and asks for no mail and no file; or a web address called at one time of day, or every N
    // minutes / every hour (S07-en, 18 Dec 2026: three malformed calls in a row)
    const time = timeIn(text);
    const feed = sourceIn(text);
    const plainAsk = !news.asksMail(text) && !/\b(?:file|datei|fichier|archivo|dosya)\b|文件|ファイル/i.test(text);
    const url = feed ? null : values.urlIn(text);
    const minutes = minutesIn(text);
    const use = (template, fields) => {
      a = { ...a, template, fields };
      filled.push(`template "${template}"`, ...Object.entries(fields).map(([k, v]) => (k === 'url' ? `url ${v}` : `${k} "${v}"`)));
      built = true;
    };
    if (plainAsk && time && feed) use('schedule_rss_text', { time, url: feed });
    else if (plainAsk && url && minutes && !time) use('every_minutes_call_url', { minutes, url });
    else if (plainAsk && url && time && !minutes) use('daily_call_url', { time, url });
  } else if (hasT && Object.prototype.hasOwnProperty.call(templates, a.template)) {
    // the call of a web address on a schedule the message does not say (S02-en, 18 Dec 2026: "every morning at 7:00"
    // got every_minutes_call_url and a question for the minutes): the one the message says
    const swap = { every_minutes_call_url: 'daily_call_url', daily_call_url: 'every_minutes_call_url' }[a.template];
    const sayTime = timeIn(text);
    const sayMinutes = minutesIn(text);
    if (swap && templates[swap] && (swap === 'daily_call_url' ? sayTime && !sayMinutes : sayMinutes && !sayTime)) {
      const rest = Object.fromEntries(Object.entries(isObj(a.fields) ? a.fields : {}).filter(([k]) => k !== 'minutes' && k !== 'time'));
      a = { ...a, template: swap, fields: rest };
      filled.push(`template "${swap}"`);
    }
    const t = templates[a.template];
    const f = isObj(a.fields) ? { ...a.fields } : {};
    // a time the steps cannot read ("morning", "7 in the morning") -> the one the message says
    if (typeof f.time === 'string' && !/^\d{1,2}:\d{2}$/.test(values.normTime(f.time)) && sayTime) { f.time = sayTime; filled.push(`time "${sayTime}"`); }
    const empty = (k) => f[k] === undefined || f[k] === null || f[k] === '';
    for (const k of t.required.filter(empty)) {
      let v = null;
      if (k === 'time') v = timeIn(text);
      // a known source for news; else the one address the message gives (S16-en: "httpbin.org/get" was asked again)
      else if (k === 'url') v = (RSS_TEMPLATES.includes(a.template) && sourceIn(text)) || values.urlIn(text);
      else if (k === 'minutes') v = minutesIn(text);
      else if (k === 'to') { const all = [...new Set(text.match(EMAIL_RE) || [])]; v = all.length === 1 ? all[0] : null; }
      if (v) { f[k] = v; filled.push(`${k} ${k === 'url' ? v : `"${v}"`}`); }
    }
    a = { ...a, fields: f };
    const still = t.required.filter(empty);
    if (still.length) {
      const k = still[0];
      const q = k === 'path' && a.template === 'webhook_set_respond' ? QUESTIONS.path_webhook : k === 'url' && !RSS_TEMPLATES.includes(a.template) ? QUESTIONS.web : QUESTIONS[k] || `What should ${k} be?`;
      const call = { template: a.template, fields: { ...f, [k]: `<${k}: the user's answer>` }, ...(a.name ? { name: a.name } : {}) };
      const got = filled.length ? ` StarkLLM took ${filled.join(', ')} from the user's message.` : '';
      return { args: a, filled, ask: `template ${a.template} is missing ${k}.${got} Ask the user exactly one question: "${q}" When the user answers, call create_workflow_simple again with exactly these arguments, the answer in place of the <…> value: ${JSON.stringify(call)}` };
    }
  }
  if ((built || hasT) && (typeof a.name !== 'string' || !a.name.trim())) {
    const name = nameIn(text);
    if (name) { a = { ...a, name }; filled.push(`name "${name}"`); }
  }
  if (text) a._asked = text;
  return { args: a, filled, ask: '', built };
}

// the user's latest message asks to run the new workflow (or show its result) NOW, once (Topol film v4, 17 Dec 2026:
// "… und führe ihn einmal aus" ended in "Möchtest du, dass ich den Workflow jetzt ausführe?"). Not "activate", not a
// schedule ("jeden Morgen", "runs every day"), not "ausgeführt wird".
const RUN_NOW_RE = new RegExp([
  String.raw`\bführ(?:e)?\s+(?:(?!(?:jede[nmr]?|täglich|morgens|abends|um|alle|immer|stündlich)\b)[\p{L}\p{N}-]+\s+){0,3}aus\b`, String.raw`\b(?:jetzt|einmal|sofort|gleich)\s+(?:[\p{L}-]+\s+){0,2}(?:ausführen|testen|laufen lassen)\b`, String.raw`\bteste\s+(?:ihn|es|sie)\b`,
  String.raw`\b(?:run|execute|test|try)\s+(?:it|this|that|the workflow|them)\b(?!\s+(?:every|each|daily|at)\b)`, String.raw`\brun\s+(?:it\s+)?(?:once|now|right away)\b`,
  String.raw`\b(?:exécute|lance|teste)-(?:le|la)\b`, String.raw`\b(?:exécute|lance)[rz]?\s+(?:[\p{L}-]+\s+){0,2}(?:une fois|maintenant|tout de suite)\b`,
  String.raw`\bejec[uú]ta(?:lo|la)\b`, String.raw`\bejecuta\p{L}*\s+(?:[\p{L}-]+\s+){0,2}(?:una vez|ahora)\b`,
  String.raw`\besegui(?:lo|la)\b`, String.raw`\bavvia(?:lo|la)\b`, String.raw`\besegui\p{L}*\s+(?:[\p{L}-]+\s+){0,2}(?:una volta|ora|adesso)\b`,
  String.raw`\b(?:bir kez|bir kere|şimdi|hemen)\s+çalıştır\p{L}*`,
  String.raw`运行一次|执行一次|立即运行|现在运行|马上运行|运行它|一度実行|今すぐ実行|一回実行|実行して`,
  '\u0627\u062c\u0631\u0627(?:\u06cc\u0634|\u0634)?\\s*\u06a9\u0646|\u06cc\u06a9 \u0628\u0627\u0631 \u0627\u062c\u0631\u0627|\u0627\u0644\u0627\u0646 \u0627\u062c\u0631\u0627',
  '\u0634\u063a\u0651?\u0644\u0647|\u0646\u0641\u0651?\u0630\u0647|(?:\u0634\u063a\u0651?\u0644|\u0646\u0641\u0651?\u0630)\\S*\\s+(?:\u0645\u0631\u0629|\u0627\u0644\u0622\u0646)',
  String.raw`\b(?:zeig\p{L}*|show|montre\p{L}*|muestr\p{L}*|mostra\p{L}*|göster\p{L}*)\b.{0,30}?\b(?:jetzt|sofort|now|right away|maintenant|ahora|adesso|şimdi)\b`,
].join('|'), 'iu');
const RUN_NOW_ASCII = new RegExp(ascii(RUN_NOW_RE.source), 'iu');
const runIntent = (text) => spellings(text).some((v) => RUN_NOW_RE.test(v) || RUN_NOW_ASCII.test(ascii(v)));

const filledLine = (filled) => (filled.length ? `\nStarkLLM filled in from the user's message (the call left them out): ${filled.join(', ')}.` : '');

module.exports = { runIntent, minutesIn, complete, timeIn, sourceIn, nameIn, filledLine, QUESTIONS };
