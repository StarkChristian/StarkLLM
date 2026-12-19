/* eslint-disable no-unused-vars -- tools/build.mjs puts this file and one draft into one script; the draft uses these names */
// Shared parts of the three browser drafts (design only, nothing here is app code). All sites, names and prices are made up.
// Address parameters: view=start|work|ask|panel|app, theme=light|dark, lang=en|fa, shot=1 hides the switcher.
const Q = new URLSearchParams(location.search);
const VIEW = Q.get('view') || 'start';
const THEME = Q.get('theme') || 'light';
const LANG = Q.get('lang') || 'en';
const missing = new Set();
const t = (s) => { if (LANG !== 'fa') return s; if (!(s in FA)) missing.add(s); return FA[s] || s; };
// digits of the language; a decimal point between digits too
const n = (s) => (LANG !== 'fa' ? String(s) : String(s).replace(/(\d)\.(\d)/g, '$1\u066b$2').replace(/\d/g, (d) => String.fromCharCode(0x6f0 + Number(d))));
const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;');

const PATHS = {
  back: '<path d="M19 12H5M11 18l-6-6 6-6"/>',
  fwd: '<path d="M5 12h14M13 6l6 6-6 6"/>',
  reload: '<path d="M20 11a8 8 0 1 0-2.3 6.2"/><path d="M20 4.5V11h-6.5"/>',
  home: '<path d="M4 11l8-7 8 7"/><path d="M6 9.5V20h12V9.5"/>',
  lock: '<rect x="5" y="11" width="14" height="9.5" rx="2.5"/><path d="M8 11V7.5a4 4 0 0 1 8 0V11"/>',
  star: '<path d="M12 3.5l2.6 5.4 5.9.8-4.3 4.1 1.1 5.9-5.3-2.8-5.3 2.8 1.1-5.9-4.3-4.1 5.9-.8z"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  x: '<path d="M17 7L7 17M7 7l10 10"/>',
  dots: '<circle cx="12" cy="5" r=".9"/><circle cx="12" cy="12" r=".9"/><circle cx="12" cy="19" r=".9"/>',
  clock: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
  down: '<path d="M12 4v11M7 10.5l5 5 5-5M5 20h14"/>',
  search: '<circle cx="11" cy="11" r="6.5"/><path d="M20 20l-4.3-4.3"/>',
  ext: '<path d="M14 4h6v6M20 4l-9 9"/><path d="M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>',
  pause: '<path d="M8 5v14M16 5v14"/>',
  stop: '<rect x="5" y="5" width="14" height="14" rx="3"/>',
  chat: '<path d="M4 5.5h16v11H10l-4.5 4v-4H4z"/>',
  check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
  folder: '<path d="M3.5 6h6l2 2.5h9V19h-17z"/>',
  globe: '<circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5c5 5 5 12 0 17M12 3.5c-5 5-5 12 0 17"/>',
  shield: '<path d="M12 3.5l7 2.5v5.5c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9V6z"/><path d="M9 12l2 2 4-4"/>',
  side: '<rect x="3.5" y="5" width="17" height="14" rx="2.5"/><path d="M9.5 5v14"/>',
  file: '<path d="M6 3.5h8l4 4v13H6z"/><path d="M14 3.5v4h4"/>',
  dash: '<rect x="4" y="4" width="7" height="9" rx="1"/><rect x="13" y="4" width="7" height="5" rx="1"/><rect x="13" y="11" width="7" height="9" rx="1"/><rect x="4" y="15" width="7" height="5" rx="1"/>',
  inbox: '<path d="M4 13h4l1.5 3h5l1.5-3h4"/><path d="M6.5 5h11L20 13v6H4v-6z"/>',
  db: '<ellipse cx="12" cy="6" rx="7" ry="2.5"/><path d="M5 6v12c0 3.3 14 3.3 14 0V6M5 12c0 3.3 14 3.3 14 0"/>',
  gear: '<path d="M4 7h9M17 7h3M4 17h3M11 17h9"/><circle cx="15" cy="7" r="2"/><circle cx="9" cy="17" r="2"/>',
  send: '<path d="M20 4L10 14M20 4l-6 16-4-6-6-4z"/>',
  stack: '<path d="M5 8.5h14V20H5zM7 5.5h10M9 3h6"/>',
  min: '<path d="M6 12h12"/>',
  max: '<rect x="6.5" y="6.5" width="11" height="11" rx="1"/>',
};
const ic = (name, size = 18, cls = '') => `<svg class="ic ${['back', 'fwd', 'send'].includes(name) ? 'flip' : ''} ${cls}" width="${size}" height="${size}" viewBox="0 0 24 24" aria-hidden="true">${PATHS[name]}</svg>`;
const btn = (name, label, cls = '', size = 18) => `<button class="ib ${cls}" title="${t(label)}" aria-label="${t(label)}">${ic(name, size)}</button>`;

// made-up sites with made-up icons; one has none and shows the fallback, the first letter of its address
const SITES = {
  bahn: { name: 'Talbahn', host: 'talbahn.example', bg: '#0b7a53', icon: '<path d="M10 8h12a3 3 0 0 1 3 3v8a3 3 0 0 1-3 3H10a3 3 0 0 1-3-3v-8a3 3 0 0 1 3-3z" fill="#fff"/><path d="M10 11h12v5H10z" fill="#0b7a53"/><circle cx="11.5" cy="19" r="1.3" fill="#0b7a53"/><circle cx="20.5" cy="19" r="1.3" fill="#0b7a53"/><path d="M9 26l3-4M23 26l-3-4" stroke="#fff" stroke-width="2"/>' },
  post: { name: 'Postkasten Mail', host: 'postkasten.example', bg: '#0e7490', icon: '<rect x="6" y="9" width="20" height="14" rx="2.5" fill="#fff"/><path d="M7 11l9 7 9-7" stroke="#0e7490" stroke-width="2" fill="none"/>' },
  wetter: { name: 'Nordlicht Weather', host: 'nordlicht.example', bg: '#1e3a6e', icon: '<circle cx="12.5" cy="13" r="5" fill="#ffd166"/><path d="M11 24a4.5 4.5 0 0 1 .6-9 6 6 0 0 1 11 1.7A3.7 3.7 0 0 1 22.5 24z" fill="#fff"/>' },
  lesen: { name: 'City Library', host: 'stadtlesen.example', bg: '#9f2d20', icon: '<path d="M16 11c-3-2.2-6-2.6-9-2v13c3-.6 6-.2 9 2 3-2.2 6-2.6 9-2V9c-3-.6-6-.2-9 2z" fill="#fff"/><path d="M16 11v13" stroke="#9f2d20" stroke-width="1.6"/>' },
  rezept: { name: 'Rezeptheft Recipes', host: 'rezeptheft.example', bg: '#e8590c', icon: '<path d="M8 14h16v6a4 4 0 0 1-4 4h-8a4 4 0 0 1-4-4z" fill="#fff"/><path d="M6 16h2M24 16h2" stroke="#fff" stroke-width="2.5"/><path d="M13 11c-1.5-2 1.5-2.5 0-4.5M18.5 11c-1.5-2 1.5-2.5 0-4.5" stroke="#fff" stroke-width="1.8" fill="none"/>' },
  garten: { name: 'Moosgarten', host: 'moosgarten.example', bg: '#4d7c0f', icon: '<path d="M8 23C7 13 13 8 25 8c0 11-5 17-14 15.5" fill="#fff"/><path d="M8 25c2-6 6-10 11-12" stroke="#4d7c0f" stroke-width="1.8" fill="none"/>' },
  velo: { name: 'Velowerk', host: 'velowerk.example', bg: '#facc15', icon: '<circle cx="16" cy="16" r="8.5" stroke="#1c1917" stroke-width="2.6" fill="none"/><circle cx="16" cy="16" r="2" fill="#1c1917"/><path d="M16 8v16M8 16h16" stroke="#1c1917" stroke-width="1.4"/>' },
  kino: { name: 'Lichtspiel Cinema', host: 'lichtspiel.example', bg: '#be123c', icon: '<rect x="7" y="9" width="18" height="14" rx="2" fill="#fff"/><path d="M14 12.5v7l6-3.5z" fill="#be123c"/>' },
  karte: { name: 'Wegweiser Maps', host: 'wegweiser.example', bg: '#1d6fb8', icon: '<path d="M16 26c-5-6-7-8.6-7-12a7 7 0 0 1 14 0c0 3.4-2 6-7 12z" fill="#fff"/><circle cx="16" cy="14" r="2.8" fill="#1d6fb8"/>' },
  chor: { name: 'Choir on the hill', host: 'bergchor.example', bg: '', icon: '' },
};
const icon = (id, size = 16) => {
  const s = SITES[id];
  if (!s.icon) return `<span class="si letter" style="width:${size}px;height:${size}px;font-size:${Math.round(size * 0.62)}px;border-radius:${size * 0.25}px">${s.host[0].toUpperCase()}</span>`;
  return `<svg class="si" width="${size}" height="${size}" viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="8" fill="${s.bg}"/>${s.icon}</svg>`;
};
// the address: the part of the host that names the owner of the site stands out, the rest is quieter
const address = (id, before = '', path = '') => `<bdi class="addr" dir="ltr"><span>${before}</span><b>${SITES[id].host}</b><span>${esc(path)}</span></bdi>`;
const BAHN = ['bahn', 'tickets.', '/connections?from=aachen&to=cologne&date=2027-01-09'];
const lucy = (size, cls = '') => `<svg class="lucy ${cls}" width="${size}" height="${size}" viewBox="222 0 824 846" aria-hidden="true"><path d="M508 262C508 170 486 110 448 62M633 262C633 170 640 90 660 30M757 262C757 190 770 130 808 80" fill="none" stroke="#f6b800" stroke-width="26" stroke-linecap="round"/><rect x="262" y="258" width="744" height="548" rx="60" fill="#3a84c4" stroke="#0b2340" stroke-width="16"/><circle cx="467" cy="478" r="78" fill="#221d1a"/><circle cx="798" cy="478" r="78" fill="#221d1a"/><circle cx="490" cy="452" r="20" fill="#fff"/><circle cx="821" cy="452" r="20" fill="#fff"/><path d="M551 628C575 690 690 692 716 622" fill="none" stroke="#d6363d" stroke-width="38" stroke-linecap="round"/></svg>`;
// the buttons of the window (Windows draws them itself over the strip: titleBarOverlay of Electron)
const caption = () => `<div class="cap" aria-hidden="true"><span>${ic('min', 15)}</span><span>${ic('max', 14)}</span><span>${ic('x', 17)}</span></div>`;

// ── the state of a web task ──
const STEPS = ['Opens talbahn.example', 'Types Aachen and Cologne', 'Chooses Saturday, 9 January', 'Reads 5 trains', 'Compares the prices', 'Clicks “Select” for the 09:21 train'];
const working = VIEW === 'work';
const asking = VIEW === 'ask';
const task = working || asking;
const QUESTION = 'Lucy has a question. Read and answer it in the chat.';
const taskButtons = () => (asking
  ? `<button class="tb solid">${ic('chat', 16)}${t('Go to the chat')}</button><button class="tb">${ic('stop', 16)}${t('Stop')}</button>`
  : `<button class="tb solid" title="Esc">${ic('pause', 16)}${t('Take over')}</button><button class="tb">${ic('stop', 16)}${t('Stop')}</button>`);
const strip = (extra = '') => (task ? `<section class="strip ${asking ? 'user' : ''}" role="status"><span class="who">${lucy(30)}</span>
  <div class="words"><b>${t(asking ? 'Your turn' : 'Lucy is working in this window')}</b><span>${asking ? t(QUESTION) : `<em>${t('Step')} ${n(6)}</em> ${t(STEPS[5])}`}</span></div>${asking ? '' : `${extra}<time>${n('1:42')}</time>`}${taskButtons()}</section>` : '');

// the sign on the tab a task works in
const mark = (size) => `<span class="mark ${asking ? 'user' : ''}">${lucy(size)}</span>`;

// ── the web page in the window (a made-up railway) ──
const TRAINS = [['08:51', '09:43', '0:52', '23.90'], ['09:21', '10:24', '1:03', '16.40'], ['09:51', '10:43', '0:52', '23.90'], ['10:21', '11:24', '1:03', '18.20'], ['10:51', '11:43', '0:52', '23.90']];
const pointer = () => `<span class="ptr" aria-hidden="true"><i class="ring"></i><svg width="28" height="28" viewBox="0 0 26 26"><path d="M0 0v20l5.2-4.6 3.6 8 4-1.8-3.5-7.8 7-.6z"/></svg><em>Lucy</em></span>`;
const trainRow = (r, k) => `<div class="train ${k === 1 ? 'best' : ''}"><div class="times"><b>${n(r[0])}</b>${ic('fwd', 16)}<b>${n(r[1])}</b></div>
  <div class="dur">${n(r[2])} ${t('hours')}<small>${t('direct')}</small></div>${k === 1 ? `<span class="tag">${t('Best price')}</span>` : '<span class="tag"></span>'}
  <div class="price"><bdi>${n(r[3])} €</bdi></div><span class="sel ${k === 1 && working ? 'aim' : ''}">${t(k === 1 && asking ? 'Selected' : 'Select')}${k === 1 && working ? pointer() : ''}</span></div>`;
const sitePage = () => `<div class="site"><header>${icon('bahn', 34)}<strong>Talbahn</strong><nav><a class="on">${t('Tickets')}</a><a>${t('Timetable')}</a><a>${t('Stations')}</a></nav><a class="basket">${t('Basket')}</a></header>
  <div class="trip">${[['From', 'Aachen'], ['To', 'Cologne'], ['Day', 'Sat, 9 January'], ['Who', '1 adult']].map(([a, b]) => `<div><small>${t(a)}</small><b>${t(b)}</b></div>`).join('')}</div>
  <h1>${t('Aachen to Cologne')}</h1><p class="sub">${t('Saturday, 9 January, in the morning')}</p><div class="trains">${TRAINS.map(trainRow).join('')}</div></div>`;
// the page with the frame of a task: the frame lies beside the page, never in it
const pageBox = () => `<main class="page ${task ? 'framed' : ''} ${asking ? 'user' : ''}"><div class="view">${sitePage()}</div></main>`;

// ── lists for the panels ──
const HISTORY = [['Today'], ['11:04', 'bahn', 'Aachen to Cologne'], ['10:58', 'post', 'Inbox'], ['10:31', 'rezept', 'Lentil soup with lemon'], ['09:47', 'wetter', 'The weekend in Aachen'], ['Yesterday'], ['21:15', 'kino', 'Films this week'], ['20:40', 'lesen', 'Your borrowed books'], ['18:22', 'garten', 'When to plant tulips'], ['17:05', 'chor', 'Rehearsal dates'], ['16:48', 'velo', 'New brake pads: how to']];
const FILES = [['Trail map.zip', 'karte', '38 / 59 MB', 64], ['Ticket Aachen to Cologne.pdf', 'bahn', '184 KB'], ['Lentil soup.pdf', 'rezept', '1.2 MB'], ['Concert poster.png', 'chor', '2.6 MB']];
const hostLine = (id) => `<bdi dir="ltr">${SITES[id].host}</bdi>`;
const historyRows = (who) => HISTORY.map((r) => (r.length === 1 ? `<h3>${t(r[0])}</h3>` : `<div class="row">${icon(r[1], 26)}<div class="txt"><b>${t(r[2])}</b><span>${hostLine(r[1])}</span></div>
  ${who && ['11:04', '09:47'].includes(r[0]) ? `<span class="by">${lucy(14)}${t('opened by Lucy')}</span>` : ''}<time>${n(r[0])}</time>${btn('x', 'Remove', 'sm', 15)}</div>`)).join('');
const sizeText = (x) => n(x).replace('KB', t('KB')).replace('MB', t('MB'));
const fileRows = () => FILES.map((f) => `<div class="row file"><span class="fi">${ic('file', 20)}</span><div class="txt"><b><bdi>${t(f[0])}</bdi></b><span>${hostLine(f[1])} · <bdi>${sizeText(f[2])}</bdi></span>${f[3] ? `<i class="prog"><i style="width:${f[3]}%"></i></i>` : ''}</div>${f[3] ? btn('x', 'Cancel', 'sm', 16) : btn('folder', 'Show in folder', 'sm', 17)}</div>`).join('');
const KEPT = 'Kept on this PC only, encrypted.';
const LOCAL = 'This page is on your PC and loads nothing from the internet. Often used sites stay here too.';
const kept = (text) => `<p class="kept">${ic('shield', 17)}<span>${t(text)}</span></p>`;

// ── StarkLLM's own window: where the button sits (the slots differ per draft) ──
const app = ({ top = '', nav = '', low = '' }) => `<div class="app"><aside><div class="brand"><img src="__LOGO__" width="38" height="38" alt=""><span>StarkLLM</span></div>
  <div class="find">${ic('search', 15)}<span>${t('Search everything')}</span><kbd>Ctrl K</kbd></div>${top}
  <nav><a>${ic('dash')}${t('Dashboard')}</a><a>${ic('inbox')}${t('Inbox')}<i class="cnt">${n(2)}</i></a><a class="on">${ic('chat')}${t('Chat')}</a>${nav}<a>${ic('db')}${t('Knowledge Base')}</a><a>${ic('gear')}${t('Settings')}</a></nav>
  <div class="chats"><h3>${t('Chats')}</h3><a class="on">${t('Train to Cologne')}</a><a>${t('Letter from the insurance')}</a><a>${t('Heating bill')}</a><a>${t('Holiday list')}</a></div><div class="grow"></div>${low}
  <div class="foot"><span class="ok"></span>${t('On this PC')}</div></aside>
  <section class="talk"><header>${t('Train to Cologne')}</header><div class="msgs"><p class="me">${t('Find me a train from Aachen to Cologne on Saturday morning, under 20 €. Put it in the basket.')}</p>
  <div class="card"><div class="ch">${lucy(26)}<b>${t('Web task')}</b><span>${t('waits for you')}</span></div>
  <ul>${STEPS.slice(3).map((s) => `<li>${ic('check', 15)}${t(s)}</li>`).join('')}</ul>
  <div class="ask"><b>${t('Put this ticket in the basket?')}</b><p>${t('09:21 from Aachen, 10:24 in Cologne, 16.40 €')}</p><p class="on-site">${t('Website:')} <bdi dir="ltr">talbahn.example</bdi></p><div><button class="yes">${t('Yes, put it in')}</button><button>${t('No')}</button></div></div></div></div>
  <div class="box">${ic('plus', 20)}<span>${t('Write a message')}</span><i>${ic('send', 18)}</i></div></section></div>`;

function show(html, cls) {
  const d = document.documentElement;
  d.dataset.theme = THEME; d.lang = LANG; d.dir = LANG === 'fa' ? 'rtl' : 'ltr';
  document.title = 'Lucy by StarkLLM';
  document.body.className = `${VIEW === 'app' ? '' : cls} v-${VIEW}`;
  document.body.innerHTML = html;
  if (!Q.get('shot')) {
    const link = (k, v, label) => { const p = new URLSearchParams(Q); p.set(k, v); return `<a class="${{ view: VIEW, theme: THEME, lang: LANG }[k] === v ? 'on' : ''}" href="?${p}">${label}</a>`; };
    document.body.classList.add('switch');
    document.body.insertAdjacentHTML('beforeend', `<div class="sw" dir="ltr">${[['start', 'Start page'], ['work', 'Lucy works'], ['ask', 'Needs you'], ['panel', 'Panel'], ['app', 'Button in StarkLLM']].map((v) => link('view', ...v)).join('')}<i></i>${link('theme', 'light', 'Light')}${link('theme', 'dark', 'Dark')}<i></i>${link('lang', 'en', 'English')}${link('lang', 'fa', 'Persian')}</div>`);
  }
  if (Q.get('audit')) audit();
}

// audit=1: contrast below 4.5:1 (3:1 for large text), cut text and missing translations, written into the page for tools/shots.mjs
function audit() {
  const cv = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
  const rgba = (c) => { cv.clearRect(0, 0, 1, 1); cv.fillStyle = c; cv.fillRect(0, 0, 1, 1); const d = cv.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3] / 255]; };
  const over = (a, b) => [0, 1, 2].map((k) => a[k] * a[3] + b[k] * (1 - a[3])).concat(1);
  const lum = (c) => { const f = c.slice(0, 3).map((v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }); return 0.2126 * f[0] + 0.7152 * f[1] + 0.0722 * f[2]; };
  const out = [];
  for (const e of document.body.querySelectorAll('*')) {
    if (e.closest('svg')) continue;
    const r = e.getBoundingClientRect();
    const text = [...e.childNodes].filter((c) => c.nodeType === 3).map((c) => c.data.trim()).join('');
    if (!text || !r.width || parseFloat(getComputedStyle(e).fontSize) === 0) continue;
    const s = getComputedStyle(e);
    const stack = []; for (let p = e; p; p = p.parentElement) { const b = rgba(getComputedStyle(p).backgroundColor); stack.push(b); if (b[3] === 1) break; }
    let bg = [255, 255, 255, 1]; for (const b of stack.reverse()) bg = over(b, bg);
    const a = lum(over(rgba(s.color), bg)); const b = lum(bg);
    const ratio = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
    const px = parseFloat(s.fontSize); const big = px >= 24 || (px >= 18.66 && Number(s.fontWeight) >= 700);
    if (ratio < (big ? 3 : 4.5)) out.push(`contrast ${ratio.toFixed(2)} "${text.slice(0, 30)}" .${e.className}`);
    if (e.matches('.tt, .chip span')) continue; // a long tab title ends with "...", as in every browser
    if (e.closest('.addr')) { const line = e.closest('.addr').getBoundingClientRect(); if (e.tagName === 'B' && (r.right > line.right || r.left < line.left)) out.push('the host is cut'); continue; }
    let box = e; while (box && getComputedStyle(box).display === 'inline') box = box.parentElement;
    if (box.scrollWidth > box.clientWidth + 1 && getComputedStyle(box).overflowX !== 'visible') out.push(`cut "${text.slice(0, 40)}" .${box.className}`);
    if (r.left < -1 || r.right > innerWidth + 1 || r.bottom > innerHeight + 1) { if (!e.closest('.view, .scroll')) out.push(`outside "${text.slice(0, 40)}"`); }
  }
  for (const m of missing) out.push(`no Persian text: ${m}`);
  document.body.insertAdjacentHTML('beforeend', `<pre id="audit">${esc(out.join('\n'))}\n[end]</pre>`);
}
