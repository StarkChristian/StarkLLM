// Shared renderer of the phone and tablet samples. Each sample page sets window.M_OPTS and its own colours; this file
// builds the same parts (top bar, start page, conversation, message box, sheets, list pane) so the samples differ in
// layout and look only. The layout follows the window size, like the Android window size classes:
//   cover     the small outer screen of a flip phone (Z Flip: about 3.4 inch, 340 x 354 here)
//   compact   a normal phone, or a flip phone opened (width under 600)
//   medium    600 to 839 wide: a big phone sideways, a small tablet upright
//   expanded  840 and wider: a tablet; the chat list stays open beside the chat (list-detail)
// URL parameters: theme=dark|light, lang=en|fa, view=home|chat|empty (home: the today dashboard, where M_OPTS.startView='home'), sheet=plus|source|drawer|ws, modes=webtask,compare,terminal,
// term=1 (Terminal turned on in Settings), pal=d1|d2|d3 (the brown of dark mode, F samples), posture=flex (flip phone half folded), at=last, size=cover|compact|medium|expanded.
(function () {
  const P = new URLSearchParams(location.search);
  const O = Object.assign({ name: 'Sample', nav: 'drawer', answer: 'avatar', sources: 'chip', emptyComposer: 'bottom',
    switches: 'toggle', drawerTabs: false }, window.M_OPTS || {});
  const S = {
    theme: P.get('theme') || 'dark', lang: P.get('lang') || 'en', view: P.get('view') || O.startView || 'chat', sheet: P.get('sheet') || '',
    term: P.get('term') === '1', posture: P.get('posture') || '', at: P.get('at') || '',
    modes: new Set((P.get('modes') || '').split(',').filter(Boolean)), kb: P.get('kb') !== '0', web: P.get('web') === '1'
  };

  const I = {
    plus: '<path d="M12 5v14M5 12h14"/>', search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
    send: '<path d="M12 19V6M6 12l6-6 6 6"/>', x: '<path d="M6 6l12 12M18 6 6 18"/>',
    mic: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/>',
    edit: '<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="m14 6 4 4"/>', folder: '<path d="M3 6h6l2 2h10v11H3z"/>',
    file: '<path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4M9 12h6M9 16h6"/>',
    image: '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="9" cy="10" r="2"/><path d="m21 17-5-5-9 8"/>',
    camera: '<path d="M4 8h3l2-3h6l2 3h3v11H4z"/><circle cx="12" cy="13" r="3.5"/>',
    book: '<path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2z"/><path d="M4 19V5"/>',
    globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3.5 3 14.5 0 18M12 3c-3 3.5-3 14.5 0 18"/>',
    browser: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18M7 6.5h.01M10 6.5h.01"/><path d="m10 13 4 2-4 2z"/>',
    columns: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M12 4v16"/>',
    terminal: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="m7 9 3 3-3 3M12 15h5"/>',
    settings: '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9 7 7M17 17l2.1 2.1M4.9 19.1 7 17M17 7l2.1-2.1"/>',
    home: '<path d="m3 11 9-7 9 7v9H3z"/><path d="M9 20v-6h6v6"/>', chat: '<path d="M4 5h16v11H9l-5 4z"/>',
    copy: '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V4H4v12h4"/>',
    refresh: '<path d="M20 11a8 8 0 1 0-2.3 5.7"/><path d="M20 4v7h-7"/>', download: '<path d="M12 4v11M7 10l5 5 5-5M5 20h14"/>',
    shield: '<path d="M12 3 4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6z"/><path d="M12 8v5M12 16h.01"/>',
    calendar: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
    chevron: '<path d="m6 9 6 6 6-6"/>', next: '<path d="m9 6 6 6-6 6"/>', menu: '<path d="M4 7h16M4 12h10M4 17h16"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>', pin: '<path d="M9 3h6l-1 6 4 3v2H6v-2l4-3z"/><path d="M12 14v7"/>',
    pc: '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/>', help: '<circle cx="12" cy="12" r="9"/><path d="M9.5 9a2.5 2.5 0 1 1 3.5 2.3c-.7.3-1 .8-1 1.7M12 17h.01"/>',
    more: '<circle cx="5" cy="12" r="1.4"/><circle cx="12" cy="12" r="1.4"/><circle cx="19" cy="12" r="1.4"/>',
    check: '<path d="m5 12 5 5 9-10"/>', expand: '<path d="M14 4h6v6M10 20H4v-6M20 4l-7 7M4 20l7-7"/>'
  };
  const ic = (n, s = 20) => `<svg class="ic ic-${n}" width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${I[n]}</svg>`;

  const D = () => window.PROTO_DATA[S.lang];
  const U = () => D().ui;
  const M = () => window.M_DATA[S.lang];
  const num = (n) => { const d = U().digits; return d ? String(n).replace(/[0-9]/g, (c) => d[c]) : String(n); };
  // a file name in a line of the other direction: the whole name isolated, its extension isolated as LTR, so a Persian
  // name with ".pdf" reads "name .pdf" and not "pdf. name"
  const fname = (n) => {
    const m = /^(.*?)(\.[A-Za-z0-9]{1,5})$/.exec(n);
    if (!m) return `<bdi>${n}</bdi>`;
    const rtl = /^[^A-Za-z\u0590-\u08ff]*[\u0590-\u08ff]/.test(m[1]);
    return `<bdi class="fname" dir="${rtl ? 'rtl' : 'ltr'}">${m[1]}<bdi dir="ltr">${m[2]}</bdi></bdi>`;
  };
  const lucy = (s) => `<img class="lucy" src="shared/lucy-avatar.svg" width="${s}" height="${s}" alt="">`;
  const logo = () => S.theme === 'light' ? 'shared/logo-f-on-light.svg' : 'shared/logo-gold.svg';

  function sizeClass() {
    const f = P.get('size'); if (f) return f;
    const w = innerWidth, h = innerHeight;
    if (w <= 420 && h <= 460) return 'cover';
    if (w < 600) return 'compact';
    if (w < 840) return 'medium';
    return 'expanded';
  }

  // ---- small parts
  const sw = (on, icon, long, short, label) =>
    `<button class="sw ${on ? 'is-on' : ''}" role="switch" aria-checked="${on}" aria-label="${label}">` +
    (O.switches === 'icon' ? ic(icon, 17) : '<span class="tr"><span class="kn"></span></span>') +
    `<span class="l-long">${long}</span><span class="l-short">${short}</span></button>`;

  function modeChips() {
    const u = U(), m = M(), out = [];
    if (S.modes.has('webtask')) out.push(['m-web', 'browser', u.chipWebTask]);
    if (S.modes.has('compare')) out.push(['m-cmp', 'columns', u.chipCompare]);
    if (S.modes.has('terminal')) out.push(['m-term', 'terminal', u.chipTerminal]);
    if (!out.length) return '';
    return `<div class="chips">${out.map(([c, i, t]) => `<span class="chip ${c}">${ic(i, 15)}<span>${t}</span><button aria-label="${m.turnOff}">${ic('x', 14)}</button></span>`).join('')}</div>`;
  }

  function composer(size) {
    const m = M();
    const typed = S.view === 'chat' && S.at === 'typing';
    const action = typed ? `<button class="send" aria-label="${U().send}">${ic('send', 20)}</button>`
      : `<button class="mic" aria-label="${m.coverAsk}">${ic('mic', 21)}</button>`;
    if (size === 'cover') {
      return `<div class="cmp cmp-cover"><button class="plus" aria-label="${U().addFile}">${ic('plus', 20)}</button>
        <div class="field">${m.placeholder}</div><button class="mic big" aria-label="${m.coverAsk}">${ic('mic', 22)}</button></div>`;
    }
    return `<div class="cmp">${modeChips()}
      <div class="field">${m.placeholder}</div>
      <div class="row"><button class="plus ${S.sheet === 'plus' ? 'is-open' : ''}" aria-label="${m.addTitle}" aria-expanded="${S.sheet === 'plus'}">${ic('plus', 21)}</button>
        ${sw(S.kb, 'book', m.kb, m.kbShort, m.kb)}${sw(S.web, 'globe', m.web, m.webShort, m.web)}
        <span class="grow"></span>${action}</div></div>`;
  }

  function wsChip(small) {
    const m = M();
    return `<button class="ws ${small ? 'ws-s' : ''}" aria-label="${m.switchWs}: ${m.workspace}">${ic('folder', small ? 14 : 16)}<span>${m.workspace}</span>${ic('chevron', 14)}</button>`;
  }

  function topBar(size) {
    const m = M();
    const left = O.nav === 'pill'
      ? `<button class="ib" aria-label="${m.chats}">${ic('clock', 22)}</button>`
      : `<button class="ib ${S.sheet === 'drawer' ? 'is-open' : ''}" aria-label="${m.chats}">${ic('menu', 22)}</button>`;
    const pencil = `<button class="ib new" aria-label="${m.newChat}">${ic('edit', 21)}</button>`;
    if (S.view === 'home' && size !== 'cover') {
      const pcl = `<div class="tt tt-c tt-home"><b>${m.homeTitle}</b><small><i class="dot"></i>${m.pc}</small></div>`;
      if (size === 'expanded') return `<header class="top">${pcl}</header>`;
      return `<header class="top">${left}${pcl}<span class="ib-gap"></span></header>`;
    }
    if (size === 'cover') return `<header class="top top-cover">${pencil}<span class="t">${S.view === 'chat' ? m.chatTitle : 'StarkLLM'}</span>${wsChip(true)}</header>`;
    if (size === 'expanded') {
      return `<header class="top"><div class="tt">${S.view === 'chat' ? `<b>${m.chatTitle}</b>` : ''}</div>${wsChip(false)}</header>`;
    }
    const mid = S.view === 'chat'
      ? `<div class="tt"><b>${m.chatTitle}</b>${O.wsInTop === false ? '' : wsChip(true)}</div>`
      : `<div class="tt tt-c">${O.wsInTop === false ? '<b>StarkLLM</b>' : wsChip(false)}</div>`;
    return `<header class="top">${left}${mid}${pencil}</header>`;
  }

  // ---- start page
  function startPage(size) {
    const m = M();
    if (size === 'cover') {
      return `<div class="start start-cover">${lucy(44)}<h1>${m.greeting}</h1>
        ${m.suggestions.slice(0, 2).map((s) => `<button class="sug">${s}</button>`).join('')}</div>`;
    }
    const sugs = `<div class="sugs">${m.suggestions.map((s) => `<button class="sug">${ic('chat', 16)}<span>${s}</span></button>`).join('')}</div>`;
    const photo = `<button class="photo">${ic('camera', 24)}<span><b>${m.photo}</b><small>${m.photoTip}</small></span></button>`;
    const next = `<div class="next">${ic('calendar', 18)}<div><small>${m.today}</small><span>${m.todayLine}</span></div><span class="tag">${m.tagScam}</span></div>`;
    const hello = `<div class="hello">${O.startMark === 'logo' ? `<img class="mark" src="${logo()}" width="54" height="54" alt="StarkLLM">` : lucy(64)}<h1>${m.greeting}</h1><p>${m.sub}</p></div>`;
    if (O.emptyComposer === 'center' && S.posture !== 'flex') {
      return `<div class="start start-center">${hello}${composer(size)}${sugs}<div class="row2">${photo}</div></div>`;
    }
    return `<div class="start">${hello}${photo}${next}${sugs}</div>`;
  }

  // ---- the today dashboard (owner decision 14 Dec: the app opens here, with one clear New chat button)
  function dashboard(size, flex) {
    const m = M();
    const hello = `<div class="dhello"><div><small class="kick">${m.dateLine}</small><h1>${m.greeting}</h1></div>${lucy(size === 'compact' ? 52 : 64)}</div>`;
    const photo = `<button class="photo">${ic('camera', 24)}<span><b>${m.photo}</b><small>${m.photoTip}</small></span></button>`;
    const head = (t, n) => `<div class="dc-h"><b>${t}</b><button>${m.all}${n ? ` · ${num(n)}` : ''}</button></div>`;
    const dls = m.dl.map(([d, who, amt, w], i) => `<div class="dl-row"><span class="dl-d${i === 0 ? ' soon' : ''}">${d}</span><span class="dl-w">${who}${w ? `<span class="tag">${m.tagScam}</span>` : ''}</span><span class="dl-a">${amt}</span></div>`).join('');
    const docs = m.docs.map(([t, s]) => `<button class="doc-row">${ic('file', 18)}<span><b>${t}</b><small>${s}</small></span></button>`).join('');
    const chats = m.recent.map((t) => `<button class="doc-row">${ic('chat', 18)}<span><b dir="auto">${t}</b></span></button>`).join('');
    const cards = `<div class="dcards"><section class="dcard">${head(m.deadlines, 3)}${dls}</section>
      <section class="dcard">${head(m.newDocs, 12)}${docs}</section>
      <section class="dcard">${head(m.recentChats, 0)}${chats}</section></div>`;
    return `<div class="dash">${hello}${flex ? '' : photo}${cards}</div>`;
  }

  function homeBar(flex) {
    const m = M();
    return `<div class="homebar"><button class="bignew">${ic('edit', 22)}<span><b>${m.newChat}</b><small>${m.newChatTip}</small></span></button>
      <div class="askin"><span>${m.askIn}</span>${wsChip(true)}</div>${flex ? `<button class="photo photo-s">${ic('camera', 20)}<span><b>${m.photo}</b></span></button>` : ''}</div>`;
  }

  // ---- conversation
  function answer(msg, i) {
    const u = U(), m = M();
    const fn = O.sources === 'footnote' ? `<sup class="fn">${num(1)}</sup>` : '';
    const scam = msg.scam ? `<div class="scam" role="note">${ic('shield', 20)}<div><b>${u.scamTitle}</b><p>${u.scamText}</p><p>${u.scamDo}</p></div></div>` : '';
    const date = msg.scam ? `<div class="datenote">${ic('calendar', 15)}<span>${u.dateNote}</span></div>` : '';
    let src = '';
    if (msg.source && i === 1) {
      src = O.sources === 'footnote'
        ? `<ol class="fns"><li><button class="fnl ${S.sheet === 'source' ? 'is-open' : ''}">${fname(u.sourceFile)} · ${u.sourceWhere}</button></li></ol>`
        : `<button class="src ${S.sheet === 'source' ? 'is-open' : ''}" aria-expanded="${S.sheet === 'source'}">${ic('file', 15)}<span>${fname(u.sourceFile)} · ${u.sourceWhere}</span></button>`;
    }
    const acts = `<div class="acts"><button aria-label="${u.copy}">${ic('copy', 17)}</button><button aria-label="${u.retry}">${ic('refresh', 17)}</button><button aria-label="${u.save}">${ic('download', 17)}</button></div>`;
    const head = O.answer === 'avatar' ? `<div class="who">${lucy(22)}<span>Lucy</span></div>` : '';
    return `<div class="msg ai ${O.answer}">${head}<div class="ai-b">${scam}<div class="ai-text">${msg.html.replace('{fn}', fn)}</div>${date}${src}</div>${acts}</div>`;
  }

  function thread(size) {
    const u = U(), m = M();
    const msgs = D().thread;
    if (size === 'cover') {
      return `<div class="msg ai cover-a"><div class="scam" role="note">${ic('shield', 18)}<div><b>${u.scamTitle}</b><p>${u.scamDo}</p></div></div>
        <button class="more">${ic('expand', 15)}<span>${m.coverMore}</span></button></div>`;
    }
    return msgs.map((msg, i) => {
      if (msg.role === 'user') {
        const att = msg.attach ? `<div class="att">${ic('file', 22)}<div><b>${fname(u.attached)}</b><small>${u.attachedMeta}</small></div></div>` : '';
        return `<div class="msg me ${i === 0 ? 'first' : ''}">${att}<div class="bubble">${msg.text}</div></div>`;
      }
      return answer(msg, i);
    }).join('');
  }

  // ---- lists
  function chatList(compactLimit) {
    const u = U(), m = M(), c = D().chats;
    const groups = [['pinned', u.pinned], ['today', u.today], ['yesterday', u.yesterday], ['earlier', u.earlier]];
    let n = 0;
    return groups.map(([k, h]) => {
      const items = c[k].filter(() => n++ < (compactLimit || 99));
      if (!items.length) return '';
      return `<div class="grp"><h3>${h}</h3>${items.map((t, j) =>
        `<button class="ci ${k === 'pinned' && j === 0 && S.view === 'chat' ? 'is-on' : ''}" title="${t}">${k === 'pinned' ? ic('pin', 14) : ''}<span dir="auto">${t}</span></button>`).join('')}</div>`;
    }).join('');
  }

  function places(style) {
    const m = M();
    const items = [['file', m.documents, num(12)], ['calendar', m.deadlines, num(3)], ['pc', m.thisPc, ''], ['settings', m.settings, ''], ['help', m.guide, '']];
    return `<nav class="places places-${style}">${items.map(([i, t, b]) => `<button>${ic(i, 19)}<span>${t}</span>${b ? `<em>${b}</em>` : ''}</button>`).join('')}</nav>`;
  }

  function drawerBody(inPane) {
    const m = M();
    const tabs = O.drawerTabs ? `<div class="dtabs"><button class="is-on">${m.chats}</button><button>${m.folders}</button><button>${m.documents}</button></div>` : '';
    return `<div class="d-head"><img src="${logo()}" width="30" height="30" alt=""><b>StarkLLM</b></div>
      <div class="pcline"><i class="dot"></i><span><b>${m.pc}</b><small>${m.connected}</small></span></div>
      <button class="newbtn">${ic('edit', 18)}<span>${m.newChat}</span></button>
      <div class="d-tools"><div class="srch">${ic('search', 17)}<span>${m.search}</span></div>${wsChip(false)}</div>
      ${tabs}<div class="d-list">${chatList(inPane ? 99 : 13)}</div>${O.nav === 'pill' ? '' : places('list')}`;
  }

  function pill(size) {
    if (O.nav !== 'pill' || size === 'cover' || size === 'expanded') return '';
    const m = M(), icons = ['chat', 'file', 'calendar', 'more'];
    return `<nav class="pill" role="tablist">${m.tabs.map((t, i) => `<button role="tab" aria-selected="${i === 0}" class="${i === 0 ? 'is-on' : ''}">${ic(icons[i], 20)}${i === 0 ? `<span>${t}</span>` : ''}</button>`).join('')}</nav>`;
  }

  function rail() {
    const m = M(), icons = ['chat', 'file', 'calendar', 'more'];
    return `<nav class="rail"><img src="${logo()}" width="30" height="30" alt="">${m.tabs.map((t, i) => `<button class="${i === 0 ? 'is-on' : ''}">${ic(icons[i], 21)}<span>${t}</span></button>`).join('')}</nav>`;
  }

  // ---- sheets
  function letterLines() {
    const d = D(), mark = d.docMark;
    return `<ol class="letter-lines" dir="ltr" lang="de">${d.doc.map((l, i) => `<li class="${mark.includes(i) ? 'hl' : ''}"><em>${num(i + 1)}</em><span>${l || '&nbsp;'}</span></li>`).join('')}</ol>`;
  }

  function sourcePanel() {
    const u = U(), m = M();
    return `<div class="sp-head"><b>${m.sourceTitle}</b><button class="ib" aria-label="${m.close}">${ic('x', 20)}</button></div>
      <div class="sp-file">${ic('file', 18)}<span>${fname(u.sourceFile)}<small>${u.sourceWhere}</small></span></div>
      <div class="paper">${letterLines()}</div><button class="wide">${ic('expand', 16)}<span>${m.openDoc}</span></button>`;
  }

  function plusSheet(size) {
    const u = U(), m = M();
    const tile = (i, t) => `<button class="tile">${ic(i, 24)}<span>${t}</span></button>`;
    const mode = (cls, i, t, tip, on) => `<button class="mrow ${on ? 'is-on' : ''}" role="menuitemcheckbox" aria-checked="${on}"><span class="mi ${cls}">${ic(i, 19)}</span><span class="mt"><b>${t}</b><small>${tip}</small></span>${on ? ic('check', 18) : ''}</button>`;
    const cover = size === 'cover' ? `<div class="sw-rows">${sw(S.kb, 'book', m.kb, m.kb, m.kb)}${sw(S.web, 'globe', m.web, m.web, m.web)}</div>` : '';
    return `<div class="grab"></div><h2>${m.addTitle}</h2><div class="tiles">${tile('camera', m.camera)}${tile('image', m.photos)}${tile('file', m.files)}</div>${cover}
      <h3>${m.modes}</h3>${mode('m-web', 'browser', u.webTask, u.webTaskTip, S.modes.has('webtask'))}${mode('m-cmp', 'columns', u.compare, u.compareTip, S.modes.has('compare'))}
      ${S.term ? mode('m-term', 'terminal', u.terminal, u.terminalTip, S.modes.has('terminal')) : ''}
      <button class="mrow model"><span class="mi">${ic('settings', 19)}</span><span class="mt"><b>${m.model}</b><small>${m.modelName}</small></span>${ic('next', 18)}</button>`;
  }

  function wsSheet() {
    const m = M();
    return `<div class="grab"></div><h2>${m.workspaces}</h2>${m.wsList.map((w, i) => `<button class="mrow ${i === 0 ? 'is-on' : ''}"><span class="mi">${ic('folder', 19)}</span><span class="mt"><b>${w}</b></span>${i === 0 ? ic('check', 18) : ''}</button>`).join('')}`;
  }

  function overlay(size) {
    if (!S.sheet) return '';
    if (S.sheet === 'drawer' && size !== 'expanded') return `<div class="scrim"></div><aside class="drawer">${drawerBody(false)}</aside>`;
    if (S.sheet === 'source' && size === 'expanded') return '';
    const body = S.sheet === 'plus' ? plusSheet(size) : S.sheet === 'ws' ? wsSheet() : S.sheet === 'source' ? `<div class="grab"></div>${sourcePanel()}` : '';
    if (!body) return '';
    return `<div class="scrim"></div><div class="sheet sheet-${S.sheet}" role="dialog">${body}</div>`;
  }

  // ---- page
  function render() {
    const d = D(), size = sizeClass();
    document.documentElement.lang = S.lang;
    document.documentElement.dir = d.dir;
    document.documentElement.dataset.theme = S.theme;
    document.documentElement.dataset.size = size;
    document.documentElement.dataset.switch = O.switches;
    if (P.get('pal')) document.documentElement.dataset.pal = P.get('pal');
    document.title = `StarkLLM phone · ${O.name}`;
    const flex = S.posture === 'flex' && size === 'compact';
    const home = S.view === 'home' && size !== 'cover';
    const content = S.view === 'chat' ? `<div class="thread">${thread(size)}</div>` : (home ? dashboard(size, flex) : startPage(size));
    const centerEmpty = O.emptyComposer === 'center' && S.view === 'empty' && size !== 'cover' && !flex;
    const ask = home ? homeBar(false) : centerEmpty ? '' : `<div class="ask">${composer(size)}${S.view === 'empty' && size !== 'cover' ? `<p class="ainote">${M().aiNote}</p>` : ''}</div>`;
    let main;
    if (flex) {
      const m = M();
      main = `<section class="main flex">${topBar(size)}<div class="half top-half"><div class="body" id="body">${content}</div></div>
        <div class="hinge"><span>${m.hinge}</span></div>
        <div class="half low-half">${home ? homeBar(true) : composer(size) + `<div class="sugs sugs-row">${m.suggestions.map((s) => `<button class="sug">${s}</button>`).join('')}</div>`}</div></section>`;
    } else {
      main = `<section class="main">${topBar(size)}<div class="body" id="body">${content}</div>${ask}${pill(size)}</section>`;
    }
    const list = size === 'expanded' ? `${O.nav === 'pill' ? rail() : ''}<aside class="lp">${drawerBody(true)}</aside>` : '';
    const right = size === 'expanded' && S.sheet === 'source' ? `<aside class="rp">${sourcePanel()}</aside>` : '';
    const sbar = P.get('safe') === '1' ? `<div class="sbar" aria-hidden="true"><span>${num('21:04')}</span><span class="bat"><i></i>${num(82)}%</span></div>` : '';
    document.body.classList.toggle('safe', !!sbar);
    document.getElementById('app').innerHTML = sbar + `<div class="app nav-${O.nav} ans-${O.answer}">${list}${main}${right}${overlay(size)}</div>`;
    const body = document.getElementById('body');
    if (body && S.view === 'chat' && size !== 'cover') {
      const ais = body.querySelectorAll('.msg.ai');
      const target = S.at === 'last' ? ais[ais.length - 1] : (S.sheet === 'source' ? body.querySelector('.src, .fns') : ais[0]);
      if (target) body.scrollTop = Math.max(0, target.offsetTop - body.offsetTop - (S.sheet === 'source' ? 160 : 8));
    }
  }
  window.addEventListener('resize', render);
  render();
})();
