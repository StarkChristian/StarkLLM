/* One engine for the three samples; V is 'A', 'B' or 'C' (set by build.mjs). A drawing, not code of the app. */
const P = new URLSearchParams(location.search);
const O = {
  chat: P.get('chat') || 'long', theme: P.get('theme') || 'doodle-night', lang: P.get('lang') || 'en', width: P.get('width') || 'full',
  grown: P.get('grown') === '1', touch: P.get('touch') === '1',
  rm: P.get('rm') === '1' || matchMedia('(prefers-reduced-motion: reduce)').matches,
};
const PINNED = { long: [10, 44], short: [2], two: [] };
const $ = (s, r = document) => r.querySelector(s);
const el = (tag, cls, html) => { const e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; };
const esc = (s) => s.replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const I = {
  list: '<path d="M9 6h12M9 12h12M9 18h12"/><circle cx="4" cy="6" r="1"/><circle cx="4" cy="12" r="1"/><circle cx="4" cy="18" r="1"/>',
  pin: '<path d="M12 17v5M9 4h6v7l3 3v3H6v-3l3-3z"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="m21 21-4.5-4.5"/>',
  x: '<path d="M18 6 6 18M6 6l12 12"/>',
  up: '<path d="m18 15-6-6-6 6"/>',
  down: '<path d="m6 9 6 6 6-6"/>',
  chat: '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
  grid: '<path d="M3 3h7v9H3zM14 3h7v5h-7zM14 12h7v9h-7zM3 16h7v5H3z"/>',
  inbox: '<path d="M22 12h-6l-2 3h-4l-2-3H2M5.500 5 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.500-7z"/>',
  db: '<ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14c0 1.700 4 3 9 3s9-1.300 9-3V5M3 12c0 1.700 4 3 9 3s9-1.300 9-3"/>',
  cog: '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M19 5l-2 2M7 17l-2 2"/>',
  dl: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3"/>',
  file: '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7zM14 2v6h6M16 13H8M16 17H8"/>',
  copy: '<rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
  redo: '<path d="M3 12a9 9 0 0 1 15-6.700L21 8M21 3v5h-5M21 12a9 9 0 0 1-15 6.700L3 16M3 21v-5h5"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  mic: '<rect x="9" y="2" width="6" height="12" rx="3"/><path d="M19 10v1a7 7 0 0 1-14 0v-1M12 18v4"/>',
  send: '<path d="M22 2 11 13M22 2l-7 20-4-9-9-4z"/>',
  menu: '<path d="M4 6h16M4 12h16M4 18h16"/>',
};
const ic = (name) => `<svg class="i" viewBox="0 0 24 24" aria-hidden="true">${I[name]}</svg>`;

let T, loc, QS, DAYS, pins, n, cur = 0, rows = [], hot = -1, rowH = 24, openDay = -1, closeTimer, panelFrom = null, lastPointer = 'mouse';
const nf = (x) => new Intl.NumberFormat(loc, { useGrouping: false }).format(x);
const fill = (s, o) => s.replace(/\{(\w+)\}/g, (_, k) => o[k]);
const date = (opt) => (d) => new Intl.DateTimeFormat(loc, opt).format(d);
const dayShort = (d) => date({ day: 'numeric', month: 'short' })(d);
const dayLong = (d) => date({ weekday: 'long', day: 'numeric', month: 'long' })(d);
const time = (d) => date({ hour: '2-digit', minute: '2-digit' })(d);
const isToday = (d) => d.toDateString() === new Date('2026-12-19T12:00').toDateString();

function load() {
  T = TEXTS[O.lang].ui; loc = O.lang === 'fa' ? 'fa-IR' : 'en-GB';
  QS = []; DAYS = [];
  TEXTS[O.lang].days.forEach((d, di) => {
    const start = new Date(d.at.replace(' ', 'T'));
    DAYS.push({ d: start, from: QS.length, qs: [] });
    d.qs.forEach(([q, a], k) => { DAYS[di].qs.push(QS.length); QS.push({ i: QS.length, q, a, di, at: new Date(+start + k * 4 * 60000) }); });
  });
  const want = { long: QS.length, short: 4, two: 2 }[O.chat];
  QS = QS.slice(0, want);
  DAYS = DAYS.filter((d) => d.from < want).map((d) => ({ ...d, qs: d.qs.filter((i) => i < want) }));
  n = QS.length; pins = new Set(PINNED[O.chat]);
}

function page() {
  const r = document.documentElement; r.lang = O.lang; r.dir = O.lang === 'fa' ? 'rtl' : 'ltr'; r.dataset.theme = O.theme;
  document.body.className = `v${V}${O.rm || P.get('embed') ? ' rm' : ''}`;
  if (P.get('embed')) document.body.dataset.embed = 1;
  const app = $('.app'); app.dataset.width = O.width;
  if (P.get('side') === '0') app.dataset.side = 0;
  if (P.get('col')) app.style.setProperty('--chat-col', `${P.get('col')}px`);
  $('.side').innerHTML = `<div class="brand"><i></i><span>StarkLLM</span></div><div class="find">${ic('search')} ${T.find}</div>
    <div class="nav"><div>${ic('grid')} ${T.dash}</div><div>${ic('inbox')} ${T.inbox}</div><div class="on">${ic('chat')} ${T.chat}</div><div>${ic('db')} ${T.kb}</div><div>${ic('cog')} ${T.set}</div></div>
    <div class="lab">${T.chats}</div><div class="chats"><div class="on">${T.c1}</div><div>${T.c2}</div><div>${T.c3}</div></div><div class="model">${T.model}<bdi>qwen3:14b</bdi></div>`;
  $('.tb').innerHTML = `<span class="tool">${ic('menu')}</span><i></i><span>StarkLLM</span><span class="sp"></span><button class="tool fold" hidden>${ic('list')}</button>`;
  $('.tools').innerHTML = `<button class="tool fold" hidden>${ic('list')}</button><span class="tool">${ic('file')}</span><span class="tool">${ic('dl')}</span>`;
  $('.box').innerHTML = `<div class="card"><div class="ph">${T.ph}</div><div class="r">${ic('plus')}<span class="sw"><i></i>${T.kb}</span>${O.width === 'phone' ? '' : `<span class="sw"><i></i>${T.web}</span>`}<span class="sp"></span>${ic('mic')}<span class="send">${ic('send')}</span></div></div><div class="note">${T.note}</div>`;
  const box = $('.msgs'); box.innerHTML = ''; box.setAttribute('aria-label', T.conv);
  let day = -1;
  for (const m of QS) {
    if (m.di !== day) { day = m.di; box.append(el('div', 'daysep', isToday(m.at) ? T.today : dayLong(m.at))); }
    const u = el('div', 'm u', `<div class="c" dir="auto"><p>${esc(m.q)}</p></div>`); u.id = `q${m.i}`; u.tabIndex = -1; box.append(u);
    const extra = m.i % 3 === 0 ? `<p>${T.more1}</p><span class="src">${ic('db')} ${T.src}</span>` : m.i % 3 === 1 ? `<p>${T.more2}</p>` : '';
    box.append(el('div', 'm a', `<div class="av"><i></i></div><div class="c"><p dir="auto">${esc(m.a)}</p>${extra}<div class="act">${ic('copy')}${ic('pin')}${ic('redo')}${ic('dl')}</div></div>`));
  }
  box.onscroll = onScroll;
  document.querySelectorAll('.fold').forEach((b) => listButton(b));
}
function listButton(b) {
  b.title = T.questions; b.setAttribute('aria-label', fill(T.openList, { n: nf(n) })); b.setAttribute('aria-haspopup', 'dialog'); b.setAttribute('aria-expanded', 'false');
  b.onclick = () => ($('.panel').hidden ? openPanel(b) : closePanel(true));
}

/* ---- which rows the strip shows ---- */
const GROUP_FROM = 13;
function makeRows() {
  if (V === 'B') {
    const every = n + DAYS.length <= Math.floor(($('.chat').clientHeight - 40) / 24);
    return DAYS.flatMap((d, di) => {
      const open = every || di === openDay;
      return [{ t: 'day', di, open }, ...(open ? d.qs.map((i) => ({ t: 'q', i })) : [])];
    });
  }
  if (V === 'C' && n >= GROUP_FROM) {
    const size = Math.ceil(n / 10); const out = [];
    for (let a = 0; a < n; a += size) out.push({ t: 'g', a, b: Math.min(n, a + size) - 1 });
    return out;
  }
  return QS.map((m) => ({ t: 'q', i: m.i }));
}
const has = (r, i) => (r.t === 'q' ? r.i === i : r.t === 'g' ? i >= r.a && i <= r.b : !r.open && QS[i].di === r.di);
const first = (r) => (r.t === 'q' ? r.i : r.t === 'g' ? r.a : DAYS[r.di].from);
const view = () => $('.view');
const dotsOf = () => [...document.querySelectorAll('.dot')];

function strip() {
  const nav = $('.dots'), chat = $('.chat'); rows = []; hidePreview();
  $('.msgs').classList.toggle('mid', chat.clientWidth <= 1030 && O.width !== 'phone' && !P.get('col'));
  const a = $('.m.a').getBoundingClientRect(), b = chat.getBoundingClientRect(), rtl = document.documentElement.dir === 'rtl';
  const free = rtl ? b.right - a.right : a.left - b.left;           // the free space beside the column
  const show = n >= 3, fold = show && free < 56;                    // too little space: one button instead of the dots
  document.body.classList.toggle('slim', free < 118);
  document.querySelectorAll('.fold').forEach((x) => { x.hidden = !fold; });
  nav.innerHTML = ''; nav.hidden = !show || fold;
  if (nav.hidden) return;
  nav.setAttribute('aria-label', T.questions);
  rows = makeRows();
  const grouped = rows[0].t === 'g'; document.body.classList.toggle('grouped', grouped); rowH = grouped ? 32 : 24;
  const room = chat.clientHeight - 32 - (V === 'C' ? 60 : 0);
  let cap = Math.floor(room / rowH); const more = rows.length > cap; if (more) cap = Math.floor((room - 48) / rowH);
  const host = V === 'C' ? nav.appendChild(el('div', 'cap')) : nav;
  if (V === 'C') { const l = el('button', 'lst', ic('list')); listButton(l); host.append(l); }
  const up = el('button', 'more up'), dn = el('button', 'more dn'), list = el('ul', 'view');
  [[up, -1], [dn, 1]].forEach(([x, dir]) => { x.tabIndex = -1; x.onclick = () => list.scrollBy({ top: dir * (cap - 2) * rowH, behavior: O.rm ? 'auto' : 'smooth' }); });
  list.style.height = `${Math.min(rows.length, cap) * rowH}px`; list.style.setProperty('--len', `${rows.length * rowH}px`);
  rows.forEach((r, k) => {
    const d = el('button', 'dot', '<i></i>'); d.type = 'button'; d.dataset.r = k; d.tabIndex = -1;
    let name;
    if (r.t === 'q') { name = fill(T.dotName, { i: nf(r.i + 1), n: nf(n), q: QS[r.i].q }); if (pins.has(r.i)) { d.classList.add('pin'); name += `, ${T.pinned}`; } }
    if (r.t === 'g') { name = fill(T.groupName, { a: nf(r.a + 1), b: nf(r.b + 1), n: nf(n), q: QS[r.a].q }); d.setAttribute('aria-haspopup', 'dialog'); if ([...pins].some((p) => p >= r.a && p <= r.b)) d.classList.add('pin'); }
    if (r.t === 'day') {
      const day = DAYS[r.di]; name = fill(T.dayName, { d: dayLong(day.d), n: nf(day.qs.length) });
      d.classList.add('day'); if (r.open) d.classList.add('open');
      d.innerHTML = `<i>${r.open ? '' : nf(day.qs.length)}</i><span>${isToday(day.d) ? T.today : dayShort(day.d)}</span>`;
    }
    d.setAttribute('aria-label', name);
    d.onclick = (e) => press(k, e);
    d.onfocus = () => { if (d.matches(':focus-visible') && hot !== k) { grow(k); preview(k); } };
    d.onblur = later;
    const li = el('li'); li.append(d); list.append(li);
  });
  if (more) host.append(up);
  host.append(list);
  if (more) host.append(dn);
  list.onscroll = edges;
  list.onpointerdown = (e) => { lastPointer = e.pointerType; };
  list.onpointermove = (e) => {
    if (e.pointerType === 'touch' || O.touch) return;
    const y = (e.clientY - list.getBoundingClientRect().top + list.scrollTop) / rowH, k = Math.floor(y);
    if (k < 0 || k >= rows.length) return;
    clearTimeout(closeTimer); grow(k, y - 0.5); if (k !== hot || $('.pv').hidden) preview(k);
  };
  list.onpointerleave = later;
  mark(true);
}

/* ---- growing ---- */
function grow(k, at = k) {
  dotsOf().forEach((d, j) => {
    const x = Math.abs(j - at), day = d.classList.contains('day'); let s = 1;
    if (k >= 0) {
      if (V === 'A') s = O.rm ? (j === k ? 2.6 : 1) : 1 + 1.6 * Math.exp(-(x * x) / 3);
      else if (j === k) s = day ? (rows[j].open ? 1.3 : 1.12) : rows[j].t === 'g' ? 1.6 : V === 'B' ? 1.75 : 2.4;
    }
    if (d.hasAttribute('aria-current') && rows[j].t === 'q') s = Math.max(s, V === 'B' ? 1.25 : 1.6);
    if (j !== k && d.classList.contains('pin')) s = Math.min(s, 1.5);       // its ring needs room
    d.dataset.s = s; d.classList.toggle('grown', j === k);
  });
  edges();
}
/* the last dots at an end are smaller when more follow behind it, and the number beside the arrow says how many */
function edges() {
  const v = view(); if (!v) return;
  const a = v.scrollTop / rowH, b = (v.scrollTop + v.clientHeight) / rowH, all = rows.length;
  dotsOf().forEach((d, j) => {
    let f = 1;
    if (a > 0.4) f = Math.min(f, j < a + 0.9 ? 0.5 : j < a + 1.9 ? 0.75 : 1);
    if (b < all - 0.4) f = Math.min(f, j > b - 1.9 ? 0.5 : j > b - 2.9 ? 0.75 : 1);
    if (d.classList.contains('grown') || d.classList.contains('day') || d.hasAttribute('aria-current')) f = 1;
    d.querySelector('i').style.setProperty('--s', (Number(d.dataset.s) || 1) * f);
  });
  const up = $('.more.up'), dn = $('.more.dn'); if (!up) return;
  const count = (l) => l.reduce((s, r) => s + (r.t === 'q' ? 1 : r.t === 'g' ? r.b - r.a + 1 : r.open ? 0 : DAYS[r.di].qs.length), 0);
  for (const [x, icon, c, text] of [[up, 'up', count(rows.slice(0, Math.round(a))), T.above], [dn, 'down', count(rows.slice(Math.round(b))), T.below]]) {
    x.innerHTML = `${ic(icon)}${nf(c)}`; x.classList.toggle('off', !c); x.title = fill(text, { n: nf(c) }); x.setAttribute('aria-label', x.title);
  }
}

/* ---- where the reader is ---- */
/* after a jump the chosen question stays marked until the reader scrolls (the last ones cannot reach the top) */
let held = -1;
for (const x of ['wheel', 'touchmove', 'pointerdown', 'keydown']) document.addEventListener(x, () => { held = -1; }, { passive: true, capture: true });
function onScroll() {
  if (held >= 0) { if (cur !== held) { cur = held; mark(false); } return; }
  const box = $('.msgs'), line = box.getBoundingClientRect().top + 90; let c = 0;
  if (box.scrollTop + box.clientHeight >= box.scrollHeight - 4) c = n - 1;
  else for (const m of QS) { if ($(`#q${m.i}`).getBoundingClientRect().top <= line) c = m.i; else break; }
  if (c !== cur) { cur = c; mark(false); }
}
function mark(now) {
  if (!rows.length) return;
  if (V === 'B' && openDay !== QS[cur].di) {
    openDay = QS[cur].di;
    if (rows.some((r) => r.t === 'day' && !r.open)) { strip(); return; }
  }
  let k = -1;
  dotsOf().forEach((d, j) => {
    const on = has(rows[j], cur);
    if (on) { d.setAttribute('aria-current', 'true'); k = j; } else d.removeAttribute('aria-current');
    d.tabIndex = on ? 0 : -1; d.classList.toggle('past', first(rows[j]) <= cur);
    if (rows[j].t === 'g') d.style.setProperty('--pc', `${((cur - rows[j].a + 1) / (rows[j].b - rows[j].a + 1)) * 100}%`);
  });
  const v = view(); v.style.setProperty('--fill', `${Math.max(0, k) * rowH}px`);
  if (hot < 0 || now) v.scrollTo({ top: Math.round((k + 0.5 - v.clientHeight / rowH / 2)) * rowH, behavior: now || O.rm ? 'auto' : 'smooth' });
  grow(hot);
}
function jump(i, focus) {
  hidePreview(); closePanel(); held = i;
  const u = $(`#q${i}`); u.scrollIntoView({ block: 'start', behavior: O.rm ? 'auto' : 'smooth' });
  u.classList.add('hit'); setTimeout(() => u.classList.remove('hit'), 1600);
  if (focus) u.focus({ preventScroll: true });
  onScroll();
}
function press(k, e) {
  const r = rows[k], byKey = e.detail === 0;
  if (!byKey && (O.touch || lastPointer === 'touch') && hot !== k) { grow(k); preview(k); return; }   // the first tap shows, the second goes
  if (r.t === 'g') { openPanel($('.lst'), r); return; }
  jump(first(r), byKey);
}

/* ---- the preview ---- */
const rowHtml = (m, q = '') => `<button type="button" class="row${pins.has(m.i) ? ' pinned' : ''}" data-i="${m.i}"${m.i === cur ? ' aria-current="true"' : ''}><div class="q" dir="auto">${hl(m.q, q)}</div><div class="ans" dir="auto">${hl(m.a, q)}</div>${pins.has(m.i) ? `${ic('pin')}<span class="sr">${T.pinned}</span>` : ''}</button>`;
function preview(k) {
  clearTimeout(closeTimer); hot = k;
  const r = rows[k], pv = $('.pv'), d = dotsOf()[k], v = view(), top0 = d.parentNode.offsetTop;
  if (top0 < v.scrollTop || top0 + rowH > v.scrollTop + v.clientHeight) v.scrollTop = Math.round((top0 - v.clientHeight / 2) / rowH) * rowH;
  pv.className = 'pv'; pv.onclick = null;
  if (r.t === 'q') {
    const m = QS[r.i];
    pv.innerHTML = `<div class="h"><span>${fill(T.head, { i: nf(m.i + 1), n: nf(n) })}</span><span>${isToday(m.at) ? T.today : dayShort(m.at)}${O.lang === 'fa' ? '\u060c' : ','} ${time(m.at)}</span>${pins.has(m.i) ? `<span class="p">${ic('pin')} ${T.pinned}</span>` : ''}</div><div class="q" dir="auto">${esc(m.q)}</div><div class="ans" dir="auto">${esc(m.a)}</div>${O.touch ? `<div class="tap">${T.tap}</div>` : ''}`;
    pv.onclick = () => jump(m.i);
  } else {
    const list = r.t === 'g' ? QS.slice(r.a, r.b + 1) : DAYS[r.di].qs.slice(0, 4).map((i) => QS[i]);
    const head = r.t === 'g' ? fill(T.groupHead, { a: nf(r.a + 1), b: nf(r.b + 1), n: nf(n) }) : `${dayLong(DAYS[r.di].d)}</span><span>${fill(T.count, { n: nf(DAYS[r.di].qs.length) })}`;
    pv.classList.add('list'); pv.innerHTML = `<div class="h"><span>${head}</span></div>${list.map((m) => rowHtml(m)).join('')}`;
    pv.querySelectorAll('.row').forEach((b) => { b.tabIndex = -1; b.onclick = () => jump(Number(b.dataset.i)); });
  }
  pv.hidden = false;
  const c = $('.chat').getBoundingClientRect(), y = d.getBoundingClientRect().top + rowH / 2 - c.top;
  pv.style.insetInlineStart = `${V === 'B' && r.t === 'q' ? 54 : V === 'B' ? $('.dots').offsetWidth + 10 : 62}px`;
  const top = Math.max(10, Math.min(y - (r.t === 'q' ? 40 : pv.offsetHeight / 2), c.height - pv.offsetHeight - 10));
  pv.style.top = `${top}px`; pv.style.setProperty('--ay', `${Math.max(16, Math.min(y - top, pv.offsetHeight - 16))}px`);
}
function hidePreview() { clearTimeout(closeTimer); hot = -1; $('.pv').hidden = true; if (rows.length) grow(-1); }
function later() { clearTimeout(closeTimer); closeTimer = setTimeout(() => { if (!O.grown) hidePreview(); }, 220); }
function focusRow(k) { const d = dotsOf()[k]; if (!d) return; dotsOf().forEach((x) => { x.tabIndex = -1; }); d.tabIndex = 0; d.focus({ preventScroll: true }); grow(k); preview(k); }

/* ---- the list with the search ---- */
const SAME = { '\u064a': '\u06cc', '\u0643': '\u06a9', '\u200c': ' ' };                  // Arabic and Persian forms of a letter
const norm = (s) => s.toLowerCase().replace(/[\u064a\u0643\u200c]/g, (c) => SAME[c]);   // keeps the length, so places stay right
function hl(s, q) { const at = q ? norm(s).indexOf(norm(q)) : -1; return at < 0 ? esc(s) : `${esc(s.slice(0, at))}<mark>${esc(s.slice(at, at + q.length))}</mark>${esc(s.slice(at + q.length))}`; }
function openPanel(from, group) {
  hidePreview(); panelFrom = from;
  const p = $('.panel'); p.setAttribute('aria-label', T.questions);
  p.innerHTML = `<div class="top"><h2>${T.questions} <span>(${nf(n)})</span></h2><button type="button" class="x" aria-label="${T.close}" title="${T.close}">${ic('x')}</button></div><label class="s">${ic('search')}<span class="sr">${T.search}</span><input type="search" placeholder="${T.search}"></label><div class="sr" role="status"></div><div class="rows"></div>`;
  const input = $('input', p), out = $('.rows', p);
  const draw = () => {
    const q = input.value.trim(), found = QS.filter((m) => !q || norm(`${m.q}\n${m.a}`).includes(norm(q))); let day = -1, h = '';
    for (const m of found) { if (m.di !== day) { day = m.di; h += `<div class="d">${isToday(m.at) ? T.today : dayLong(m.at)}</div>`; } h += rowHtml(m, q); }
    out.innerHTML = h || `<div class="none">${T.none}</div>`; $('[role=status]', p).textContent = q ? fill(T.count, { n: nf(found.length) }) : '';
    out.querySelectorAll('.row').forEach((b) => { b.onclick = (e) => jump(Number(b.dataset.i), e.detail === 0); });
  };
  input.oninput = draw; $('.x', p).onclick = () => closePanel(true);
  p.hidden = false; from.setAttribute('aria-expanded', 'true');
  p.style.cssText = !from.classList.contains('tool') ? 'inset-inline-start:64px;top:12px' : O.width === 'phone' ? 'inset-inline:12px;top:8px;width:auto' : 'inset-inline-end:70px;top:12px';
  input.value = P.get('q') || ''; draw();
  const target = $(`.row[data-i="${group ? group.a : cur}"]`, out); if (target) out.scrollTop = target.offsetTop - 32;
  input.focus({ preventScroll: true });
}
function closePanel(back) {
  const p = $('.panel'); if (p.hidden) return;
  p.hidden = true; if (!panelFrom) return;
  panelFrom.setAttribute('aria-expanded', 'false'); if (back) panelFrom.focus();
}

document.addEventListener('keydown', (e) => {
  const p = $('.panel'), a = document.activeElement;
  if (e.key === 'Escape') { if (!p.hidden) closePanel(true); else hidePreview(); return; }
  if (!p.hidden && p.contains(a) && ['ArrowDown', 'ArrowUp'].includes(e.key)) {
    const l = [$('input', p), ...p.querySelectorAll('.row')], to = l[l.indexOf(a) + (e.key === 'ArrowDown' ? 1 : -1)];
    if (to) { e.preventDefault(); to.focus(); }
    return;
  }
  if (!a || !a.classList.contains('dot')) return;
  const k = Number(a.dataset.r), to = { ArrowDown: k + 1, ArrowUp: k - 1, PageDown: k + 10, PageUp: k - 10, Home: 0, End: rows.length - 1 }[e.key];
  if (to !== undefined) { e.preventDefault(); focusRow(Math.max(0, Math.min(rows.length - 1, to))); }
});
document.addEventListener('pointerdown', (e) => {
  if (!e.target.closest('.panel,.dots,.fold')) closePanel();
  if (!e.target.closest('.dots,.pv,.demo')) hidePreview();
});

function force() {
  if (!O.grown || !rows.length) return;
  let k = P.has('hover') ? Number(P.get('hover')) : Math.max(0, rows.findIndex((r) => has(r, cur)) - 3);
  k = Math.min(k, rows.length - 1); grow(k); preview(k);
}
function start() {
  load(); page(); held = -1;
  cur = Math.min(n - 1, P.has('cur') ? Number(P.get('cur')) : O.chat === 'long' ? 47 : 1); openDay = QS[cur].di;
  strip(); $(`#q${cur}`).scrollIntoView({ block: 'start' }); onScroll(); strip(); force();
  if (P.get('panel')) openPanel($('.lst') || $(O.width === 'phone' ? '.tb .fold' : '.tools .fold'));
}
for (const s of document.querySelectorAll('.demo [name]')) {
  if (s.type === 'checkbox') s.checked = O[s.name]; else s.value = O[s.name];
  s.onchange = () => { O[s.name] = s.type === 'checkbox' ? s.checked : s.value; ['hover', 'cur', 'panel', 'q'].forEach((x) => P.delete(x)); closePanel(); start(); };
}
$('.pv').onpointerenter = () => clearTimeout(closeTimer);
$('.pv').onpointerleave = later;
addEventListener('resize', () => { if (QS) { strip(); force(); } });
start();
