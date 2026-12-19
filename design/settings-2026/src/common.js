/* eslint-disable no-unused-vars -- tools/build.mjs puts this file in front of a-calm.js and b-window.js */
// Shared by both drafts: texts, icons, the parts of a page, the pages themselves, and the check of a picture.
// Address: ?view=start|look|answers|experts|documents|privacy|search &theme=dark &lang=fa &audit=1
const Q = new URLSearchParams(location.search);
const lang = Q.get('lang') === 'fa' ? 'fa' : 'en';
const dark = Q.get('theme') === 'dark';
const root = document.documentElement;
root.lang = lang;
root.dir = lang === 'fa' ? 'rtl' : 'ltr';
root.dataset.theme = dark ? 'dark' : 'light';
const missing = new Set();
const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;');
// T: a text of the app, or a new one of this study; {x} is filled from vars
function T(text, vars = {}) {
  let out = text;
  if (text && lang === 'fa') { if (FA[text]) out = FA[text]; else missing.add(text); }
  return esc(out).replace(/\{(\w+)\}/g, (m, k) => (k in vars ? `<bdi>${vars[k]}</bdi>` : m));
}
const ic = (name, size = 20, cls = '') => `<svg class="ic ${cls}" width="${size}" height="${size}" viewBox="0 0 24 24" aria-hidden="true">${ICONS[name]}</svg>`;
const logo = (size) => `<img src="${dark ? LOGO.dark : LOGO.light}" width="${size}" height="${size}" alt="">`;

/* parts */
const txt = (title, hint, vars) => `<span class="txt"><b>${T(title, vars)}</b>${hint ? `<small>${T(hint, vars)}</small>` : ''}</span>`;
const row = (title, hint, control, icon, vars) => `<div class="row">${icon ? ic(icon) : ''}${txt(title, hint, vars)}${control}</div>`;
// a row that opens a page of its own (today's panel, unchanged inside)
const more = (title, hint, state = '', icon = '', vars = {}) => `<button class="row">${icon ? ic(icon) : ''}${txt(title, hint, vars)}${state ? `<span class="state">${state}</span>` : ''}${ic('chevron-right', 18, 'go flip')}</button>`;
const sel = (label) => `<button class="sel" aria-haspopup="listbox"><span>${label}</span>${ic('chevron-down', 16)}</button>`;
const sw = (on, label) => `<button class="sw" role="switch" aria-checked="${on}" aria-label="${T(label)}"></button>`;
const seg = (items, on) => `<span class="seg" role="radiogroup">${items.map((x, i) => `<button role="radio" aria-checked="${i === on}">${T(x)}</button>`).join('')}</span>`;
const slide = (at, value) => `<span class="slide" style="--at:${at}%"><i></i><span>${value}</span></span>`;
const num = (label, value) => `<input class="num" ${value ? `value="${value}"` : `placeholder="${T('Automatic')}"`} aria-label="${T(label)}">`;
const btn = (label, icon) => `<button class="btn">${icon ? ic(icon, 16) : ''}${T(label)}</button>`;
const sec = (title, body) => `<section class="sec">${title ? `<h2>${T(title)}</h2>` : ''}<div class="rows">${body}</div></section>`;
const experts = (what, body) => `<section class="exp ${body ? 'open' : ''}"><button aria-expanded="${Boolean(body)}">${ic('sliders-horizontal')}${txt('For experts', what)}${ic('chevron-down', 18)}</button>${body ? `<div class="rows">${body}</div>` : ''}</section>`;
const modes = (short) => `<span class="mode" role="radiogroup" aria-label="${T('Privacy mode')}">${[['Connected', 'globe'], ['Offline', 'wifi-off'], ['Confidential', 'lock']].map(([n, i], k) => `<button role="radio" aria-checked="${k === 0}" title="${T(n)}">${ic(i, 15)}${short && k ? '' : T(n)}</button>`).join('')}</span>`;

/* eight of the 23 colour themes of the app (utils/themes.js): ground, card, accent */
const THEMES = [['Daylight Minimal', '#f0f2f8', '#fff', '#8c14fc'], ['Midnight Indigo', '#05070a', '#121622', '#8c14fc'], ['Arctic Frost', '#060f18', '#152c43', '#0891b2'], ['Matrix Emerald', '#030c08', '#0d281e', '#10b981'],
  ['Sunset Volcano', '#0b0602', '#26190b', '#f59e0b'], ['Doodle Chat', '#efe6dc', '#fffdf9', '#0f766e'], ['Flower Meadow', '#fdf2f6', '#fff', '#db2777'], ['Starry Night', '#0a0f24', '#161e44', '#f59e0b']];
const mine = dark ? 1 : 0;
const swatches = (n) => `<span class="sws">${THEMES.slice(0, n).map(([name, b, , a], i) => `<button class="swc ${i === mine ? 'mine' : ''}" style="--b:${b};--a:${a}" title="${T(name)}"></button>`).join('')}</span>`;
const themeCards = () => `<div class="wide">${txt('Color Theme', '23 themes, light and dark')}<div class="themes">${THEMES.map(([n, b, k, a], i) => `<button class="th ${i === mine ? 'mine' : ''}" style="--b:${b};--k:${k};--a:${a}"><i></i><span>${T(n)}${i === mine ? ic('check', 16) : ''}</span></button>`).join('')}</div></div>`;

/* rows that stand on more than one page */
const model = () => sel(`<bdi>qwen3:14b</bdi> &middot; ${T('Fits well')}`);
const R = {
  model: () => row('AI model', 'Choose the active local AI model to use for chat.', model(), 'cpu'),
  you: () => more('About you and how to answer', 'What StarkLLM should know about you, and the tone you like', '', 'message-square-text'),
  theme: () => row('Color Theme', '23 themes, light and dark', swatches(innerWidth < 760 ? 4 : 6), 'palette'),
  font: (icon) => row('Font Size', '', seg(['Small', 'Medium', 'Large'], 1), icon),
  language: (icon) => row('Language', 'The AI answers in the language of your question, whatever the interface language.', sel(lang === 'fa' ? FA['@fa'] : 'English'), icon),
  calendar: (icon) => row('Calendar', 'The calendar of the dates StarkLLM writes', sel(T('Automatic, by language')), icon),
  lucy: (icon) => row('Show Lucy, the helper robot', 'Lucy explains the first steps and shows up on empty pages. She never covers buttons and never appears in error messages.', sw(true, 'Show Lucy, the helper robot'), icon),
  scans: (icon) => more('Reading photos and scans', 'Which languages StarkLLM can read on paper', T('English, German'), icon),
};

/* what experts find on "Answers and AI model" */
const answerExperts = () => row('AI Inference Provider', 'Custom / Cloud API: your questions and the passages found for them leave this PC.', seg(['Local Ollama', 'Custom / Cloud API'], 0))
  + row('Temperature', 'Higher values make output more creative. Lower values make it more deterministic.', slide(47, '0.7'))
  + row('Top P', 'How many different words the AI considers', slide(90, '0.9'))
  + row('Max Tokens', 'Maximum length of the generated response.', num('Max Tokens'))
  + row('Summarize when the memory is {percent} % full', 'Lower: summaries come earlier and more often.', slide(80, '80 %'), '', { percent: 80 })
  + row('Newest turns always kept word for word', 'A turn is one question and its answer. These are never summarized or shortened.', num('Newest turns always kept word for word', 4))
  + row('Context size for {model}', 'Larger means the AI reads more at once, but needs more memory.', num('Context size for {model}'), '', { model: 'qwen3:14b' })
  + more('Context sizes of other models', '', T('None'))
  + row('Reset to Defaults', 'Only the settings for experts on this page', btn('Reset to Defaults', 'rotate-ccw'));
const searchExperts = () => row('Hybrid Search (Vector + TF-IDF)', 'Finds passages by meaning and by the exact words', sw(true, 'Hybrid Search (Vector + TF-IDF)'))
  + row('Query Rewriting', 'Asks the search in several wordings to find more', sw(true, 'Query Rewriting'))
  + row('Context Compression', 'Leaves out sentences that were found twice', sw(true, 'Context Compression'));

const modeCards = () => `<section class="sec"><h2>${T('Privacy mode')}</h2><div class="three" role="radiogroup">${[['Connected', 'globe', 'The internet features you turned on may work. Every connection is listed.'], ['Offline', 'wifi-off', 'Nothing goes to the internet. Everything on this PC keeps working.'], ['Confidential', 'lock', 'Like Offline, and also no tasks in a project folder and nothing copied to the clipboard.']]
  .map(([n, i, d], k) => `<button class="opt" role="radio" aria-checked="${k === 0}"><span>${ic(i)}${T(n)}${k === 0 ? ic('check', 18, 'tick') : ''}</span><small>${T(d)}</small></button>`).join('')}</div>
  <p class="note">${ic('info', 16)}<span>${T('StarkLLM asks before it becomes less private.')} <a>${T('What each mode blocks')}</a></span></p></section>`;
const permissions = () => sec('What StarkLLM may do', more('Websites in web tasks', 'Banks, payment, health and government sites: StarkLLM asks before it works there.', T('{count} site rules', { count: 2 }), 'globe')
  + row('Cookie banners in web tasks', 'Your answer for all websites', sel(T('Only necessary')), 'cookie')
  + row('Show the terminal in the + menu', 'It works in one project folder and asks before every change of a file and every command.', sw(false, 'Show the terminal in the + menu'), 'terminal')
  + more('Local tools on this PC', 'Single tools on this PC that a web task may open', T('None'), 'server')
  + more('Online AI provider', 'Off: your questions stay on this PC.', T('Off'), 'cloud'));
const activity = () => sec('What happened', more('Connections', 'Every connection of the app and its engine', T('{left} left this PC, {blocked} were blocked', { left: 12, blocked: 3 }), 'list')
  + row('Lucy by StarkLLM (browser for web tasks)', 'Sites you visited there may have stored cookies or a sign-in.', btn('Delete its cookies and sign-ins', 'trash-2'), 'history'));

const PAGES = {
  look: () => sec('Look', themeCards() + more('All 23 themes', '') + R.font() + R.lucy())
    + sec('Language', R.language() + R.calendar())
    + sec('Keyboard', more('Keyboard Shortcuts', 'All shortcuts at a glance')),
  answers: (open) => sec('', row('AI model', 'This PC: {hardware}', model(), '', { hardware: '32 GB RAM, RTX 3060 (12 GB)' }))
    + sec('How StarkLLM answers you', more('Profile Context', 'What StarkLLM should know about you', T('Filled in')) + more('Custom Instructions', 'The tone and length you like, in every chat', T('Empty')) + more('Instructions for this workspace', 'Only for the workspace you are in: {name}', T('Empty'), '', { name: 'Home' }))
    + sec('Long chats', row('Summarize long chats automatically', 'When the conversation memory gets full, StarkLLM writes a summary of the older part for the AI.', sw(true, 'Summarize long chats automatically')))
    + experts('AI provider, temperature, answer length, context size', open && answerExperts()),
  documents: () => sec('Reading', R.scans() + more('Supported File Types', 'PDF, Word, pictures and more'))
    + sec('Letters that come in', more('Letters from a folder', 'For example the folder your scanner saves to', T('{count} folder', { count: 1 })) + more('Letters from e-mail', 'Takes the attachments of the e-mails you choose', T('No e-mail account yet.')))
    + sec('Letters you write', more('Your details for letters', 'Your name and address, as the sender of reply letters', T('Filled in')))
    + sec('Finding things', row('Better search with a reranker (optional)', 'A second search step on this PC that puts the most fitting passages first', `<span class="state ok">${T('Installed and in use.')}</span>${btn('Remove')}`))
    + experts('Hybrid search, query rewriting, context compression'),
  privacy: () => modeCards() + permissions() + activity(),
  // what is found for "backup": single settings, not only pages; the words come from today's texts
  search: () => {
    const hit = (s) => s.replace(/(backups?)/gi, '<mark>$1</mark>');
    const g = (name, icon, rows) => `<section class="sec"><h2 class="from">${ic(icon, 16)}${T(name)}</h2><div class="rows">${rows.map(([t, h, e]) => `<button class="row"><span class="txt"><b>${hit(T(t))}</b><small>${hit(T(h))}</small></span>${e ? `<span class="tag">${T('For experts')}</span>` : ''}${ic('chevron-right', 18, 'go flip')}</button>`).join('')}</div></section>`;
    return g('Protection and backup', 'lock', [['Automatic backup', 'Once a week, encrypted, into a folder you choose'], ['Make a backup', 'One file with all your documents, chats and settings, locked with a passphrase you choose'], ['Test a backup file', 'Checks a file; your data is not changed'], ['Restore from a backup', 'Replaces your current data; the file is tested first'], ['Older backup (.zip)', 'Export and import without a passphrase', 1]])
      + g('Apps and tools', 'plug', [['Your own n8n', 'Backups by workflow: restore an earlier version of a workflow']])
      + g('Phone', 'smartphone', [['This phone may: ask, send and manage this PC', 'Also starts a backup now']]);
  },
};

// audit=1: contrast below 4.5:1 (3:1 for large text), cut text, text outside the window, missing Persian texts (tools/shots.mjs)
function audit() {
  const cv = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
  const rgba = (c) => { cv.clearRect(0, 0, 1, 1); cv.fillStyle = c; cv.fillRect(0, 0, 1, 1); const d = cv.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3] / 255]; };
  const over = (a, b) => [0, 1, 2].map((k) => a[k] * a[3] + b[k] * (1 - a[3])).concat(1);
  const lum = (c) => { const f = c.slice(0, 3).map((v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }); return 0.2126 * f[0] + 0.7152 * f[1] + 0.0722 * f[2]; };
  const out = [];
  for (const e of document.body.querySelectorAll('*')) {
    if (e.closest('svg, script, .behind')) continue;
    const r = e.getBoundingClientRect();
    const text = [...e.childNodes].filter((c) => c.nodeType === 3).map((c) => c.data.trim()).join('');
    if (!text || !r.width) continue;
    const s = getComputedStyle(e);
    const stack = [];
    for (let p = e; p; p = p.parentElement) { const b = rgba(getComputedStyle(p).backgroundColor); stack.push(b); if (b[3] === 1) break; }
    let bg = [255, 255, 255, 1];
    for (const b of stack.reverse()) bg = over(b, bg);
    const a = lum(over(rgba(s.color), bg)); const b = lum(bg);
    const ratio = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
    const px = parseFloat(s.fontSize);
    if (ratio < (px >= 24 || (px >= 18.66 && Number(s.fontWeight) >= 700) ? 3 : 4.5)) out.push(`contrast ${ratio.toFixed(2)} "${text.slice(0, 30)}"`);
    let box = e;
    while (box && getComputedStyle(box).display === 'inline') box = box.parentElement;
    if (box.scrollWidth > box.clientWidth + 1) out.push(`cut "${text.slice(0, 40)}"`);
    if (r.left < -1 || r.right > innerWidth + 1 || r.bottom > innerHeight + 1) out.push(`outside "${text.slice(0, 40)}"`);
  }
  for (const m of missing) out.push(`no Persian text: ${m}`);
  document.body.insertAdjacentHTML('beforeend', `<pre id="audit">${esc(out.join('\n'))}\n[end]</pre>`);
}
