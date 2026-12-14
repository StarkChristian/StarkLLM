// Shared renderer for the chat page prototypes. Each sample sets window.PROTO_OPTS and its own CSS; this file builds
// the same page parts (sidebar, start page, conversation, message box) so the samples differ in layout and look only.
// URL parameters (for screenshots): theme=dark|light, lang=en|fa, view=chat|empty, menu=1, modes=webtask,compare,terminal,
// term=1 (Terminal enabled in Settings), shot=1 (hide the demo bar).
(function () {
  const P = new URLSearchParams(location.search);
  const O = Object.assign({ sidebar: 'classic', assistant: 'avatar', emptyComposer: 'bottom', docPane: false,
    switchStyle: 'toggle', sourceStyle: 'chip', name: 'Sample', themes: { dark: 'dark', light: 'light' } }, window.PROTO_OPTS || {});
  const S = {
    theme: P.get('theme') || 'dark', lang: P.get('lang') || 'en', view: P.get('view') || 'chat',
    menu: P.get('menu') === '1', term: P.get('term') === '1', shot: P.get('shot') === '1',
    kb: P.get('kb') !== '0', web: P.get('web') === '1',
    modes: new Set((P.get('modes') || '').split(',').filter(Boolean)),
    tab: P.get('tab') || 'chats'
  };
  S.pane = O.docPane === 'click' ? P.get('pane') === '1' : P.get('pane') !== '0';

  const I = {
    plus: '<path d="M12 5v14M5 12h14"/>',
    search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
    send: '<path d="M5 12h13M13 6l6 6-6 6"/>',
    mic: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/>',
    x: '<path d="M6 6l12 12M18 6 6 18"/>',
    chat: '<path d="M4 5h16v11H9l-5 4z"/>',
    edit: '<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="m14 6 4 4"/>',
    folder: '<path d="M3 6h6l2 2h10v11H3z"/>',
    file: '<path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4M9 12h6M9 16h6"/>',
    image: '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="9" cy="10" r="2"/><path d="m21 17-5-5-9 8"/>',
    template: '<path d="M5 4h14v16H5z"/><path d="M9 8h6M9 12h6M9 16h3"/>',
    book: '<path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2z"/><path d="M4 19V5"/>',
    globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3.5 3 14.5 0 18M12 3c-3 3.5-3 14.5 0 18"/>',
    browser: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18M7 6.5h.01M10 6.5h.01"/><path d="m10 13 4 2-4 2z"/>',
    columns: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M12 4v16"/>',
    terminal: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="m7 9 3 3-3 3M12 15h5"/>',
    settings: '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9 7 7M17 17l2.1 2.1M4.9 19.1 7 17M17 7l2.1-2.1"/>',
    home: '<path d="m3 11 9-7 9 7v9H3z"/><path d="M9 20v-6h6v6"/>',
    inbox: '<path d="M3 13h5l2 3h4l2-3h5"/><path d="M5 5h14l2 8v6H3v-6z"/>',
    pin: '<path d="M9 3h6l-1 6 4 3v2H6v-2l4-3z"/><path d="M12 14v7"/>',
    copy: '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V4H4v12h4"/>',
    refresh: '<path d="M20 11a8 8 0 1 0-2.3 5.7"/><path d="M20 4v7h-7"/>',
    download: '<path d="M12 4v11M7 10l5 5 5-5M5 20h14"/>',
    shield: '<path d="M12 3 4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6z"/><path d="M12 8v5M12 16h.01"/>',
    calendar: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
    upload: '<path d="M12 16V4M7 9l5-5 5 5M5 20h14"/>',
    chevron: '<path d="m6 9 6 6 6-6"/>',
    menu: '<path d="M4 6h16M4 12h16M4 18h16"/>',
    sidebar: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 4v16"/>',
    quote: '<path d="M7 7h4v4H8c0 2 1 3 3 3M14 7h4v4h-3c0 2 1 3 3 3"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    user: '<circle cx="12" cy="8" r="4"/><path d="M4 21c1-4 4-6 8-6s7 2 8 6"/>'
  };
  const ic = (n, s = 18) => `<svg class="ic ic-${n}" width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${I[n]}</svg>`;
  window.protoIcon = ic;

  const D = () => window.PROTO_DATA[S.lang];
  const U = () => D().ui;
  const logo = () => S.theme === 'light' && O.lightMarkViolet !== false ? 'shared/logo-f-on-light.svg' : 'shared/logo-gold.svg';
  const base = () => (O.base || '');
  // numbers in the digits of the UI language (Persian: U+06F0..U+06F9)
  // a file name: the name isolated with its own direction, the extension isolated left-to-right, so a Persian name
  // reads "name .pdf" and not "pdf. name"
  const fname = (n) => {
    const m = /^(.*?)(\.[A-Za-z0-9]{1,5})$/.exec(n);
    if (!m) return `<bdi>${n}</bdi>`;
    // the whole name takes the direction of its first strong letter (an isolate inside would hide it from dir=auto)
    const rtl = /^[^A-Za-z\u0590-\u08FF]*[\u0590-\u08FF]/.test(m[1]);
    return `<bdi class="fname" dir="${rtl ? 'rtl' : 'ltr'}">${m[1]}<bdi dir="ltr">${m[2]}</bdi></bdi>`;
  };
  const num = (n) => { const d = U().digits; return d ? String(n).replace(/[0-9]/g, (c) => d[c]) : String(n); };

  // ---------- sidebar ----------
  function chatItem(title, i, group) {
    const active = group === 'pinned' && i === 0 && S.view === 'chat';
    return `<button class="sb-chat ${active ? 'is-active' : ''}" data-act="open-chat" title="${title}">${ic('chat', 15)}<span dir="auto">${title}</span>${group === 'pinned' ? `<span class="sb-pin">${ic('pin', 12)}</span>` : ''}</button>`;
  }
  function chatGroups() {
    const u = U(), c = D().chats;
    return ['pinned', 'today', 'yesterday', 'earlier'].map((g) =>
      `<div class="sb-group"><div class="sb-group-h">${u[g]}</div>${c[g].map((t, i) => chatItem(t, i, g)).join('')}</div>`).join('');
  }
  function folderList() {
    return `<div class="sb-group sb-folders"><div class="sb-group-h">${U().folders}</div>${D().folders.map(([n, k]) =>
      `<button class="sb-folder">${ic('folder', 15)}<span>${n}</span><em>${k}</em></button>`).join('')}</div>`;
  }
  function docsList() {
    const names = ['Zahlungsaufforderung.pdf', 'Mietvertrag_2024.pdf', 'Steuerbescheid_2025.pdf', 'Stromrechnung_Nov.pdf',
      'Krankenkasse_Brief.jpg', 'Rentenauskunft.pdf', 'Kita_Gebuehren.pdf', 'Arztrechnung.pdf'];
    return `<div class="sb-group"><div class="sb-group-h">${U().documents} · ${U().docsCount}</div>${names.map((n) =>
      `<button class="sb-chat">${ic('file', 15)}<span dir="ltr">${n}</span></button>`).join('')}</div>`;
  }
  function brandRow() {
    return `<div class="sb-brand"><img class="sb-logo" src="${logo()}" alt="" width="34" height="34"><div class="sb-brand-t"><b>StarkLLM</b><small>${U().thisPc}</small></div></div>`;
  }
  function workspaceRow() {
    return `<button class="sb-ws"><span class="sb-ws-dot"></span><span><small>${U().workspaceLabel}</small>${U().workspace}</span>${ic('chevron', 14)}</button>`;
  }
  function navRow() {
    const u = U();
    return `<nav class="sb-nav"><button>${ic('home', 16)}<span>${u.dashboard}</span></button><button>${ic('inbox', 16)}<span>${u.inbox}</span><em>${u.badge || 3}</em></button><button>${ic('book', 16)}<span>${u.documents}</span></button></nav>`;
  }
  function footRow() {
    const u = U();
    return `<div class="sb-foot"><button class="sb-model"><span class="sb-model-dot"></span><span dir="ltr">${u.model}</span>${ic('chevron', 14)}</button><button class="sb-icon" title="${u.settings}">${ic('settings', 17)}</button></div>`;
  }
  function sidebar() {
    const u = U();
    const newBtn = `<button class="sb-new" data-act="new-chat">${ic('edit', 16)}<span>${u.newChat}</span></button>`;
    const search = `<label class="sb-search">${ic('search', 15)}<input placeholder="${u.search}" aria-label="${u.search}"></label>`;
    if (O.sidebar === 'rail') {
      return `<aside class="sb sb-rail-wrap"><div class="rail">
          <img class="sb-logo" src="${logo()}" alt="StarkLLM" width="32" height="32">
          <button class="rail-b" data-act="new-chat" title="${u.newChat}">${ic('edit', 19)}</button>
          <button class="rail-b" title="${u.search}">${ic('search', 19)}</button>
          <span class="rail-sep"></span>
          <button class="rail-b" title="${u.dashboard}">${ic('home', 19)}</button>
          <button class="rail-b" title="${u.inbox}">${ic('inbox', 19)}<i>${u.badge || 3}</i></button>
          <button class="rail-b" title="${u.documents}">${ic('book', 19)}</button>
          <span class="rail-grow"></span>
          <button class="rail-b" title="${u.settings}">${ic('settings', 19)}</button>
        </div><div class="sb-panel">${workspaceRow()}${search}<div class="sb-list">${folderList()}${chatGroups()}</div>${footRow()}</div></aside>`;
    }
    if (O.sidebar === 'tabs') {
      const tabs = ['chats', 'folders', 'documents'];
      const body = S.tab === 'folders' ? folderList() : S.tab === 'documents' ? docsList() : chatGroups();
      return `<aside class="sb">${brandRow()}${workspaceRow()}${newBtn}
        <div class="sb-tabs" role="tablist">${tabs.map((t) => `<button role="tab" data-tab="${t}" class="${S.tab === t ? 'is-on' : ''}">${u[t]}</button>`).join('')}</div>
        ${search}<div class="sb-list">${body}</div>${footRow()}</aside>`;
    }
    return `<aside class="sb">${brandRow()}${workspaceRow()}${newBtn}${navRow()}${search}<div class="sb-list">${folderList()}${chatGroups()}</div>${footRow()}</aside>`;
  }

  // ---------- message box ----------
  function sw(key, label, icon, on) {
    return `<button type="button" class="sw ${on ? 'is-on' : ''}" role="switch" aria-checked="${on}" data-sw="${key}" title="${on ? (key === 'kb' ? U().kbOnTip : U().webOnTip) : ''}">
      ${O.switchStyle === 'toggle' ? `<span class="sw-track"><span class="sw-knob"></span></span>` : `<span class="sw-ic">${ic(icon, 15)}</span>`}
      <span class="sw-l">${label}</span></button>`;
  }
  function modeChips() {
    const u = U(), out = [];
    if (S.modes.has('webtask')) out.push(['webtask', 'browser', u.chipWebTask, 'm-web']);
    if (S.modes.has('compare')) out.push(['compare', 'columns', u.chipCompare, 'm-cmp']);
    if (S.modes.has('terminal') && S.term) out.push(['terminal', 'terminal', u.chipTerminal, 'm-term']);
    if (!out.length) return '';
    return `<div class="chips">${out.map(([k, i, l, c]) => `<span class="chip ${c}">${ic(i, 14)}<span dir="auto">${l}</span><button data-off="${k}" aria-label="${u.removeMode}" title="${u.removeMode}">${ic('x', 13)}</button></span>`).join('')}</div>`;
  }
  function plusMenu() {
    if (!S.menu) return '';
    const u = U();
    const item = (k, i, l, d, on) => `<button class="pm-item ${on ? 'is-on' : ''}" data-mode="${k}" role="menuitem"><span class="pm-ic">${ic(i, 17)}</span><span class="pm-t"><b>${l}</b><small>${d}</small></span>${on ? `<span class="pm-check">✓</span>` : ''}</button>`;
    return `<div class="pm" role="menu">
      ${item('file', 'file', u.addFile, u.addFileTip)}
      ${item('image', 'image', u.addImage, u.addImageTip)}
      ${item('template', 'template', u.addTemplate, u.addTemplateTip)}
      <div class="pm-h">${u.modes}</div>
      ${item('webtask', 'browser', u.webTask, u.webTaskTip, S.modes.has('webtask'))}
      ${item('compare', 'columns', u.compare, u.compareTip, S.modes.has('compare'))}
      ${S.term ? item('terminal', 'terminal', u.terminal, u.terminalTip, S.modes.has('terminal')) : ''}
    </div>`;
  }
  function composer() {
    const u = U();
    return `<div class="composer-wrap"><div class="composer ${S.modes.size ? 'has-mode' : ''}">
        ${modeChips()}
        <textarea rows="1" placeholder="${u.placeholder}" aria-label="${u.placeholder}"></textarea>
        <div class="c-row">
          <div class="pm-wrap"><button class="c-plus ${S.menu ? 'is-open' : ''}" data-act="menu" aria-haspopup="menu" aria-expanded="${S.menu}" title="+">${ic('plus', 20)}</button>${plusMenu()}</div>
          ${sw('kb', u.kb, 'book', S.kb)}${sw('web', u.web, 'globe', S.web)}
          <span class="c-grow"></span>
          <button class="c-ic" title="${u.mic}">${ic('mic', 19)}</button>
          <button class="c-send" title="${u.send}">${ic('send', 19)}</button>
        </div>
      </div>
      <p class="ainote"><img src="shared/lucy-avatar.svg" alt="" width="14" height="14">${u.aiNote}</p></div>`;
  }

  // ---------- start page and conversation ----------
  function empty() {
    const u = U();
    return `<div class="empty">
      <img class="empty-logo" src="${logo()}" alt="StarkLLM" width="96" height="96">
      <h1 class="empty-t">StarkLLM</h1>
      <p class="empty-tag">${u.tagline}</p>
      <p class="empty-ai">${u.aiLong}</p>
      ${O.emptyComposer === 'center' ? composer() : ''}
      <div class="starters">${u.starters.map((s) => `<button class="starter">${ic(s.icon, 18)}<span><b>${s.title}</b><small>${s.desc}</small></span></button>`).join('')}</div>
    </div>`;
  }
  function sourceChip() {
    const u = U();
    // the file name isolated (<bdi>), so a Persian name with Latin words and ".pdf" keeps its own order
    const label = `<span class="src-l">${fname(u.sourceFile)} · ${u.sourceWhere}</span>`;
    const pane = O.docPane ? ` data-act="src" aria-expanded="${S.pane}" title="${S.pane ? u.hideLetter : u.showLetter}"` : '';
    if (O.sourceStyle === 'footnote') return `<button class="src src-fn ${S.pane ? 'is-open' : ''}"${pane}><span class="src-n">${num(1)}</span>${ic('file', 14)}${label}</button>`;
    return `<button class="src ${S.pane ? 'is-open' : ''}"${pane}>${ic('quote', 14)}<span class="src-k">${u.source}</span>${label}</button>`;
  }
  function scamBox() {
    const u = U();
    return `<div class="scam" role="note">${ic('shield', 20)}<div><b>${u.scamTitle}</b><p>${u.scamText}</p><p>${u.scamDo}</p></div></div>`;
  }
  function actions() {
    const u = U();
    return `<div class="acts"><button title="${u.copy}">${ic('copy', 15)}</button><button title="${u.retry}">${ic('refresh', 15)}</button><button title="${u.save}">${ic('download', 15)}</button></div>`;
  }
  function thread() {
    const u = U();
    return `<div class="thread">${D().thread.map((m, i) => {
      if (m.role === 'user') {
        return `<div class="msg msg-user">${m.attach ? `<div class="att">${ic('file', 18)}<span><b>${fname(u.attached)}</b><small>${u.attachedMeta}</small></span></div>` : ''}<div class="bubble">${m.text}</div></div>`;
      }
      const av = O.assistant !== 'plain' ? `<img class="av" src="shared/lucy-avatar.svg" alt="Lucy" width="30" height="30">` : '';
      return `<div class="msg msg-ai">${av}<div class="ai-body">
        ${O.assistant === 'plain' ? `<div class="ai-name"><img src="shared/lucy-avatar.svg" alt="" width="18" height="18">StarkLLM</div>` : ''}
        ${m.scam ? scamBox() : ''}
        <div class="ai-text">${m.html.replace('{fn}', O.sourceStyle === 'footnote' ? `<sup class="fn">${num(1)}</sup>` : '')}</div>
        ${m.scam ? `<div class="datenote">${ic('calendar', 14)}${u.dateNote}</div>` : ''}
        ${m.source ? sourceChip() : ''}${m.letter ? `<div class="letter-note">${ic('file', 14)}${u.letterLabel}</div>` : ''}${actions()}</div></div>`;
    }).join('')}</div>`;
  }
  function docPane() {
    if (!O.docPane || !S.pane || S.view !== 'chat') return '';
    const d = D(), u = U();
    return `<aside class="dp"><div class="dp-h">${ic('file', 16)}<b>${u.docPane}</b><button class="dp-x" data-act="close-pane" title="×">${ic('x', 14)}</button></div>
      <div class="dp-name">${fname(u.attached)} · ${u.sourceWhere}</div>
      <div class="dp-paper" dir="ltr">${d.doc.map((l, i) => `<div class="dp-l ${d.docMark.includes(i) ? 'is-mark' : ''}"><i>${num(i + 1)}</i>${l || '&nbsp;'}</div>`).join('')}</div>
      <button class="dp-open">${u.docPaneOpen}</button></aside>`;
  }
  function header() {
    const u = U();
    if (S.view !== 'chat') return `<header class="top"><span></span></header>`;
    return `<header class="top"><h2>${u.chatTitle}</h2><span class="top-model">${ic('home', 0)}<span class="dot"></span><span dir="ltr">${u.model}</span> · ${u.thisPc}</span></header>`;
  }

  function demoBar() {
    if (S.shot) return '';
    const u = U();
    const seg = (k, vals) => vals.map(([v, l]) => `<button data-set="${k}" data-v="${v}" class="${String(S[k]) === v ? 'is-on' : ''}">${l}</button>`).join('');
    return `<div class="demo" dir="ltr"><a href="${base()}index.html">← ${u.back}</a><b>${O.name}</b>
      <span>${seg('theme', [['dark', u.dark], ['light', u.light]])}</span>
      <span>${seg('lang', [['en', 'English'], ['fa', '\u0641\u0627\u0631\u0633\u06cc']])}</span>
      <span>${seg('view', [['chat', u.viewChat], ['empty', u.viewEmpty]])}</span>
      <label><input type="checkbox" data-term ${S.term ? 'checked' : ''}> ${u.demoTerminal}</label></div>`;
  }

  function render() {
    const d = D();
    document.documentElement.lang = S.lang;
    document.documentElement.dir = d.dir;
    document.documentElement.dataset.theme = O.themes[S.theme] || S.theme;
    document.documentElement.dataset.view = S.view;
    const centred = S.view === 'empty' && O.emptyComposer === 'center';
    document.getElementById('app').innerHTML = `<div class="app">${sidebar()}<main class="main">${header()}
        <section class="scroll">${S.view === 'chat' ? thread() : empty()}</section>${centred ? '' : composer()}</main>${docPane()}</div>${demoBar()}`;
    const sc = document.querySelector('.scroll');
    if (sc && S.view === 'chat') { const all = sc.querySelectorAll('.msg-ai'), a = P.get('at') === 'last' ? all[all.length - 1] : all[0]; sc.scrollTop = P.get('bottom') ? sc.scrollHeight : Math.max(0, (a ? a.offsetTop - sc.offsetTop : 0) - 150); }
  }

  document.addEventListener('click', (e) => {
    const t = e.target.closest('[data-act],[data-sw],[data-off],[data-mode],[data-set],[data-tab]');
    if (!t) { if (S.menu && !e.target.closest('.pm')) { S.menu = false; render(); } return; }
    if (t.dataset.act === 'menu') S.menu = !S.menu;
    else if (t.dataset.act === 'new-chat') { S.view = 'empty'; S.modes.clear(); }
    else if (t.dataset.act === 'open-chat') S.view = 'chat';
    else if (t.dataset.act === 'src') S.pane = true;
    else if (t.dataset.act === 'close-pane') S.pane = false;
    else if (t.dataset.sw) S[t.dataset.sw] = !S[t.dataset.sw];
    else if (t.dataset.off) S.modes.delete(t.dataset.off);
    else if (t.dataset.mode) {
      const m = t.dataset.mode;
      if (['webtask', 'compare', 'terminal'].includes(m)) { S.modes.has(m) ? S.modes.delete(m) : S.modes.add(m); }
      S.menu = false;
    } else if (t.dataset.set) S[t.dataset.set] = t.dataset.v;
    else if (t.dataset.tab) S.tab = t.dataset.tab;
    render();
  });
  document.addEventListener('change', (e) => { if (e.target.matches('[data-term]')) { S.term = e.target.checked; if (!S.term) S.modes.delete('terminal'); render(); } });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && S.menu) { S.menu = false; render(); } });
  render();
})();
