// The bar of StarkLLM's browser window (webtask.js): tabs, back, forward, reload/stop, home, the address with zoom and
// the favourite star, what the running task does, the favourites bar, find in page, and the panels for favourites,
// history and downloads. It only asks the desktop app (webtask-bar-preload.js); it has no network and no Node.
// Everything is built with textContent (page titles are not trusted).
/* global setSiteIcons, showStart, showSteps, siteMark, addressParts, LOCKS */
const $ = (id) => document.getElementById(id);
const bar = window.starkllmBar;
let editing = false;
let words = {};
let state = null;
let editFav = '';
let favError = '';
let askClear = false;
let historyQuery = '';
let historyTimer = null;

function el(tag, attrs = {}, ...children) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === 'class') e.className = v;
    else if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (v !== undefined && v !== null && v !== false) e.setAttribute(k, v === true ? '' : v);
  }
  for (const c of children.flat()) if (c != null && c !== false) e.append(c instanceof Node ? c : document.createTextNode(String(c)));
  return e;
}

const ICONS = {
  close: 'M18 6L6 18M6 6l12 12',
  edit: 'M4 20h4L19 9l-4-4L4 16z',
  folder: 'M3 6h6l2 2h10v11H3z',
  search: 'M16 16l5 5M18 10.5a7.5 7.5 0 1 1-15 0a7.5 7.5 0 0 1 15 0z',
};
// a copy of an icon of the page (one path) with another drawing
function icon(name) {
  const svg = $('findClose').firstElementChild.cloneNode(true);
  svg.firstElementChild.setAttribute('d', ICONS[name]);
  return svg;
}

const hostOf = (url) => { try { return new URL(url).hostname.replace(/^www\./, ''); } catch { return ''; } };
const fill = (text, values) => String(text || '').replace(/\{(\w+)\}/g, (m, k) => (k in values ? values[k] : m));

// a click with Ctrl or the middle button opens in a new tab
function openUrl(url, e) {
  bar.act('open-url', { url, newTab: Boolean(e && (e.ctrlKey || e.metaKey || e.button === 1)), background: Boolean(e && e.button === 1) });
}

let tabsShown = '';
function showTabs(s) {
  const list = $('tabList');
  // drawn again only when something of it changed: the keyboard stays on the tab it is on
  const key = JSON.stringify([s.tabs, s.active, s.lang]);
  if (key === tabsShown) return;
  tabsShown = key;
  const held = document.activeElement && document.activeElement.closest && document.activeElement.closest('.tab');
  const focused = held ? Number(held.dataset.id) : 0;
  const step = (id, by) => { const k = s.tabs.findIndex((x) => x.id === id) + by; return s.tabs[(k + s.tabs.length) % s.tabs.length].id; };
  list.setAttribute('aria-label', words.openTabs || '');
  list.replaceChildren(...s.tabs.map((tab) => {
    const mark = siteMark(tab.url, tab.title);
    if (tab.task) mark.className = `site task${tab.task === 'paused' ? ' paused' : ''}`;
    else if (tab.loading) mark.className = 'site loading';
    else if (!tab.url || tab.url === 'about:blank') { mark.className = 'site own'; mark.replaceChildren(icon('search')); }
    return el('div', {
      class: `tab${tab.id === s.active ? ' on' : ''}`, 'data-id': tab.id, tabindex: tab.id === s.active ? '0' : '-1', role: 'tab', 'aria-selected': String(tab.id === s.active),
      title: tab.task ? `${tab.title} · ${words.taskTab}` : tab.title,
      onmousedown: (e) => { if (e.target.closest('button')) return; if (e.button === 1) { e.preventDefault(); bar.act('close', { id: tab.id }); } else if (e.button === 0) bar.act('activate', { id: tab.id }); },
      onkeydown: (e) => {
        const by = { ArrowRight: 1, ArrowLeft: -1 }[e.key] * (document.documentElement.dir === 'rtl' ? -1 : 1);
        const to = by ? step(tab.id, by) : e.key === 'Home' ? s.tabs[0].id : e.key === 'End' ? s.tabs.at(-1).id : 0;
        if (e.key === 'Enter' || e.key === ' ') bar.act('activate', { id: tab.id });
        else if (e.key === 'Delete') { const next = s.tabs.length > 1 ? step(tab.id, tab.id === s.tabs.at(-1).id ? -1 : 1) : 0; if (next) list.querySelector(`[data-id="${next}"]`).focus(); bar.act('close', { id: tab.id }); } else if (to) list.querySelector(`[data-id="${to}"]`).focus();
        else return;
        e.preventDefault();
      },
    }, mark, el('span', { class: 'title', dir: 'auto' }, tab.title || words.newTab),
    el('button', { title: words.closeTab, tabindex: '-1', onclick: (e) => { e.stopPropagation(); bar.act('close', { id: tab.id }); } }, icon('close')));
  }));
  const again = focused && list.querySelector(`[data-id="${focused}"]`);
  if (again) again.focus();
  $('newTab').title = words.newTab;
  seeTab();
}
// more tabs than the row holds: the one in front is in sight
function seeTab() { const on = $('tabList').querySelector('.tab.on'); if (on) on.scrollIntoView({ block: 'nearest', inline: 'nearest' }); }
window.addEventListener('resize', seeTab);

function showFavouritesBar(s) {
  const favs = $('favs');
  favs.classList.toggle('hide', !s.favouritesBar);
  favs.replaceChildren();
  if (!s.favouritesBar) return;
  for (const f of s.favourites) {
    favs.append(el('button', {
      class: 'fav', title: `${f.title}\n${f.url}`,
      onclick: (e) => openUrl(f.url, e),
      onauxclick: (e) => { if (e.button === 1) openUrl(f.url, e); },
    }, siteMark(f.url, f.title), el('span', { class: 'title', dir: 'auto' }, f.title)));
  }
  favs.append(el('button', { class: 'more', title: words.manageFavourites, onclick: () => bar.act('panel', { name: 'favourites' }) }, icon('folder')));
}

function showFind(s) {
  $('find').classList.toggle('hide', !s.find);
  $('findText').placeholder = words.find || '';
  $('findPrev').title = words.findPrev || '';
  $('findNext').title = words.findNext || '';
  $('findClose').title = words.close || '';
  const f = s.found;
  $('findCount').textContent = !f || !$('findText').value ? '' : f.total ? fill(words.findOf, { n: f.n, total: f.total }) : words.noMatches;
}

// ── panels ──
function panelHead(title, ...actions) {
  return el('div', { class: 'head' }, el('h2', {}, title), ...actions, el('button', { title: words.close, onclick: () => bar.act('panel', { name: '' }) }, icon('close')));
}

function panelFoot(s, ...actions) {
  return el('div', { class: 'foot' }, el('div', { class: 'note' }, s.kept ? words.privateNote : words.notKept), ...actions);
}
// the part of a row that opens the page: also with the keyboard
function opens(url, ...parts) {
  return el('div', { class: 'main', role: 'link', tabindex: '0', onclick: (e) => openUrl(url, e), onauxclick: (e) => { if (e.button === 1) openUrl(url, e); }, onkeydown: (e) => { if (e.key === 'Enter') openUrl(url, e); } }, ...parts);
}

function favouritesPanel(s) {
  const list = el('div', { class: 'list' });
  let dragged = '';
  for (const f of s.favourites) {
    if (editFav === f.id) {
      const name = el('input', { value: f.title, 'aria-label': words.name, placeholder: words.name });
      const url = el('input', { value: f.url, 'aria-label': words.address, placeholder: words.address, spellcheck: 'false' });
      const save = () => {
        if (!/^https?:\/\//i.test(url.value.trim())) { favError = words.invalidAddress; render(); return; }
        bar.act('fav-edit', { fav: f.id, title: name.value, url: url.value.trim() });
        editFav = ''; favError = '';
      };
      const keys = (e) => { if (e.key === 'Enter') save(); if (e.key === 'Escape') { editFav = ''; favError = ''; render(); } };
      name.addEventListener('keydown', keys);
      url.addEventListener('keydown', keys);
      list.append(el('div', { class: 'row' },
        el('div', { class: 'edit' }, name, url, favError ? el('div', { class: 'error' }, favError) : null),
        el('button', { class: 'text', onclick: save }, words.save),
        el('button', { class: 'text', onclick: () => { editFav = ''; favError = ''; render(); } }, words.cancel)));
      setTimeout(() => { if (document.activeElement === document.body) name.focus(); }, 0);
      continue;
    }
    const row = el('div', {
      class: 'row', draggable: 'true',
      ondragstart: (e) => { dragged = f.id; e.dataTransfer.effectAllowed = 'move'; row.classList.add('dragging'); },
      ondragend: () => row.classList.remove('dragging'),
      ondragover: (e) => { if (dragged && dragged !== f.id) e.preventDefault(); },
      ondrop: (e) => { e.preventDefault(); if (dragged && dragged !== f.id) bar.act('fav-move', { fav: dragged, before: f.id }); dragged = ''; },
    },
    siteMark(f.url, f.title), opens(f.url, el('div', { class: 't', dir: 'auto' }, f.title), el('div', { class: 'u' }, f.url)),
    el('button', { title: words.edit, onclick: () => { editFav = f.id; favError = ''; render(); } }, icon('edit')),
    el('button', { title: words.remove, onclick: () => bar.act('fav-remove', { fav: f.id }) }, icon('close')));
    list.append(row);
  }
  const toggle = el('input', { type: 'checkbox', checked: s.showBar, onchange: () => bar.act('favourites-bar') });
  return [
    panelHead(words.favourites),
    el('label', { class: 'check' }, toggle, words.showBar),
    s.favourites.length ? list : el('div', { class: 'empty' }, words.noFavourites),
    panelFoot(s),
  ];
}

function dayOf(ts) {
  const d = new Date(ts);
  const today = new Date();
  const start = (x) => new Date(x.getFullYear(), x.getMonth(), x.getDate()).getTime();
  const diff = Math.round((start(today) - start(d)) / 86400000);
  if (diff === 0) return words.today;
  if (diff === 1) return words.yesterday;
  return d.toLocaleDateString(state.dateLocale || state.lang || undefined, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' });
}

let historyList = [];
async function loadHistory() {
  historyList = await bar.history(historyQuery);
  if (state && state.panel === 'history') render();
}

function historyPanel(s) {
  const search = el('input', { class: 'search', value: historyQuery, placeholder: words.searchHistory, 'aria-label': words.searchHistory, spellcheck: 'false',
    oninput: (e) => { historyQuery = e.target.value; clearTimeout(historyTimer); historyTimer = setTimeout(loadHistory, 200); } });
  const clear = askClear
    ? [el('span', {}, words.clearHistoryAsk), el('button', { class: 'text danger', onclick: () => { askClear = false; bar.act('history-clear'); setTimeout(loadHistory, 100); } }, words.clearHistory),
      el('button', { class: 'text', onclick: () => { askClear = false; render(); } }, words.cancel)]
    : [el('button', { class: 'text danger', disabled: !historyList.length && !historyQuery, onclick: () => { askClear = true; render(); } }, words.clearHistory)];
  const list = el('div', { class: 'list' });
  let day = '';
  for (const h of historyList) {
    const d = dayOf(h.at);
    if (d !== day) { day = d; list.append(el('div', { class: 'day' }, d)); }
    list.append(el('div', { class: 'row' },
      siteMark(h.url, h.title),
      opens(h.url, el('div', { class: 't', dir: 'auto' }, h.title), el('div', { class: 'u two' }, el('bdi', { dir: 'ltr' }, hostOf(h.url)), h.task ? el('span', { class: 'by' }, words.byLucy) : null)),
      el('span', { class: 'time' }, new Date(h.at).toLocaleTimeString(s.lang || undefined, { hour: '2-digit', minute: '2-digit' })),
      el('button', { title: words.remove, onclick: () => { bar.act('history-remove', { entry: h.id }); historyList = historyList.filter((x) => x.id !== h.id); render(); } }, icon('close'))));
  }
  setTimeout(() => { if (document.activeElement === document.body) search.focus(); }, 0);
  return [panelHead(words.history), search, historyList.length ? list : el('div', { class: 'empty' }, words.noHistory), panelFoot(s, ...clear)];
}

function size(n) {
  if (!n) return '';
  const units = ['B', 'KB', 'MB', 'GB'];
  let k = 0;
  let v = n;
  while (v >= 1024 && k < units.length - 1) { v /= 1024; k++; }
  return `${v >= 10 || k === 0 ? Math.round(v) : v.toFixed(1)} ${units[k]}`;
}

function downloadsPanel(s) {
  const list = el('div', { class: 'list' });
  for (const d of s.downloads) {
    const status = d.state === 'progressing'
      ? `${words.downloading} · ${size(d.received)}${d.total ? ` / ${size(d.total)}` : ''}`
      : d.state === 'completed' ? `${words.done} · ${size(d.total || d.received)}` : d.state === 'cancelled' ? words.cancelled : words.failed;
    list.append(el('div', { class: 'row' },
      el('div', { class: 'main' }, el('div', { class: 't' }, d.name), el('div', { class: 'u' }, `${d.host} · ${status}`), d.path ? el('div', { class: 'u' }, d.path) : null),
      d.state === 'completed' ? el('button', { class: 'text', onclick: () => bar.act('download-show', { download: d.id }) }, words.showInFolder) : null,
      d.state === 'progressing' ? el('button', { class: 'text danger', onclick: () => bar.act('download-cancel', { download: d.id }) }, words.cancel) : null,
      d.state !== 'progressing' ? el('button', { title: words.remove, onclick: () => bar.act('download-remove', { download: d.id }) }, icon('close')) : null));
  }
  return [
    panelHead(words.downloads, el('button', { class: 'text', disabled: !s.downloads.length, onclick: () => bar.act('downloads-clear') }, words.clearList)),
    s.downloads.length ? list : el('div', { class: 'empty' }, words.noDownloads),
    panelFoot(s),
  ];
}

// where the bars and strips above the page end
function barsEnd() { return Math.max(...['toolbar', 'favs', 'find', 'localStrip', 'aiStrip', 'aiSteps'].map((id) => $(id).offsetTop + $(id).offsetHeight)); }

function showPanel(s) {
  const panel = $('panel');
  panel.classList.toggle('hide', !s.panel);
  if (!s.panel) return;
  panel.classList.toggle('side', s.side > 0);
  panel.style.width = s.side ? `${s.side}px` : '';
  panel.style.top = `${barsEnd()}px`;
  // a field the user types in keeps its text while the state changes
  if (panel.contains(document.activeElement) && document.activeElement.tagName === 'INPUT' && s.panel === panel.dataset.name && s.panel !== 'history') return;
  panel.dataset.name = s.panel;
  const parts = s.panel === 'favourites' ? favouritesPanel(s) : s.panel === 'history' ? historyPanel(s) : downloadsPanel(s);
  const at = $('panelInner').querySelector('.list');
  const scrolled = at ? at.scrollTop : 0;
  $('panelInner').replaceChildren(...parts.filter(Boolean));
  if ($('panelInner').querySelector('.list')) $('panelInner').querySelector('.list').scrollTop = scrolled;
}

// A tab of a local tool the user allowed: a strip that names its address, for as long as the tab is shown. The address
// is set as text and kept in its own direction, so that it reads the same in every language.
function showLocal(s) {
  const on = Boolean(s.local && s.local.origin) && !(s.panel && !s.side);
  const strip = $('localStrip');
  strip.classList.toggle('hide', !on);
  strip.style.height = `${s.heights.local}px`;
  const text = on ? String(s.local.text || '') : '';
  if (strip.dataset.text === text) return;
  strip.dataset.text = text;
  strip.title = on ? `${text}\n${s.local.hint || ''}` : '';
  const at = on ? text.indexOf(s.local.origin) : -1;
  const address = document.createElement('bdi');
  address.dir = 'ltr';
  address.textContent = on ? s.local.origin : '';
  $('localText').replaceChildren(...(at < 0 ? [text] : [text.slice(0, at), address, text.slice(at + s.local.origin.length)]));
}

// The AI works in this window, or waits for the user: the strip and the frame. Said once per change, not at every step.
let saidFrame = '';
function showFrame(s) {
  const f = s.frame || { mode: 'off' };
  const on = f.mode !== 'off';
  const user = f.mode === 'user';
  const strip = $('aiStrip');
  const had = strip.contains(document.activeElement);
  strip.style.height = `${f.strip}px`;
  for (const id of ['aiStrip', 'aiFrame']) { $(id).classList.toggle('hide', !on); $(id).classList.toggle('user', user); }
  strip.classList.toggle('nudge', Boolean(f.nudge));
  const title = user ? words.yourTurn : f.nudge ? words.aiNudge : words.aiWorking;
  const hint = user ? (f.why === 'question' ? words.questionHint : words.pausedHint) : f.nudge ? words.aiNudgeHint : words.aiWorkingHint;
  // what she does now changes often: it is shown, a screen reader hears the sentence above instead, once
  const set = (id, text) => { if ($(id).textContent !== text) $(id).textContent = text; };
  set('aiTitle', on ? title : '');
  set('aiHint', !on ? '' : !user && !f.nudge && s.line ? `${s.line.step} \u00b7 ${s.line.doing}` : hint);
  strip.title = on ? `${title}\n${hint}` : '';
  set('aiTake', words.takeOver);
  $('aiTake').title = `${words.takeOver} (Esc)`;
  set('aiBack', words.handBack);
  set('aiChat', words.toChat);
  set('aiStop', words.stopTask);
  $('aiTake').classList.toggle('hide', f.mode !== 'working');
  $('aiBack').classList.toggle('hide', !(user && f.why === 'paused'));
  $('aiChat').classList.toggle('hide', !(user && f.why === 'question'));
  // a button that went away hands the focus to the one in its place
  if (had && on && !strip.querySelector('button:not(.hide):focus')) strip.querySelector('button.solid:not(.hide)').focus();
  const say = on ? `${title}. ${hint}` : '';
  if (say !== saidFrame) { saidFrame = say; $('aiLive').textContent = say; }
  showSteps(s);
  if (on) { $('aiFrame').style.top = `${strip.offsetTop + strip.offsetHeight + f.steps}px`; $('aiFrame').style.insetInlineEnd = `${s.side}px`; }
}

// the address: the scheme (only when it is not https), the host, the rest
function showAddress(url) {
  const a = addressParts(url);
  $('line').classList.toggle('told', Boolean(a));
  $('shown').replaceChildren(...(a ? [a.scheme, el('b', {}, el('span', {}, a.host)), el('i', {}, a.rest)] : []));
  $('lock').firstElementChild.setAttribute('d', LOCKS[!a ? 'search' : a.scheme ? 'open' : 'closed']);
}

let lastPanel = '';
function render() {
  const s = state;
  if (!s) return;
  words = s.words || words;
  document.documentElement.lang = s.lang || 'en';
  document.documentElement.dir = ['ar', 'fa', 'he', 'ur'].includes(s.lang) ? 'rtl' : 'ltr';
  showTabs(s);
  $('back').disabled = !s.canBack;
  $('forward').disabled = !s.canForward;
  $('back').title = words.back || '';
  $('forward').title = words.forward || '';
  $('home').title = words.home || '';
  $('reload').title = s.loading ? (words.stop || '') : (words.reload || '');
  $('reloadIcon').style.display = s.loading ? 'none' : '';
  $('stopIcon').style.display = s.loading ? '' : 'none';
  $('progress').style.top = `${s.heights.tabs + s.heights.toolbar - 2}px`;
  $('progress').classList.toggle('on', Boolean(s.loading));
  $('address').placeholder = words.placeholder || '';
  if (!editing) $('address').value = s.url && s.url !== 'about:blank' ? s.url : '';
  showAddress(s.url);
  const web = /^https?:\/\//i.test(s.url || '');
  $('star').classList.toggle('on', Boolean(s.starred));
  $('star').classList.toggle('hide', !web);
  $('star').title = s.starred ? words.removeFavourite : words.addFavourite;
  $('zoom').classList.toggle('hide', s.zoom === 100);
  $('zoom').textContent = `${s.zoom} %`;
  $('zoom').title = words.zoomReset || '';
  $('external').disabled = !web;
  $('external').title = words.external || '';
  $('favourites').title = words.favourites || '';
  $('history').title = words.history || '';
  $('downloads').title = words.downloads || '';
  $('menu').title = words.menu || '';
  for (const name of ['favourites', 'history', 'downloads']) { $(name).classList.toggle('lit', s.panel === name); $(name).setAttribute('aria-expanded', String(s.panel === name)); }
  $('dlBadge').classList.toggle('hide', !s.downloads.some((d) => d.state === 'progressing'));
  const task = $('task');
  // the strip says the same, with more room
  task.classList.toggle('on', Boolean(s.task) && (!s.frame || s.frame.mode === 'off'));
  task.classList.toggle('paused', s.task === 'paused');
  $('taskText').textContent = s.task === 'paused' ? (words.paused || '') : s.task ? (words.working || '') : '';
  showFavouritesBar(s);
  showFind(s);
  showLocal(s);
  showFrame(s);
  if (s.panel === 'history' && lastPanel !== 'history') { askClear = false; loadHistory(); }
  if (s.panel !== 'favourites') editFav = '';
  lastPanel = s.panel;
  showPanel(s);
  showStart(s);
}

$('newTab').onclick = () => bar.act('new-tab');
$('back').onclick = () => bar.go('back');
$('forward').onclick = () => bar.go('forward');
$('reload').onclick = () => bar.go($('stopIcon').style.display === '' ? 'stop' : 'reload');
$('home').onclick = () => bar.go('home');
$('star').onclick = () => bar.act('favourite');
$('zoom').onclick = () => bar.act('zoom-reset');
$('external').onclick = () => bar.act('external');
$('favourites').onclick = () => bar.act('panel', { name: state && state.panel === 'favourites' ? '' : 'favourites' });
$('history').onclick = () => bar.act('panel', { name: state && state.panel === 'history' ? '' : 'history' });
$('downloads').onclick = () => bar.act('panel', { name: state && state.panel === 'downloads' ? '' : 'downloads' });
$('menu').onclick = () => bar.act('menu');
$('aiTake').onclick = () => bar.act('task-take-over');
$('aiBack').onclick = () => bar.act('task-hand-back');
$('aiChat').onclick = () => bar.act('task-chat');
$('aiStop').onclick = () => bar.act('task-stop');
document.addEventListener('visibilitychange', () => document.documentElement.classList.toggle('still', document.hidden));
$('address').addEventListener('focus', () => { editing = true; $('address').select(); });
$('address').addEventListener('blur', () => { editing = false; });
$('address').addEventListener('keydown', (e) => { if (e.key === 'Escape') { editing = false; $('address').blur(); bar.go('refresh'); } });
$('form').addEventListener('submit', (e) => {
  e.preventDefault();
  const text = $('address').value.trim();
  if (!text) return;
  editing = false;
  $('address').blur();
  bar.open(text, false);
});
// Alt+Enter in the address: a new tab (like Chrome and Firefox)
$('address').addEventListener('keydown', (e) => {
  if (e.key === 'Enter' && e.altKey) {
    e.preventDefault();
    const text = $('address').value.trim();
    if (text) { editing = false; $('address').blur(); bar.open(text, true); }
  }
});
$('findText').addEventListener('input', () => bar.act('find', { text: $('findText').value, forward: true }));
$('findText').addEventListener('keydown', (e) => {
  if (e.key === 'Enter') bar.act('find', { text: $('findText').value, forward: !e.shiftKey });
  if (e.key === 'Escape') bar.act('find-close');
});
$('findNext').onclick = () => bar.act('find', { text: $('findText').value, forward: true });
$('findPrev').onclick = () => bar.act('find', { text: $('findText').value, forward: false });
$('findClose').onclick = () => bar.act('find-close');
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape' && state && state.panel && !editFav && !askClear) bar.act('panel', { name: '' });
  // Esc takes over while the AI works, unless it closes a panel or leaves a field
  else if (e.key === 'Escape' && state && state.frame && state.frame.mode === 'working' && e.target.tagName !== 'INPUT') bar.act('task-take-over');
});

bar.onIcons((icons) => { setSiteIcons(icons); tabsShown = ''; render(); });
// how light a colour is, 0 to 1 (WCAG)
const light = (colour) => [1, 3, 5].map((i) => parseInt(colour.slice(i, i + 2), 16) / 255)
  .reduce((sum, c, i) => sum + [0.2126, 0.7152, 0.0722][i] * (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4), 0);
// the theme chosen in StarkLLM (webtask-titlebar.js); --card and --hover come from its colours
bar.onTheme(({ scheme, ...colours }) => {
  const { style } = document.documentElement;
  for (const [name, colour] of Object.entries({ ...colours, card: colours.bg })) style.setProperty(`--${name}`, colour);
  style.setProperty('--hover', `color-mix(in srgb, ${colours.accent} 14%, transparent)`);
  style.colorScheme = scheme;
  // the open tab and its row look nearly the same (the high contrast themes): a line marks the tab
  const [a, b] = [light(colours.bg), light(colours.strip)].sort((x, y) => y - x);
  document.documentElement.classList.toggle('near', (a + 0.05) / (b + 0.05) < 1.15);
});
bar.onState((s) => { state = s; render(); });
bar.onFocus((what) => {
  if (what === 'address') { $('address').focus(); $('address').select(); }
  if (what === 'strip') { const b = $('aiStrip').querySelector('button.solid:not(.hide)'); if (b) b.focus(); }
  if (what === 'find') setTimeout(() => { $('findText').focus(); $('findText').select(); }, 30);
});
bar.go('refresh');
